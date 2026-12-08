"""Historical map validation and ledger enrichment for Phase 3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from map_reduce_reflection import (
    MAP_FINDING_FIELDS,
    ModelInvoker,
    _parse_json,
    validate_map_response,
)


EVIDENCE_CLASSES = {
    "current_failure",
    "regression",
    "recovery",
    "persistent_failure",
    "stable_correct",
}
HISTORICAL_FIELDS = {
    "transition_class",
    "causal_link",
    "causal_confidence",
    "preservation_constraint",
}


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def validate_historical_map_response(
    payload: dict[str, Any],
    *,
    batch_id: str,
    evidence_class: str,
    allowed_case_ids: set[Any],
    max_findings: int,
) -> dict[str, Any]:
    """Validate Phase 2 atomic findings plus historical evidence fields."""
    if set(payload) != {"batch_id", "evidence_class", "findings"}:
        raise ValueError("Historical map response has invalid top-level fields")
    if evidence_class not in EVIDENCE_CLASSES:
        raise ValueError(f"Unknown evidence class: {evidence_class}")
    if payload["evidence_class"] != evidence_class:
        raise ValueError("Historical map response changes its evidence class")
    stripped_findings = []
    for index, finding in enumerate(payload["findings"], start=1):
        if not isinstance(finding, dict) or set(finding) != (
            MAP_FINDING_FIELDS | HISTORICAL_FIELDS
        ):
            raise ValueError(f"Historical finding {index} has invalid fields")
        if finding["transition_class"] != evidence_class:
            raise ValueError(f"Historical finding {index} changes transition class")
        causal_confidence = finding["causal_confidence"]
        if (
            isinstance(causal_confidence, bool)
            or not isinstance(causal_confidence, (int, float))
            or not 0 <= causal_confidence <= 1
        ):
            raise ValueError("causal_confidence must be between 0 and 1")
        stripped_findings.append(
            {key: finding[key] for key in MAP_FINDING_FIELDS}
        )
    validated = validate_map_response(
        {"batch_id": payload["batch_id"], "findings": stripped_findings},
        batch_id=batch_id,
        allowed_case_ids=allowed_case_ids,
        max_findings=max_findings,
    )
    for source, finding in zip(payload["findings"], validated["findings"], strict=True):
        for field in ("causal_link", "preservation_constraint"):
            value = source[field]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Historical finding requires {field}")
            finding[field] = value.strip()
        finding["transition_class"] = evidence_class
        finding["causal_confidence"] = source["causal_confidence"]
    validated["evidence_class"] = evidence_class
    return validated


def build_historical_map_prompt(
    *,
    batch_id: str,
    evidence_class: str,
    harness: dict[str, str],
    cases: list[dict[str, Any]],
    max_findings: int,
) -> str:
    return (
        f"BATCH ID: {batch_id}\n"
        f"EVIDENCE CLASS: {evidence_class}\n"
        f"MAX FINDINGS: {max_findings}\n\n"
        "CURRENT EDITABLE HARNESS:\n"
        + json.dumps(harness, ensure_ascii=False, indent=2)
        + "\n\nCASES:\n"
        + json.dumps(cases, ensure_ascii=False, indent=2)
    )


def run_historical_map(
    *,
    batch_id: str,
    evidence_class: str,
    cases: list[dict[str, Any]],
    harness: dict[str, str],
    system_prompt: str,
    output_dir: Path,
    max_findings: int,
    max_tokens: int,
    max_prompt_chars: int,
    invoke: ModelInvoker,
) -> dict[str, Any]:
    """Run one no-retry historical map and preserve its raw response."""
    prompt = build_historical_map_prompt(
        batch_id=batch_id,
        evidence_class=evidence_class,
        harness=harness,
        cases=cases,
        max_findings=max_findings,
    )
    if len(prompt) > max_prompt_chars:
        raise ValueError(f"Historical map prompt {batch_id} exceeds size limit")
    artifact: dict[str, Any] = {"batch_id": batch_id, "attempt": 1}
    try:
        content, usage = invoke(system_prompt, prompt, max_tokens)
        artifact.update({"raw_content": content, "usage": usage})
        result = validate_historical_map_response(
            _parse_json(content),
            batch_id=batch_id,
            evidence_class=evidence_class,
            allowed_case_ids={case["question_id"] for case in cases},
            max_findings=max_findings,
        )
        artifact["status"] = "valid"
        value = {**result, "attempts": [artifact]}
        _write_json(output_dir / f"{batch_id}.json", value)
    except Exception as exc:
        artifact["status"] = "failed"
        artifact["error"] = f"{type(exc).__name__}: {exc}"
        value = {
            "batch_id": batch_id,
            "evidence_class": evidence_class,
            "findings": None,
            "attempts": [artifact],
        }
    _write_json(output_dir / f"{batch_id}_attempt_1.json", artifact)
    return value


def enrich_reducer_ledger(
    ledger: list[dict[str, Any]], findings: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Attach deterministic historical traceability to reducer decisions."""
    by_id = {finding["finding_id"]: finding for finding in findings}
    enriched = []
    for decision in ledger:
        sources = [by_id[item] for item in decision["finding_ids"]]
        value = dict(decision)
        value["evidence_class_counts"] = {
            evidence_class: sum(
                source["transition_class"] == evidence_class for source in sources
            )
            for evidence_class in sorted(EVIDENCE_CLASSES)
            if any(source["transition_class"] == evidence_class for source in sources)
        }
        value["regression_finding_ids"] = [
            source["finding_id"]
            for source in sources
            if source["transition_class"] == "regression"
        ]
        value["recovery_finding_ids"] = [
            source["finding_id"]
            for source in sources
            if source["transition_class"] == "recovery"
        ]
        value["historical_preservation_constraints"] = sorted(
            {source["preservation_constraint"] for source in sources}
        )
        enriched.append(value)
    return enriched
