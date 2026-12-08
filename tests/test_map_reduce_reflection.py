import json

import pytest

from map_reduce_reflection import (
    MAX_PROPOSED_FILE_CHARS,
    build_batches,
    cluster_findings,
    run_map_attempts,
    validate_map_response,
    validate_reducer_response,
)


def raw_finding(case_id, *, mode="extra columns", rule="Select only requested fields"):
    return {
        "normalized_failure_mode": mode,
        "supporting_case_ids": [case_id],
        "evidence": "The predicted result returned an unrequested column.",
        "affected_path": "system_prompt.md",
        "recommended_rule": rule,
        "generality": "high",
        "confidence": 0.9,
        "likely_benefit": "Improves output shape.",
        "regression_risk": "Could omit a requested diagnostic field.",
        "preserve_behavior": "Keep explicitly requested fields.",
    }


def validated_finding(batch_id, case_id, **kwargs):
    payload = {
        "batch_id": batch_id,
        "findings": [raw_finding(case_id, **kwargs)],
    }
    return validate_map_response(
        payload,
        batch_id=batch_id,
        allowed_case_ids={case_id},
        max_findings=4,
    )["findings"][0]


def decision(
    decision_id,
    findings,
    *,
    status="merged",
    final_rule="Select exactly the requested output fields.",
    conflicts_with=None,
):
    batches = sorted({finding["batch_id"] for finding in findings})
    return {
        "decision_id": decision_id,
        "finding_ids": [finding["finding_id"] for finding in findings],
        "status": status,
        "normalized_failure_mode": "extra columns",
        "decision_reason": "Independent batches support the same rule.",
        "affected_path": "system_prompt.md",
        "final_rule": final_rule,
        "independent_batch_count": len(batches),
        "supporting_batch_ids": batches,
        "preservation_constraints": ["Keep explicitly requested fields."],
        "conflicts_with": conflicts_with or [],
    }


def test_deterministic_batching_records_membership():
    traces = [{"question_id": value} for value in (9, 3, 7, 1, 5)]

    first, first_record = build_batches(traces, 2)
    second, second_record = build_batches(traces, 2)

    assert first == second
    assert first_record == second_record
    assert [item["question_ids"] for item in first_record["batches"]] == [
        [9, 3],
        [7, 1],
        [5],
    ]


def test_map_schema_rejects_out_of_batch_case_and_extra_fields():
    payload = {"batch_id": "batch_001", "findings": [raw_finding(2)]}
    with pytest.raises(ValueError, match="outside its batch"):
        validate_map_response(
            payload,
            batch_id="batch_001",
            allowed_case_ids={1},
            max_findings=4,
        )

    payload["findings"][0]["unexpected"] = True
    with pytest.raises(ValueError, match="exactly"):
        validate_map_response(
            payload,
            batch_id="batch_001",
            allowed_case_ids={2},
            max_findings=4,
        )


def test_duplicate_clustering_and_conflict_hint():
    first = validated_finding("batch_001", 1, rule="Select only requested fields")
    second = validated_finding("batch_002", 2, rule="Return every useful field")

    clusters = cluster_findings([first, second])

    assert len(clusters) == 1
    assert clusters[0]["independent_batch_count"] == 2
    assert clusters[0]["potential_conflict"] is True


def test_reducer_validates_merged_traceability_and_noop():
    first = validated_finding("batch_001", 1)
    second = validated_finding("batch_002", 2)
    findings = [first, second]
    merged = {
        "ledger": [decision("D001", findings)],
        "proposal": {
            "analysis": "Two batches support one output-shape rule.",
            "changes": [
                {
                    "path": "system_prompt.md",
                    "content": "Select exactly the fields requested by the question.",
                    "reason": "Supported by D001.",
                }
            ],
        },
    }
    assert validate_reducer_response(merged, findings) == merged

    rejected = decision(
        "D001",
        findings,
        status="rejected",
        final_rule=None,
    )
    noop = {
        "ledger": [rejected],
        "proposal": {
            "analysis": "Evidence does not justify a safe general edit.",
            "changes": [],
        },
    }
    assert validate_reducer_response(noop, findings) == noop


def test_reducer_reports_conflicts_and_rejects_unbacked_or_oversized_changes():
    first = validated_finding("batch_001", 1)
    second = validated_finding("batch_002", 2, mode="wrong join")
    conflict_a = decision(
        "D001",
        [first],
        status="conflicting",
        final_rule=None,
        conflicts_with=["D002"],
    )
    conflict_b = decision(
        "D002",
        [second],
        status="conflicting",
        final_rule=None,
        conflicts_with=["D001"],
    )
    payload = {
        "ledger": [conflict_a, conflict_b],
        "proposal": {"analysis": "Conflicting evidence.", "changes": []},
    }
    assert validate_reducer_response(payload, [first, second]) == payload

    accepted = decision("D001", [first], status="accepted")
    unbacked = {
        "ledger": [accepted],
        "proposal": {
            "analysis": "Unsupported tool edit.",
            "changes": [
                {
                    "path": "tools/execute_sql.md",
                    "content": "Validate output.",
                    "reason": "No matching ledger path.",
                }
            ],
        },
    }
    with pytest.raises(ValueError, match="lacks an accepted decision"):
        validate_reducer_response(unbacked, [first])

    oversized = {
        "ledger": [accepted],
        "proposal": {
            "analysis": "Oversized edit.",
            "changes": [
                {
                    "path": "system_prompt.md",
                    "content": "x" * (MAX_PROPOSED_FILE_CHARS + 1),
                    "reason": "Too large.",
                }
            ],
        },
    }
    with pytest.raises(ValueError, match="size limit"):
        validate_reducer_response(oversized, [first])


def test_map_retry_persists_failed_and_valid_attempts(tmp_path):
    responses = iter(
        [
            "not json",
            json.dumps(
                {
                    "batch_id": "batch_001",
                    "findings": [raw_finding(1)],
                }
            ),
        ]
    )

    def invoke(system_prompt, user_prompt, max_tokens):
        return next(responses), {
            "status": "measured",
            "input_tokens": 10,
            "output_tokens": 5,
            "total_tokens": 15,
            "model_calls": 1,
            "latency_seconds": 0.1,
        }

    result = run_map_attempts(
        batch_id="batch_001",
        cases=[{"question_id": 1}],
        harness={"system_prompt.md": "prompt"},
        system_prompt="map",
        output_dir=tmp_path,
        max_findings=4,
        max_tokens=100,
        max_prompt_chars=10000,
        retries=1,
        invoke=invoke,
    )

    assert len(result["attempts"]) == 2
    assert result["attempts"][0]["status"] == "failed"
    assert result["attempts"][1]["status"] == "valid"
    assert (tmp_path / "batch_001_attempt_1.json").is_file()
    assert (tmp_path / "batch_001.json").is_file()


def test_map_prompt_limit_fails_before_model_call(tmp_path):
    called = False

    def invoke(system_prompt, user_prompt, max_tokens):
        nonlocal called
        called = True
        return "{}", {}

    with pytest.raises(ValueError, match="limit"):
        run_map_attempts(
            batch_id="batch_001",
            cases=[{"question_id": 1, "question": "large" * 100}],
            harness={"system_prompt.md": "prompt"},
            system_prompt="map",
            output_dir=tmp_path,
            max_findings=4,
            max_tokens=100,
            max_prompt_chars=10,
            retries=0,
            invoke=invoke,
        )
    assert called is False
