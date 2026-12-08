"""Deterministic failure selection policies for Phase 1 reflection."""

from __future__ import annotations

import random
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any


SELECTION_POLICIES = ("first", "random", "stratified", "diverse")
DEFAULT_SELECTION_POLICY = "random"
DEFAULT_SELECTION_SEED = 29
DEFAULT_SELECTION_SIZE = 20
WORD_PATTERN = re.compile(r"[a-z_][a-z0-9_]*")
AGGREGATE_PATTERN = re.compile(r"\b(count|sum|avg|min|max)\s*\(", re.IGNORECASE)
STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "for",
    "from",
    "how",
    "in",
    "is",
    "of",
    "on",
    "the",
    "to",
    "what",
    "which",
    "who",
    "with",
}


@dataclass(frozen=True)
class FailureSelection:
    """Selected full traces plus a JSON-serializable audit record."""

    traces: list[dict[str, Any]]
    record: dict[str, Any]


def _tool_pattern(trace: dict[str, Any]) -> str:
    names: list[str] = []
    for call in trace.get("tool_calls") or []:
        name = str(call.get("tool", "unknown"))
        if not names or names[-1] != name:
            names.append(name)
    return ">".join(names) if names else "none"


def trace_strata(trace: dict[str, Any]) -> tuple[str, ...]:
    """Extract conservative observable strata without using reference SQL."""
    question = str(trace.get("question", "")).lower()
    predicted_sql = str(trace.get("predicted_sql") or "")
    sql_lower = predicted_sql.lower()
    reason = str(trace.get("evaluation", {}).get("reason", "missing"))
    strata = {f"reason:{reason}", f"tools:{_tool_pattern(trace)}"}

    if predicted_sql:
        aggregates = sorted(
            set(match.lower() for match in AGGREGATE_PATTERN.findall(predicted_sql))
        )
        strata.add(
            "aggregation:" + ("+".join(aggregates) if aggregates else "none")
        )
        join_count = len(re.findall(r"\bjoin\b", sql_lower))
        join_category = (
            "none" if join_count == 0 else "one" if join_count == 1 else "multiple"
        )
        strata.add(f"joins:{join_category}")
        strata.add(
            f"distinct:{'yes' if re.search(r'\bdistinct\b', sql_lower) else 'no'}"
        )
    else:
        strata.update(
            {"aggregation:unknown", "joins:unknown", "distinct:unknown"}
        )

    temporal_terms = (
        "date",
        "day",
        "month",
        "year",
        "before",
        "after",
        "earlier",
        "later",
        "oldest",
        "youngest",
    )
    strata.add(
        "temporal:yes"
        if any(term in question or term in sql_lower for term in temporal_terms)
        else "temporal:no"
    )
    ranking_terms = ("highest", "lowest", "top", "most", "least", "largest", "smallest")
    strata.add(
        "ranking:yes"
        if "order by" in sql_lower or any(term in question for term in ranking_terms)
        else "ranking:no"
    )
    comparison_terms = (
        "higher",
        "lower",
        "more than",
        "less than",
        "difference",
        "compare",
    )
    strata.add(
        "comparison:yes"
        if any(term in question for term in comparison_terms)
        else "comparison:no"
    )
    if "how many" in question or question.startswith("count"):
        output_shape = "count"
    elif question.startswith("list") or " list " in f" {question} ":
        output_shape = "list"
    elif question.startswith(("which", "who", "what")):
        output_shape = "choice"
    else:
        output_shape = "other"
    strata.add(f"output:{output_shape}")
    return tuple(sorted(strata))


def _signature(trace: dict[str, Any]) -> frozenset[str]:
    question_tokens = {
        f"q:{token}"
        for token in WORD_PATTERN.findall(str(trace.get("question", "")).lower())
        if token not in STOP_WORDS
    }
    sql = str(trace.get("predicted_sql") or "").lower()
    sql_tokens = {f"sql:{token}" for token in WORD_PATTERN.findall(sql)}
    feature_tokens = {f"stratum:{value}" for value in trace_strata(trace)}
    return frozenset(question_tokens | sql_tokens | feature_tokens)


def _jaccard_distance(left: frozenset[str], right: frozenset[str]) -> float:
    union = left | right
    return 1.0 if not union else 1.0 - len(left & right) / len(union)


