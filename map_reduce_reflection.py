"""Strict MapReduce reflection primitives for Phase 2 experiments."""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from harness import HARNESS_FILES, HarnessVersion, load_harness_file
from improve import validate_proposal
from llm import get_model


MAP_FINDING_FIELDS = {
    "normalized_failure_mode",
    "supporting_case_ids",
    "evidence",
    "affected_path",
    "recommended_rule",
    "generality",
    "confidence",
    "likely_benefit",
    "regression_risk",
    "preserve_behavior",
}
REDUCER_DECISION_FIELDS = {
    "decision_id",
    "finding_ids",
    "status",
    "normalized_failure_mode",
    "decision_reason",
    "affected_path",
    "final_rule",
    "independent_batch_count",
    "supporting_batch_ids",
    "preservation_constraints",
    "conflicts_with",
}
LEDGER_STATUSES = {"accepted", "merged", "rejected", "conflicting"}
GENERALITY_LEVELS = {"low", "medium", "high"}
MAX_FINDING_TEXT_CHARS = 2000
MAX_PROPOSED_HARNESS_CHARS = 30000
MAX_PROPOSED_FILE_CHARS = 15000


ModelInvoker = Callable[[str, str, int], tuple[str, dict[str, Any]]]


def validate_proposed_harness_size(proposal: dict[str, Any]) -> None:
    """Enforce per-file and aggregate replacement-content limits."""
    changes = proposal.get("changes")
    if not isinstance(changes, list):
        raise ValueError("Proposal changes must be a list")
    total_characters = sum(
        len(change.get("content", ""))
        for change in changes
        if isinstance(change, dict)
    )
    if total_characters > MAX_PROPOSED_HARNESS_CHARS:
        raise ValueError("Proposed harness exceeds the total character limit")
    for change in changes:
        if (
            isinstance(change, dict)
            and len(change.get("content", "")) > MAX_PROPOSED_FILE_CHARS
        ):
            raise ValueError(f"Proposed file exceeds size limit: {change.get('path')}")


def _parse_json(content: str) -> dict[str, Any]:
    match = re.search(r"```(?:json)?\s*(.*?)```", content, re.DOTALL | re.IGNORECASE)
    value = json.loads(match.group(1) if match else content)
    if not isinstance(value, dict):
        raise ValueError("Model response must be a JSON object")
    return value


def _nonempty_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    if len(value) > MAX_FINDING_TEXT_CHARS:
        raise ValueError(f"{field} exceeds {MAX_FINDING_TEXT_CHARS} characters")
    return value.strip()


def validate_map_response(
    payload: dict[str, Any],
    *,
    batch_id: str,
    allowed_case_ids: set[Any],
    max_findings: int,
) -> dict[str, Any]:
    """Validate and assign stable IDs to one map response."""
    if set(payload) != {"batch_id", "findings"}:
        raise ValueError("Map response must contain exactly batch_id and findings")
    if payload["batch_id"] != batch_id:
        raise ValueError(f"Map response batch_id must be {batch_id}")
    findings = payload["findings"]
    if not isinstance(findings, list):
        raise ValueError("Map findings must be a list")
    if len(findings) > max_findings:
        raise ValueError(f"Map response exceeds the {max_findings}-finding limit")
    validated = []
    for index, finding in enumerate(findings, start=1):
        if not isinstance(finding, dict) or set(finding) != MAP_FINDING_FIELDS:
            raise ValueError(
                f"Finding {index} must contain exactly {sorted(MAP_FINDING_FIELDS)}"
            )
        case_ids = finding["supporting_case_ids"]
        if not isinstance(case_ids, list) or not case_ids:
            raise ValueError(f"Finding {index} needs supporting_case_ids")
        if len(case_ids) != len(set(case_ids)):
            raise ValueError(f"Finding {index} has duplicate supporting case IDs")
        if not set(case_ids) <= allowed_case_ids:
            raise ValueError(f"Finding {index} cites a case outside its batch")
        path = finding["affected_path"]
        if path not in HARNESS_FILES:
            raise ValueError(f"Finding {index} uses disallowed path: {path}")
        generality = finding["generality"]
        if generality not in GENERALITY_LEVELS:
            raise ValueError(f"Finding {index} has invalid generality: {generality}")
        confidence = finding["confidence"]
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not 0 <= confidence <= 1
        ):
            raise ValueError(f"Finding {index} confidence must be between 0 and 1")
        normalized = dict(finding)
        for field in MAP_FINDING_FIELDS - {
            "supporting_case_ids",
            "affected_path",
            "generality",
            "confidence",
        }:
            normalized[field] = _nonempty_string(finding[field], field)
        normalized["finding_id"] = f"{batch_id}-F{index:03d}"
        normalized["batch_id"] = batch_id
        validated.append(normalized)
    return {"batch_id": batch_id, "findings": validated}


