"""Selective, case-complete MapReduce reflection for Phase 2.1."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

from map_reduce_reflection import (
    LEDGER_STATUSES,
    ModelInvoker,
    _parse_json,
    cluster_findings,
    validate_map_response,
    validate_reducer_response,
)


REFINED_LEDGER_STATUSES = LEDGER_STATUSES | {
    "deferred",
    "covered_by_existing_rule",
}
DISPOSITION_FIELDS = {
    "question_id",
    "finding_numbers",
    "no_generalizable_finding_reason",
    "candidate_regression",
    "best_execute_sql_index",
    "regression_execute_sql_index",
}
REFINED_DECISION_EXTRA_FIELDS = {
    "enacted",
    "addresses_candidate_regression",
}


def normalize_refined_map_payload(
    payload: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Apply narrowly defined repairs for underspecified map contract fields."""
    normalized = deepcopy(payload)
    repairs = []
    for index, finding in enumerate(normalized.get("findings", []), start=1):
        if finding.get("generality") == "medium-high":
            finding["generality"] = "medium"
            repairs.append(
                {
                    "path": f"findings[{index}].generality",
                    "from": "medium-high",
                    "to": "medium",
                    "reason": "Map prompt omitted the closed generality vocabulary.",
                }
            )
    return normalized, repairs


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _nonempty(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    if len(value) > 2000:
        raise ValueError(f"{field} exceeds 2000 characters")
    return value.strip()


def _positive_index(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer")
    return value


def validate_refined_map_response(
    payload: dict[str, Any],
    *,
    batch_id: str,
    allowed_case_ids: set[Any],
    max_findings: int,
) -> dict[str, Any]:
    """Validate atomic findings plus an explicit disposition for every case."""
    if set(payload) != {"batch_id", "findings", "case_dispositions"}:
        raise ValueError(
            "Refined map response must contain batch_id, findings, and "
            "case_dispositions"
        )
    validated = validate_map_response(
        {"batch_id": payload["batch_id"], "findings": payload["findings"]},
        batch_id=batch_id,
        allowed_case_ids=allowed_case_ids,
        max_findings=max_findings,
    )
    dispositions = payload["case_dispositions"]
    if not isinstance(dispositions, list):
        raise ValueError("case_dispositions must be a list")
    by_case: dict[Any, dict[str, Any]] = {}
    normalized = []
    finding_count = len(validated["findings"])
    for index, disposition in enumerate(dispositions, start=1):
        if not isinstance(disposition, dict) or set(disposition) != DISPOSITION_FIELDS:
            raise ValueError(
                f"Disposition {index} must contain exactly "
                f"{sorted(DISPOSITION_FIELDS)}"
            )
        question_id = disposition["question_id"]
        if question_id not in allowed_case_ids:
            raise ValueError(f"Disposition {index} cites a case outside its batch")
        if question_id in by_case:
            raise ValueError(f"Duplicate disposition for question {question_id}")
        finding_numbers = disposition["finding_numbers"]
        if not isinstance(finding_numbers, list) or len(finding_numbers) != len(
            set(finding_numbers)
        ):
            raise ValueError(f"Disposition {index} has invalid finding_numbers")
        for number in finding_numbers:
            if (
                isinstance(number, bool)
                or not isinstance(number, int)
                or not 1 <= number <= finding_count
            ):
                raise ValueError(
                    f"Disposition {index} references invalid finding number {number}"
                )
        reason = disposition["no_generalizable_finding_reason"]
        if finding_numbers:
            if reason is not None:
                raise ValueError(
                    f"Disposition {index} must use null reason when findings exist"
                )
        else:
            reason = _nonempty(reason, "no_generalizable_finding_reason")
        candidate_regression = disposition["candidate_regression"]
        if not isinstance(candidate_regression, bool):
            raise ValueError(f"Disposition {index} candidate_regression must be boolean")
        best_index = disposition["best_execute_sql_index"]
        regression_index = disposition["regression_execute_sql_index"]
        if candidate_regression:
            if not finding_numbers:
                raise ValueError(
                    "Candidate-regression dispositions must reference a finding"
                )
            best_index = _positive_index(best_index, "best_execute_sql_index")
            regression_index = _positive_index(
                regression_index, "regression_execute_sql_index"
            )
            if regression_index <= best_index:
                raise ValueError(
                    "regression_execute_sql_index must follow best_execute_sql_index"
                )
        else:
            if best_index is not None:
                best_index = _positive_index(best_index, "best_execute_sql_index")
            if regression_index is not None:
                raise ValueError(
                    "Non-regression dispositions must use a null regression index"
                )
        finding_ids = [
            validated["findings"][number - 1]["finding_id"]
            for number in finding_numbers
        ]
        value = {
            "question_id": question_id,
            "finding_ids": finding_ids,
            "no_generalizable_finding_reason": reason,
            "candidate_regression": candidate_regression,
            "best_execute_sql_index": best_index,
            "regression_execute_sql_index": regression_index,
        }
        by_case[question_id] = value
        normalized.append(value)
    if set(by_case) != allowed_case_ids:
        missing = sorted(allowed_case_ids - set(by_case))
        raise ValueError(f"Map response omits case dispositions: {missing}")
    for number, finding in enumerate(validated["findings"], start=1):
        cited_cases = {
            disposition["question_id"]
            for disposition in dispositions
            if number in disposition["finding_numbers"]
        }
        if cited_cases != set(finding["supporting_case_ids"]):
            raise ValueError(
                f"Finding {number} support and case dispositions do not match"
            )
    return {
        "batch_id": batch_id,
        "findings": validated["findings"],
        "case_dispositions": normalized,
    }


def build_refined_reducer_prompt(
    *,
    harness: dict[str, str],
    findings: list[dict[str, Any]],
    dispositions: list[dict[str, Any]],
    clusters: list[dict[str, Any]],
    max_enacted_decisions: int,
    max_proposal_characters: int,
) -> str:
    return (
        f"MAX ENACTED DECISIONS: {max_enacted_decisions}\n"
        f"MAX REPLACEMENT CHARACTERS: {max_proposal_characters}\n\n"
        "CURRENT EDITABLE HARNESS:\n"
        + json.dumps(harness, ensure_ascii=False, indent=2)
        + "\n\nVALIDATED MAP FINDINGS:\n"
        + json.dumps(findings, ensure_ascii=False, indent=2)
        + "\n\nCASE DISPOSITIONS:\n"
        + json.dumps(dispositions, ensure_ascii=False, indent=2)
        + "\n\nDETERMINISTIC CLUSTER HINTS:\n"
        + json.dumps(clusters, ensure_ascii=False, indent=2)
    )


def validate_refined_reducer_response(
    payload: dict[str, Any],
    *,
    findings: list[dict[str, Any]],
    dispositions: list[dict[str, Any]],
    max_enacted_decisions: int,
    max_proposal_characters: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate selective enactment and return a deterministic critic report."""
    if set(payload) != {"ledger", "proposal"}:
        raise ValueError("Reducer response must contain exactly ledger and proposal")
    refined_ledger = payload["ledger"]
    if not isinstance(refined_ledger, list):
        raise ValueError("Reducer ledger must be a list")
    transformed_ledger = []
    for index, decision in enumerate(refined_ledger, start=1):
        if not isinstance(decision, dict):
            raise ValueError(f"Decision {index} must be an object")
        base = {
            key: value
            for key, value in decision.items()
            if key not in REFINED_DECISION_EXTRA_FIELDS
        }
        if set(decision) != set(base) | REFINED_DECISION_EXTRA_FIELDS:
            raise ValueError(f"Decision {index} has invalid refined fields")
        status = decision.get("status")
        if status not in REFINED_LEDGER_STATUSES:
            raise ValueError(f"Decision {index} has invalid status: {status}")
        enacted = decision.get("enacted")
        addresses = decision.get("addresses_candidate_regression")
        if not isinstance(enacted, bool) or not isinstance(addresses, bool):
            raise ValueError(f"Decision {index} refined flags must be boolean")
        if enacted and status not in {"accepted", "merged"}:
            raise ValueError("Only accepted or merged decisions may be enacted")
        if status in {"accepted", "merged"} and not enacted:
            raise ValueError("Accepted or merged decisions must be enacted")
        if addresses and not enacted:
            raise ValueError(
                "A candidate-regression decision must be enacted to address it"
            )
        mapped_status = status
        if status == "covered_by_existing_rule":
            mapped_status = "accepted"
        elif status == "deferred":
            mapped_status = "rejected"
        base["status"] = mapped_status
        transformed_ledger.append(base)
    transformed = {
        "ledger": transformed_ledger,
        "proposal": payload["proposal"],
    }
    validate_reducer_response(transformed, findings)
    enacted = [decision for decision in refined_ledger if decision["enacted"]]
    if len(enacted) > max_enacted_decisions:
        raise ValueError(
            f"Reducer enacted {len(enacted)} decisions; limit is "
            f"{max_enacted_decisions}"
        )
    changes = payload["proposal"]["changes"]
    replacement_characters = sum(len(change["content"]) for change in changes)
    if replacement_characters > max_proposal_characters:
        raise ValueError(
            f"Proposal has {replacement_characters} replacement characters; "
            f"limit is {max_proposal_characters}"
        )
    for decision in enacted:
        matching = [
            change for change in changes if change["path"] == decision["affected_path"]
        ]
        if not matching:
            raise ValueError(
                f"Enacted decision {decision['decision_id']} has no proposal change"
            )
        if not any(decision["decision_id"] in change["reason"] for change in matching):
            raise ValueError(
                f"Proposal reason does not cite enacted decision "
                f"{decision['decision_id']}"
            )
    for change in changes:
        if not any(
            decision["enacted"] and decision["affected_path"] == change["path"]
            for decision in refined_ledger
        ):
            raise ValueError(f"Proposal path lacks an enacted decision: {change['path']}")
    candidate_dispositions = [
        disposition
        for disposition in dispositions
        if disposition["candidate_regression"]
    ]
    candidate_finding_ids = {
        finding_id
        for disposition in candidate_dispositions
        for finding_id in disposition["finding_ids"]
    }
    candidate_decisions = [
        decision
        for decision in enacted
        if decision["addresses_candidate_regression"]
        and candidate_finding_ids.intersection(decision["finding_ids"])
    ]
    if candidate_dispositions and not candidate_decisions:
        raise ValueError(
            "Reducer did not enact a traceable candidate-regression decision"
        )
    critic = {
        "schema_version": "phase2-proposal-critic-v1",
        "case_count": len(dispositions),
        "cases_with_findings": sum(bool(item["finding_ids"]) for item in dispositions),
        "cases_without_generalizable_findings": sum(
            not item["finding_ids"] for item in dispositions
        ),
        "finding_count": len(findings),
        "ledger_decision_count": len(refined_ledger),
        "enacted_decision_count": len(enacted),
        "max_enacted_decisions": max_enacted_decisions,
        "replacement_characters": replacement_characters,
        "max_replacement_characters": max_proposal_characters,
        "candidate_regression_case_ids": [
            item["question_id"] for item in candidate_dispositions
        ],
        "candidate_regression_decision_ids": [
            item["decision_id"] for item in candidate_decisions
        ],
        "passed": True,
    }
    return payload, critic


def run_refined_map_attempts(
    *,
    batch_id: str,
    cases: list[dict[str, Any]],
    harness: dict[str, str],
    system_prompt: str,
    output_dir: Path,
    max_findings: int,
    max_tokens: int,
    max_prompt_chars: int,
    invoke: ModelInvoker,
) -> dict[str, Any]:
    """Run one no-retry refined map call and persist its raw response."""
    from map_reduce_reflection import build_map_prompt

    prompt = build_map_prompt(
        batch_id=batch_id,
        harness=harness,
        cases=cases,
        max_findings=max_findings,
    )
    if len(prompt) > max_prompt_chars:
        raise ValueError(f"Refined map prompt {batch_id} exceeds its size limit")
    artifact: dict[str, Any] = {"batch_id": batch_id, "attempt": 1}
    try:
        content, usage = invoke(system_prompt, prompt, max_tokens)
        artifact["raw_content"] = content
        artifact["usage"] = usage
        payload, normalizations = normalize_refined_map_payload(_parse_json(content))
        artifact["normalizations"] = normalizations
        result = validate_refined_map_response(
            payload,
            batch_id=batch_id,
            allowed_case_ids={case["question_id"] for case in cases},
            max_findings=max_findings,
        )
        artifact["status"] = "valid"
        _write_json(output_dir / f"{batch_id}_attempt_1.json", artifact)
        value = {**result, "attempts": [artifact]}
        _write_json(output_dir / f"{batch_id}.json", value)
        return value
    except Exception as exc:
        artifact["status"] = "failed"
        artifact["error"] = f"{type(exc).__name__}: {exc}"
        _write_json(output_dir / f"{batch_id}_attempt_1.json", artifact)
        return {
            "batch_id": batch_id,
            "findings": None,
            "case_dispositions": None,
            "attempts": [artifact],
        }


def run_refined_reducer_attempt(
    *,
    findings: list[dict[str, Any]],
    dispositions: list[dict[str, Any]],
    harness: dict[str, str],
    system_prompt: str,
    output_dir: Path,
    max_tokens: int,
    max_prompt_chars: int,
    max_enacted_decisions: int,
    max_proposal_characters: int,
    invoke: ModelInvoker,
) -> dict[str, Any]:
    """Run one no-retry selective reducer and persist its critic report."""
    clusters = cluster_findings(findings)
    prompt = build_refined_reducer_prompt(
        harness=harness,
        findings=findings,
        dispositions=dispositions,
        clusters=clusters,
        max_enacted_decisions=max_enacted_decisions,
        max_proposal_characters=max_proposal_characters,
    )
    if len(prompt) > max_prompt_chars:
        raise ValueError("Refined reducer prompt exceeds its size limit")
    artifact: dict[str, Any] = {"attempt": 1}
    try:
        content, usage = invoke(system_prompt, prompt, max_tokens)
        artifact["raw_content"] = content
        artifact["usage"] = usage
        validated, critic = validate_refined_reducer_response(
            _parse_json(content),
            findings=findings,
            dispositions=dispositions,
            max_enacted_decisions=max_enacted_decisions,
            max_proposal_characters=max_proposal_characters,
        )
        artifact["status"] = "valid"
        _write_json(output_dir / "reducer_attempt_1.json", artifact)
        result = {
            **validated,
            "clusters": clusters,
            "attempts": [artifact],
            "critic": critic,
        }
        _write_json(output_dir / "reducer_decision.json", result)
        _write_json(output_dir / "proposal_critic.json", critic)
        return result
    except Exception as exc:
        artifact["status"] = "failed"
        artifact["error"] = f"{type(exc).__name__}: {exc}"
        _write_json(output_dir / "reducer_attempt_1.json", artifact)
        return {
            "ledger": None,
            "proposal": None,
            "clusters": clusters,
            "attempts": [artifact],
        }