def _validate_failures(traces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ids = [trace.get("question_id") for trace in traces]
    if any(question_id is None for question_id in ids):
        raise ValueError("Every trace must have a question_id")
    duplicate_ids = sorted(
        question_id for question_id in set(ids) if ids.count(question_id) > 1
    )
    if duplicate_ids:
        raise ValueError(f"Traces have duplicate question IDs: {duplicate_ids}")
    return [
        trace
        for trace in traces
        if not bool(trace.get("evaluation", {}).get("correct"))
    ]


def _stratified_indices(
    failures: list[dict[str, Any]], count: int, rng: random.Random
) -> tuple[list[int], dict[int, float]]:
    features = [trace_strata(trace) for trace in failures]
    population_counts = Counter(value for values in features for value in values)
    selected_counts: Counter[str] = Counter()
    tie_breakers = {index: rng.random() for index in range(len(failures))}
    selected: list[int] = []
    scores: dict[int, float] = {}
    remaining = set(range(len(failures)))
    while remaining and len(selected) < count:
        def score(index: int) -> tuple[float, float]:
            coverage = sum(
                1 / ((selected_counts[value] + 1) * population_counts[value])
                for value in features[index]
            )
            return coverage, tie_breakers[index]

        chosen = max(remaining, key=score)
        scores[chosen] = score(chosen)[0]
        selected.append(chosen)
        remaining.remove(chosen)
        selected_counts.update(features[chosen])
    return selected, scores


def _diverse_indices(
    failures: list[dict[str, Any]], count: int, rng: random.Random
) -> tuple[list[int], dict[int, float]]:
    if not failures or count == 0:
        return [], {}
    signatures = [_signature(trace) for trace in failures]
    first = rng.randrange(len(failures))
    selected = [first]
    scores = {first: 1.0}
    remaining = set(range(len(failures))) - {first}
    tie_breakers = {index: rng.random() for index in remaining}
    while remaining and len(selected) < count:
        distances = {
            index: min(
                _jaccard_distance(signatures[index], signatures[other])
                for other in selected
            )
            for index in remaining
        }
        chosen = max(
            remaining,
            key=lambda index: (distances[index], tie_breakers[index]),
        )
        scores[chosen] = distances[chosen]
        selected.append(chosen)
        remaining.remove(chosen)
    return selected, scores


def select_failures(
    traces: list[dict[str, Any]],
    policy: str,
    sample_size: int = 20,
    seed: int = 0,
) -> FailureSelection:
    """Select failed traces deterministically and explain every assignment."""
    if policy not in SELECTION_POLICIES:
        raise ValueError(f"Unknown selection policy: {policy}")
    if sample_size <= 0:
        raise ValueError("sample_size must be positive")
    failures = _validate_failures(traces)
    count = min(sample_size, len(failures))
    rng = random.Random(seed)
    scores: dict[int, float] = {}
    if policy == "first":
        selected_indices = list(range(count))
    elif policy == "random":
        selected_indices = rng.sample(range(len(failures)), count)
    elif policy == "stratified":
        selected_indices, scores = _stratified_indices(failures, count, rng)
    else:
        selected_indices, scores = _diverse_indices(failures, count, rng)

    selected = [failures[index] for index in selected_indices]
    selected_strata = Counter(
        value for trace in selected for value in trace_strata(trace)
    )
    population_strata = Counter(
        value for trace in failures for value in trace_strata(trace)
    )
    rationale = [
        {
            "question_id": failures[index]["question_id"],
            "selection_rank": rank,
            "source_failure_index": index,
            "strata": list(trace_strata(failures[index])),
            "score": round(scores[index], 8) if index in scores else None,
        }
        for rank, index in enumerate(selected_indices, start=1)
    ]
    record = {
        "schema_version": "failure-selection-v1",
        "feature_extractor": "observable-strata-v1",
        "policy": policy,
        "seed": seed,
        "requested_sample_size": sample_size,
        "failure_count": len(failures),
        "selected_count": len(selected),
        "selected_question_ids": [trace["question_id"] for trace in selected],
        "rationale": rationale,
        "population_stratum_counts": dict(sorted(population_strata.items())),
        "selected_stratum_counts": dict(sorted(selected_strata.items())),
    }
    return FailureSelection(selected, record)