def _normalized_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def cluster_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build deterministic exact-mode clusters and potential-conflict hints."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for finding in findings:
        key = (
            finding["affected_path"],
            _normalized_key(finding["normalized_failure_mode"]),
        )
        groups[key].append(finding)
    clusters = []
    for index, ((path, mode), members) in enumerate(sorted(groups.items()), start=1):
        rules = {_normalized_key(item["recommended_rule"]) for item in members}
        batch_ids = sorted({item["batch_id"] for item in members})
        clusters.append(
            {
                "cluster_id": f"C{index:03d}",
                "affected_path": path,
                "normalized_failure_mode": mode,
                "finding_ids": [item["finding_id"] for item in members],
                "independent_batch_count": len(batch_ids),
                "supporting_batch_ids": batch_ids,
                "potential_conflict": len(rules) > 1,
            }
        )
    return clusters


def validate_reducer_response(
    payload: dict[str, Any], findings: list[dict[str, Any]]
) -> dict[str, Any]:
    """Validate complete ledger coverage, conflicts, and proposal traceability."""
    if set(payload) != {"ledger", "proposal"}:
        raise ValueError("Reducer response must contain exactly ledger and proposal")
    ledger = payload["ledger"]
    if not isinstance(ledger, list):
        raise ValueError("Reducer ledger must be a list")
    finding_by_id = {finding["finding_id"]: finding for finding in findings}
    if len(finding_by_id) != len(findings):
        raise ValueError("Reducer input has duplicate finding IDs")
    seen_findings: set[str] = set()
    seen_decisions: set[str] = set()
    for index, decision in enumerate(ledger, start=1):
        if not isinstance(decision, dict) or set(decision) != REDUCER_DECISION_FIELDS:
            raise ValueError(
                f"Decision {index} must contain exactly "
                f"{sorted(REDUCER_DECISION_FIELDS)}"
            )
        decision_id = _nonempty_string(decision["decision_id"], "decision_id")
        if decision_id in seen_decisions:
            raise ValueError(f"Duplicate reducer decision ID: {decision_id}")
        seen_decisions.add(decision_id)
        finding_ids = decision["finding_ids"]
        if not isinstance(finding_ids, list) or not finding_ids:
            raise ValueError(f"Decision {decision_id} needs finding_ids")
        if len(finding_ids) != len(set(finding_ids)):
            raise ValueError(f"Decision {decision_id} repeats a finding")
        unknown = set(finding_ids) - finding_by_id.keys()
        if unknown:
            raise ValueError(f"Decision {decision_id} cites unknown findings: {unknown}")
        repeated = set(finding_ids) & seen_findings
        if repeated:
            raise ValueError(f"Findings appear in multiple decisions: {repeated}")
        seen_findings.update(finding_ids)
        status = decision["status"]
        if status not in LEDGER_STATUSES:
            raise ValueError(f"Decision {decision_id} has invalid status: {status}")
        if status == "merged" and len(finding_ids) < 2:
            raise ValueError(f"Merged decision {decision_id} needs multiple findings")
        final_rule = decision["final_rule"]
        if status in {"accepted", "merged"}:
            _nonempty_string(final_rule, "final_rule")
        elif final_rule is not None:
            raise ValueError(
                f"Rejected/conflicting decision {decision_id} must use null final_rule"
            )
        path = decision["affected_path"]
        if path not in HARNESS_FILES:
            raise ValueError(f"Decision {decision_id} uses disallowed path: {path}")
        source_paths = {finding_by_id[item]["affected_path"] for item in finding_ids}
        if source_paths != {path}:
            raise ValueError(f"Decision {decision_id} changes its findings' path")
        source_batches = sorted(
            {finding_by_id[item]["batch_id"] for item in finding_ids}
        )
        if sorted(decision["supporting_batch_ids"]) != source_batches:
            raise ValueError(f"Decision {decision_id} has wrong supporting batches")
        if decision["independent_batch_count"] != len(source_batches):
            raise ValueError(f"Decision {decision_id} has wrong batch count")
        for field in (
            "normalized_failure_mode",
            "decision_reason",
        ):
            _nonempty_string(decision[field], field)
        constraints = decision["preservation_constraints"]
        if not isinstance(constraints, list) or not all(
            isinstance(value, str) and value.strip() for value in constraints
        ):
            raise ValueError(f"Decision {decision_id} has invalid constraints")
        if not isinstance(decision["conflicts_with"], list):
            raise ValueError(f"Decision {decision_id} conflicts_with must be a list")
    if seen_findings != set(finding_by_id):
        missing = sorted(set(finding_by_id) - seen_findings)
        raise ValueError(f"Reducer ledger omits findings: {missing}")
    for decision in ledger:
        unknown_decisions = set(decision["conflicts_with"]) - seen_decisions
        if unknown_decisions:
            raise ValueError(
                f"Decision {decision['decision_id']} cites unknown conflicts: "
                f"{unknown_decisions}"
            )
    proposal = payload["proposal"]
    if not isinstance(proposal, dict) or set(proposal) != {"analysis", "changes"}:
        raise ValueError("Reducer proposal must contain exactly analysis and changes")
    _nonempty_string(proposal["analysis"], "proposal.analysis")
    if not isinstance(proposal["changes"], list):
        raise ValueError("Reducer proposal changes must be a list")
    for change in proposal["changes"]:
        if not isinstance(change, dict) or set(change) != {"path", "content", "reason"}:
            raise ValueError(
                "Each reducer proposal change must contain path, content, and reason"
            )
    validate_proposal(proposal)
    validate_proposed_harness_size(proposal)
    for change in proposal["changes"]:
        backed = any(
            decision["affected_path"] == change["path"]
            and decision["status"] in {"accepted", "merged"}
            for decision in ledger
        )
        if not backed:
            raise ValueError(f"Proposal path lacks an accepted decision: {change['path']}")
    return payload


