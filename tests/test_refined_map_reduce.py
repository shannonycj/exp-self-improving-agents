import copy

import pytest

from refined_map_reduce import (
    normalize_refined_map_payload,
    validate_refined_map_response,
    validate_refined_reducer_response,
)


def map_finding(case_ids=None):
    return {
        "normalized_failure_mode": "candidate regression",
        "supporting_case_ids": case_ids or [1],
        "evidence": "A better executed candidate was later abandoned.",
        "affected_path": "system_prompt.md",
        "recommended_rule": "Retain a candidate unless fixing a named defect.",
        "generality": "high",
        "confidence": 0.9,
        "likely_benefit": "Prevents final-query degradation.",
        "regression_risk": "Could stop exploration too early.",
        "preserve_behavior": "Allow revisions that fix a named defect.",
    }


def refined_map_payload():
    return {
        "batch_id": "batch_001",
        "findings": [map_finding()],
        "case_dispositions": [
            {
                "question_id": 1,
                "finding_numbers": [1],
                "no_generalizable_finding_reason": None,
                "candidate_regression": True,
                "best_execute_sql_index": 1,
                "regression_execute_sql_index": 2,
            },
            {
                "question_id": 2,
                "finding_numbers": [],
                "no_generalizable_finding_reason": "No safe common rule.",
                "candidate_regression": False,
                "best_execute_sql_index": None,
                "regression_execute_sql_index": None,
            },
        ],
    }


def validated_inputs():
    validated = validate_refined_map_response(
        refined_map_payload(),
        batch_id="batch_001",
        allowed_case_ids={1, 2},
        max_findings=4,
    )
    return validated["findings"], validated["case_dispositions"]


def decision(**overrides):
    value = {
        "decision_id": "D001",
        "finding_ids": ["batch_001-F001"],
        "status": "accepted",
        "enacted": True,
        "addresses_candidate_regression": True,
        "normalized_failure_mode": "candidate regression",
        "decision_reason": "Strong direct evidence.",
        "affected_path": "system_prompt.md",
        "final_rule": "Retain a validated candidate unless fixing a named defect.",
        "independent_batch_count": 1,
        "supporting_batch_ids": ["batch_001"],
        "preservation_constraints": ["Allow justified repairs."],
        "conflicts_with": [],
    }
    value.update(overrides)
    return value


def proposal(reason="Implements D001."):
    return {
        "analysis": "Use one compact retention rule.",
        "changes": [
            {
                "path": "system_prompt.md",
                "content": "Retain a validated candidate unless fixing a named defect.",
                "reason": reason,
            }
        ],
    }


def test_refined_map_requires_every_case_disposition():
    payload = refined_map_payload()
    payload["case_dispositions"].pop()

    with pytest.raises(ValueError, match="omits case dispositions"):
        validate_refined_map_response(
            payload,
            batch_id="batch_001",
            allowed_case_ids={1, 2},
            max_findings=4,
        )


def test_refined_map_normalizes_composite_generality():
    payload = refined_map_payload()
    payload["findings"][0]["generality"] = "medium-high"

    normalized, repairs = normalize_refined_map_payload(payload)

    assert normalized["findings"][0]["generality"] == "medium"
    assert repairs[0]["from"] == "medium-high"
    assert payload["findings"][0]["generality"] == "medium-high"


def test_non_regression_disposition_may_record_best_candidate():
    payload = refined_map_payload()
    payload["case_dispositions"][1]["best_execute_sql_index"] = 2

    result = validate_refined_map_response(
        payload,
        batch_id="batch_001",
        allowed_case_ids={1, 2},
        max_findings=4,
    )

    assert result["case_dispositions"][1]["best_execute_sql_index"] == 2


def test_refined_map_requires_matching_finding_support():
    payload = refined_map_payload()
    payload["case_dispositions"][0]["finding_numbers"] = []
    payload["case_dispositions"][0][
        "no_generalizable_finding_reason"
    ] = "No finding."
    payload["case_dispositions"][0]["candidate_regression"] = False
    payload["case_dispositions"][0]["best_execute_sql_index"] = None
    payload["case_dispositions"][0]["regression_execute_sql_index"] = None

    with pytest.raises(ValueError, match="support and case dispositions"):
        validate_refined_map_response(
            payload,
            batch_id="batch_001",
            allowed_case_ids={1, 2},
            max_findings=4,
        )


def test_refined_reducer_emits_passing_critic():
    findings, dispositions = validated_inputs()
    payload = {"ledger": [decision()], "proposal": proposal()}

    validated, critic = validate_refined_reducer_response(
        payload,
        findings=findings,
        dispositions=dispositions,
        max_enacted_decisions=6,
        max_proposal_characters=3000,
    )

    assert validated == payload
    assert critic["passed"] is True
    assert critic["case_count"] == 2
    assert critic["enacted_decision_count"] == 1
    assert critic["candidate_regression_case_ids"] == [1]
    assert critic["candidate_regression_decision_ids"] == ["D001"]


def test_refined_reducer_requires_enacted_decision_traceability():
    findings, dispositions = validated_inputs()
    payload = {"ledger": [decision()], "proposal": proposal("General reason.")}

    with pytest.raises(ValueError, match="does not cite enacted decision"):
        validate_refined_reducer_response(
            payload,
            findings=findings,
            dispositions=dispositions,
            max_enacted_decisions=6,
            max_proposal_characters=3000,
        )


def test_refined_reducer_requires_candidate_regression_action():
    findings, dispositions = validated_inputs()
    payload = {
        "ledger": [decision(addresses_candidate_regression=False)],
        "proposal": proposal(),
    }

    with pytest.raises(ValueError, match="candidate-regression decision"):
        validate_refined_reducer_response(
            payload,
            findings=findings,
            dispositions=dispositions,
            max_enacted_decisions=6,
            max_proposal_characters=3000,
        )


def test_refined_reducer_enforces_instruction_budget():
    findings, dispositions = validated_inputs()
    payload = {"ledger": [decision()], "proposal": proposal()}
    oversized = copy.deepcopy(payload)
    oversized["proposal"]["changes"][0]["content"] = "x" * 3001

    with pytest.raises(ValueError, match="replacement characters"):
        validate_refined_reducer_response(
            oversized,
            findings=findings,
            dispositions=dispositions,
            max_enacted_decisions=6,
            max_proposal_characters=3000,
        )


def test_accepted_decision_cannot_be_silently_unenacted():
    findings, dispositions = validated_inputs()
    item = decision()
    item["enacted"] = False
    payload = {"ledger": [item], "proposal": proposal()}

    with pytest.raises(ValueError, match="must be enacted"):
        validate_refined_reducer_response(
            payload,
            findings=findings,
            dispositions=dispositions,
            max_enacted_decisions=6,
            max_proposal_characters=3000,
        )
