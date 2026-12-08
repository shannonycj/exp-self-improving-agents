"""Deterministically compare two complete fixed-corpus trace files."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from experiment_protocol import (
    FIXED_DATASET_MANIFEST,
    load_dataset_manifest,
    sha256_file,
)


def _load_index(
    path: Path, dataset_manifest: dict[str, Any]
) -> dict[Any, dict[str, Any]]:
    traces = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ids = [trace.get("question_id") for trace in traces]
    duplicates = sorted(
        question_id for question_id in set(ids) if ids.count(question_id) > 1
    )
    if duplicates:
        raise ValueError(f"Trace has duplicate question IDs: {duplicates}")
    expected = dataset_manifest["ordered_question_ids"]
    if ids != expected:
        missing = [question_id for question_id in expected if question_id not in ids]
        extra = [question_id for question_id in ids if question_id not in expected]
        raise ValueError(
            "Trace does not match the fixed ordered corpus: "
            f"missing={missing}, extra={extra}, "
            f"ordering_changed={not missing and not extra}"
        )
    hashes = {
        trace.get("dataset_hash")
        for trace in traces
        if trace.get("dataset_hash")
    }
    if len(hashes) > 1 or (
        hashes and hashes != {dataset_manifest["sha256"]}
    ):
        raise ValueError("Trace rows identify a different dataset corpus")
    database_ids = {trace.get("db_id") for trace in traces}
    if database_ids != set(dataset_manifest["database_ids"]):
        raise ValueError("Trace database IDs do not match the fixed corpus")
    return {trace["question_id"]: trace for trace in traces}


def _exact_mcnemar(regressions: int, recoveries: int) -> float | None:
    discordant = regressions + recoveries
    if not discordant:
        return None
    tail = sum(
        math.comb(discordant, index)
        for index in range(min(regressions, recoveries) + 1)
    ) / (2**discordant)
    return min(1.0, 2 * tail)


def compare_traces(
    incumbent_path: Path,
    challenger_path: Path,
    dataset_manifest_path: Path = FIXED_DATASET_MANIFEST,
) -> dict[str, Any]:
    """Join complete traces by question ID and emit paired outcome metrics."""
    manifest = load_dataset_manifest(dataset_manifest_path)
    incumbent = _load_index(incumbent_path, manifest)
    challenger = _load_index(challenger_path, manifest)
    categories: dict[str, list[Any]] = {
        "stable_correct": [],
        "regression": [],
        "recovery": [],
        "stable_wrong": [],
    }
    reason_counts: dict[str, int] = {}
    transitions = []
    for question_id in manifest["ordered_question_ids"]:
        before = incumbent[question_id]
        after = challenger[question_id]
        before_correct = bool(before.get("evaluation", {}).get("correct"))
        after_correct = bool(after.get("evaluation", {}).get("correct"))
        category = {
            (True, True): "stable_correct",
            (True, False): "regression",
            (False, True): "recovery",
            (False, False): "stable_wrong",
        }[(before_correct, after_correct)]
        categories[category].append(question_id)
        reason = str(after.get("evaluation", {}).get("reason", "missing"))
        reason_counts[reason] = reason_counts.get(reason, 0) + 1
        transitions.append(
            {
                "question_id": question_id,
                "outcome": category,
                "incumbent_reason": before.get("evaluation", {}).get("reason"),
                "challenger_reason": after.get("evaluation", {}).get("reason"),
            }
        )
    counts = {name: len(ids) for name, ids in categories.items()}
    incumbent_correct = counts["stable_correct"] + counts["regression"]
    incumbent_wrong = counts["recovery"] + counts["stable_wrong"]
    challenger_correct = counts["stable_correct"] + counts["recovery"]
    total = manifest["question_count"]
    return {
        "schema_version": "paired-comparison-v1",
        "dataset_hash": manifest["sha256"],
        "question_count": total,
        "trace_hashes": {
            "incumbent": sha256_file(incumbent_path),
            "challenger": sha256_file(challenger_path),
        },
        "accuracy": {
            "incumbent_correct": incumbent_correct,
            "challenger_correct": challenger_correct,
            "incumbent": incumbent_correct / total,
            "challenger": challenger_correct / total,
            "net_change": (challenger_correct - incumbent_correct) / total,
        },
        "paired_counts": counts,
        "paired_question_ids": categories,
        "rates": {
            "regression_among_incumbent_correct": (
                counts["regression"] / incumbent_correct
                if incumbent_correct
                else None
            ),
            "recovery_among_incumbent_wrong": (
                counts["recovery"] / incumbent_wrong if incumbent_wrong else None
            ),
        },
        "challenger_reason_counts": dict(sorted(reason_counts.items())),
        "exact_mcnemar_p_value": _exact_mcnemar(
            counts["regression"], counts["recovery"]
        ),
        "transitions": transitions,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("incumbent", type=Path)
    parser.add_argument("challenger", type=Path)
    parser.add_argument("--dataset-manifest", type=Path, default=FIXED_DATASET_MANIFEST)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = compare_traces(args.incumbent, args.challenger, args.dataset_manifest)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