def build_batches(
    traces: list[dict[str, Any]], batch_size: int
) -> tuple[list[list[dict[str, Any]]], dict[str, Any]]:
    """Chunk an ordered selection deterministically and record membership."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    ids = [trace.get("question_id") for trace in traces]
    if None in ids or len(ids) != len(set(ids)):
        raise ValueError("Batch input needs unique non-null question IDs")
    batches = [
        traces[index : index + batch_size]
        for index in range(0, len(traces), batch_size)
    ]
    membership = [
        {
            "batch_id": f"batch_{index:03d}",
            "question_ids": [trace["question_id"] for trace in batch],
        }
        for index, batch in enumerate(batches, start=1)
    ]
    return batches, {
        "schema_version": "phase2-batches-v1",
        "batch_size": batch_size,
        "case_count": len(traces),
        "batches": membership,
    }


def current_harness(snapshot: HarnessVersion) -> dict[str, str]:
    """Load all current editable files for map and reducer prompts."""
    return {path: load_harness_file(snapshot, path) for path in HARNESS_FILES}


def build_map_prompt(
    *,
    batch_id: str,
    harness: dict[str, str],
    cases: list[dict[str, Any]],
    max_findings: int,
) -> str:
    return (
        f"BATCH ID: {batch_id}\nMAX FINDINGS: {max_findings}\n\n"
        "CURRENT EDITABLE HARNESS:\n"
        + json.dumps(harness, ensure_ascii=False, indent=2)
        + "\n\nFAILURE CASES:\n"
        + json.dumps(cases, ensure_ascii=False, indent=2)
    )


def build_reducer_prompt(
    *,
    harness: dict[str, str],
    findings: list[dict[str, Any]],
    clusters: list[dict[str, Any]],
) -> str:
    return (
        "CURRENT EDITABLE HARNESS:\n"
        + json.dumps(harness, ensure_ascii=False, indent=2)
        + "\n\nVALIDATED MAP FINDINGS:\n"
        + json.dumps(findings, ensure_ascii=False, indent=2)
        + "\n\nDETERMINISTIC CLUSTER HINTS:\n"
        + json.dumps(clusters, ensure_ascii=False, indent=2)
    )


def invoke_model(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int,
    *,
    thinking: bool | None = None,
    json_mode: bool = False,
) -> tuple[str, dict[str, Any]]:
    """Invoke the fixed model and return raw content plus measured metadata."""
    started = time.perf_counter()
    response = get_model(
        max_tokens=max_tokens,
        thinking=thinking,
        json_mode=json_mode,
    ).invoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )
    latency = time.perf_counter() - started
    usage = getattr(response, "usage_metadata", None)
    response_metadata = getattr(response, "response_metadata", None)
    additional_kwargs = getattr(response, "additional_kwargs", None)
    reasoning_content = (
        additional_kwargs.get("reasoning_content")
        if isinstance(additional_kwargs, dict)
        else None
    )
    metadata = {
        "status": "measured" if isinstance(usage, dict) else "unmeasured",
        "input_tokens": usage.get("input_tokens") if isinstance(usage, dict) else None,
        "output_tokens": usage.get("output_tokens") if isinstance(usage, dict) else None,
        "total_tokens": usage.get("total_tokens") if isinstance(usage, dict) else None,
        "model_calls": 1,
        "latency_seconds": round(latency, 6),
        "prompt_characters": len(user_prompt),
        "max_output_tokens": max_tokens,
        "thinking": thinking,
        "json_mode": json_mode,
        "finish_reason": (
            response_metadata.get("finish_reason")
            if isinstance(response_metadata, dict)
            else None
        ),
        "reasoning_content_characters": (
            len(reasoning_content) if isinstance(reasoning_content, str) else None
        ),
    }
    return str(response.content), metadata


def run_map_attempts(
    *,
    batch_id: str,
    cases: list[dict[str, Any]],
    harness: dict[str, str],
    system_prompt: str,
    output_dir: Path,
    max_findings: int,
    max_tokens: int,
    max_prompt_chars: int,
    retries: int,
    invoke: ModelInvoker = invoke_model,
) -> dict[str, Any]:
    """Run and persist all attempts for one map batch."""
    prompt = build_map_prompt(
        batch_id=batch_id,
        harness=harness,
        cases=cases,
        max_findings=max_findings,
    )
    if len(prompt) > max_prompt_chars:
        raise ValueError(
            f"Map prompt {batch_id} has {len(prompt)} characters; limit is "
            f"{max_prompt_chars}"
        )
    allowed_ids = {case["question_id"] for case in cases}
    attempts = []
    for attempt_number in range(1, retries + 2):
        artifact: dict[str, Any] = {
            "batch_id": batch_id,
            "attempt": attempt_number,
            "status": "started",
        }
        try:
            content, usage = invoke(system_prompt, prompt, max_tokens)
            artifact["raw_content"] = content
            artifact["usage"] = usage
            parsed = _parse_json(content)
            validated = validate_map_response(
                parsed,
                batch_id=batch_id,
                allowed_case_ids=allowed_ids,
                max_findings=max_findings,
            )
            artifact["status"] = "valid"
            attempts.append(artifact)
            _write_json(output_dir / f"{batch_id}_attempt_{attempt_number}.json", artifact)
            result = {**validated, "attempts": attempts}
            _write_json(output_dir / f"{batch_id}.json", result)
            return result
        except Exception as exc:
            artifact["status"] = "failed"
            artifact["error"] = f"{type(exc).__name__}: {exc}"
            attempts.append(artifact)
            _write_json(output_dir / f"{batch_id}_attempt_{attempt_number}.json", artifact)
    return {"batch_id": batch_id, "findings": None, "attempts": attempts}


def run_reducer_attempts(
    *,
    findings: list[dict[str, Any]],
    harness: dict[str, str],
    system_prompt: str,
    output_dir: Path,
    max_tokens: int,
    max_prompt_chars: int,
    retries: int,
    invoke: ModelInvoker = invoke_model,
) -> dict[str, Any]:
    """Run the sequential reducer with explicit persisted retry artifacts."""
    clusters = cluster_findings(findings)
    prompt = build_reducer_prompt(
        harness=harness,
        findings=findings,
        clusters=clusters,
    )
    if len(prompt) > max_prompt_chars:
        raise ValueError(
            f"Reducer prompt has {len(prompt)} characters; limit is "
            f"{max_prompt_chars}"
        )
    attempts = []
    for attempt_number in range(1, retries + 2):
        artifact: dict[str, Any] = {
            "attempt": attempt_number,
            "status": "started",
        }
        try:
            content, usage = invoke(system_prompt, prompt, max_tokens)
            artifact["raw_content"] = content
            artifact["usage"] = usage
            parsed = _parse_json(content)
            validated = validate_reducer_response(parsed, findings)
            artifact["status"] = "valid"
            attempts.append(artifact)
            _write_json(
                output_dir / f"reducer_attempt_{attempt_number}.json", artifact
            )
            result = {**validated, "clusters": clusters, "attempts": attempts}
            _write_json(output_dir / "reducer_decision.json", result)
            return result
        except Exception as exc:
            artifact["status"] = "failed"
            artifact["error"] = f"{type(exc).__name__}: {exc}"
            attempts.append(artifact)
            _write_json(
                output_dir / f"reducer_attempt_{attempt_number}.json", artifact
            )
    return {"ledger": None, "proposal": None, "clusters": clusters, "attempts": attempts}


def aggregate_usage(attempt_groups: list[list[dict[str, Any]]]) -> dict[str, Any]:
    """Aggregate usage across valid and failed model-response attempts."""
    totals = {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "model_calls": 0,
        "latency_seconds": 0.0,
    }
    missing = 0
    for attempts in attempt_groups:
        for attempt in attempts:
            totals["model_calls"] += 1
            usage = attempt.get("usage")
            if not isinstance(usage, dict):
                missing += 1
                continue
            call_missing = False
            for field in ("input_tokens", "output_tokens", "total_tokens"):
                value = usage.get(field)
                if isinstance(value, int):
                    totals[field] += value
                else:
                    call_missing = True
            latency = usage.get("latency_seconds")
            if isinstance(latency, (int, float)):
                totals["latency_seconds"] += latency
            else:
                call_missing = True
            missing += int(call_missing)
    totals["latency_seconds"] = round(totals["latency_seconds"], 6)
    totals["calls_with_missing_usage"] = missing
    totals["status"] = "measured" if not missing else "partial"
    return totals


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
