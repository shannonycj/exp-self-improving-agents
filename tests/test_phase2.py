import json
import re

import pytest

import phase2
from experiment_protocol import load_dataset_manifest
from harness import HARNESS_FILES, HarnessVersion


def make_snapshot(tmp_path):
    path = tmp_path / "plugins" / "source" / "v0"
    for relative in HARNESS_FILES:
        target = path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"content for {relative}\n", encoding="utf-8")
    return HarnessVersion("source", 0, path)


def make_fixed_traces(path, snapshot):
    manifest = load_dataset_manifest()
    rows = [
        {
            "question_id": question_id,
            "db_id": "financial",
            "dataset_hash": manifest["sha256"],
            "question": f"question {question_id}",
            "reference_sql": "SELECT 1",
            "predicted_sql": "SELECT 2",
            "evaluation": {"correct": False, "reason": "result_mismatch"},
            "tool_calls": [],
            "harness": snapshot.metadata(),
        }
        for question_id in manifest["ordered_question_ids"]
    ]
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )


def make_traces_with_failure_count(path, snapshot, failure_count):
    manifest = load_dataset_manifest()
    rows = []
    for index, question_id in enumerate(manifest["ordered_question_ids"]):
        correct = index >= failure_count
        rows.append(
            {
                "question_id": question_id,
                "db_id": "financial",
                "dataset_hash": manifest["sha256"],
                "question": f"question {question_id}",
                "reference_sql": "SELECT 1",
                "predicted_sql": "SELECT 1" if correct else "SELECT 2",
                "evaluation": {
                    "correct": correct,
                    "reason": "result_match" if correct else "result_mismatch",
                },
                "tool_calls": [],
                "harness": snapshot.metadata(),
            }
        )
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )


def usage():
    return {
        "status": "measured",
        "input_tokens": 10,
        "output_tokens": 5,
        "total_tokens": 15,
        "model_calls": 1,
        "latency_seconds": 0.1,
    }


def map_payload(user_prompt):
    batch_id = re.search(r"BATCH ID: (batch_\d+)", user_prompt).group(1)
    case_id = int(re.search(r'"question_id": (\d+)', user_prompt).group(1))
    return {
        "batch_id": batch_id,
        "findings": [
            {
                "normalized_failure_mode": f"mode {batch_id}",
                "supporting_case_ids": [case_id],
                "evidence": "Observed mismatch.",
                "affected_path": "system_prompt.md",
                "recommended_rule": "Use a general output rule.",
                "generality": "high",
                "confidence": 0.8,
                "likely_benefit": "Improves results.",
                "regression_risk": "Could overconstrain output.",
                "preserve_behavior": "Keep requested fields.",
            }
        ],
    }


def test_partial_map_failure_is_explicit_and_skips_reducer(tmp_path, monkeypatch):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})
    monkeypatch.setattr(phase2, "_validate_m2_selection", lambda *args: None)

    def invoke(system_prompt, user_prompt, max_tokens):
        if "batch_002" in user_prompt:
            return "invalid json", usage()
        return json.dumps(map_payload(user_prompt)), usage()

    output_dir = tmp_path / "m2"
    with pytest.raises(RuntimeError, match="batch_002"):
        phase2.run_mapreduce_treatment(
            trace_path=trace_path,
            output_dir=output_dir,
            method="m2",
            invoke=invoke,
        )

    manifest = json.loads((output_dir / "treatment_manifest.json").read_text())
    assert manifest["status"] == "map_failed"
    assert manifest["failed_batches"] == ["batch_002"]
    assert (output_dir / "maps" / "batch_001.json").is_file()
    assert not (output_dir / "reducer_decision.json").exists()


def test_mapreduce_noop_reducer_is_complete_and_traceable(tmp_path, monkeypatch):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})
    monkeypatch.setattr(phase2, "_validate_m2_selection", lambda *args: None)

    def invoke(system_prompt, user_prompt, max_tokens):
        if "map reviewer" in system_prompt:
            return json.dumps(map_payload(user_prompt)), usage()
        finding_ids = sorted(set(re.findall(r'"finding_id": "([^"]+)"', user_prompt)))
        ledger = []
        for index, finding_id in enumerate(finding_ids, start=1):
            batch_id = finding_id.split("-F", 1)[0]
            ledger.append(
                {
                    "decision_id": f"D{index:03d}",
                    "finding_ids": [finding_id],
                    "status": "rejected",
                    "normalized_failure_mode": "weak evidence",
                    "decision_reason": "One batch is insufficient.",
                    "affected_path": "system_prompt.md",
                    "final_rule": None,
                    "independent_batch_count": 1,
                    "supporting_batch_ids": [batch_id],
                    "preservation_constraints": ["Keep current behavior."],
                    "conflicts_with": [],
                }
            )
        payload = {
            "ledger": ledger,
            "proposal": {
                "analysis": "No safe general change is supported.",
                "changes": [],
            },
        }
        return json.dumps(payload), usage()

    output_dir = tmp_path / "m2"
    proposal = phase2.run_mapreduce_treatment(
        trace_path=trace_path,
        output_dir=output_dir,
        method="m2",
        invoke=invoke,
    )

    manifest = json.loads((output_dir / "treatment_manifest.json").read_text())
    reducer = json.loads((output_dir / "reducer_decision.json").read_text())
    assert proposal["changes"] == []
    assert manifest["status"] == "complete"
    assert manifest["finding_count"] == 2
    assert len(reducer["ledger"]) == 2
    assert manifest["usage"]["total"]["model_calls"] == 3


def test_m3_uses_generous_thinking_json_calls(tmp_path, monkeypatch):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})
    observed = []

    def invoke(system_prompt, user_prompt, max_tokens, **kwargs):
        observed.append({"max_tokens": max_tokens, **kwargs})
        if "map reviewer" in system_prompt:
            return json.dumps(map_payload(user_prompt)), usage()
        finding_ids = sorted(set(re.findall(r'"finding_id": "([^"]+)"', user_prompt)))
        ledger = []
        for index, finding_id in enumerate(finding_ids, start=1):
            batch_id = finding_id.split("-F", 1)[0]
            ledger.append(
                {
                    "decision_id": f"D{index:03d}",
                    "finding_ids": [finding_id],
                    "status": "rejected",
                    "normalized_failure_mode": "weak evidence",
                    "decision_reason": "Insufficient support.",
                    "affected_path": "system_prompt.md",
                    "final_rule": None,
                    "independent_batch_count": 1,
                    "supporting_batch_ids": [batch_id],
                    "preservation_constraints": ["Keep current behavior."],
                    "conflicts_with": [],
                }
            )
        return json.dumps(
            {
                "ledger": ledger,
                "proposal": {"analysis": "No safe change.", "changes": []},
            }
        ), usage()

    monkeypatch.setattr(phase2, "invoke_model", invoke)
    result = phase2.run_mapreduce_treatment(
        trace_path=trace_path,
        output_dir=tmp_path / "m3",
        method="m3",
        invoke=phase2.invoke_model,
    )

    assert result["changes"] == []
    assert len(observed) == 11
    assert all(
        call
        == {
            "max_tokens": 32000,
            "thinking": True,
            "json_mode": True,
        }
        for call in observed
    )


def test_m3r_runs_case_complete_maps_and_deterministic_critic(
    tmp_path, monkeypatch
):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_traces_with_failure_count(trace_path, snapshot, 32)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})
    observed = []

    def invoke(system_prompt, user_prompt, max_tokens, **kwargs):
        observed.append({"max_tokens": max_tokens, **kwargs})
        if "map reviewer" in system_prompt:
            batch_id = re.search(r"BATCH ID: (batch_\d+)", user_prompt).group(1)
            case_ids = list(
                dict.fromkeys(
                    int(value)
                    for value in re.findall(r'"question_id": (\d+)', user_prompt)
                )
            )
            payload = {
                "batch_id": batch_id,
                "findings": [
                    {
                        "normalized_failure_mode": "candidate regression",
                        "supporting_case_ids": case_ids,
                        "evidence": "A useful candidate was later abandoned.",
                        "affected_path": "system_prompt.md",
                        "recommended_rule": "Retain a validated candidate.",
                        "generality": "high",
                        "confidence": 0.9,
                        "likely_benefit": "Avoids late regressions.",
                        "regression_risk": "May stop exploration too early.",
                        "preserve_behavior": "Continue when validation fails.",
                    }
                ],
                "case_dispositions": [
                    {
                        "question_id": case_id,
                        "finding_numbers": [1],
                        "no_generalizable_finding_reason": None,
                        "candidate_regression": True,
                        "best_execute_sql_index": 1,
                        "regression_execute_sql_index": 2,
                    }
                    for case_id in case_ids
                ],
            }
            return json.dumps(payload), usage()
        finding_ids = sorted(set(re.findall(r'"finding_id": "([^"]+)"', user_prompt)))
        batch_ids = sorted({item.split("-F", 1)[0] for item in finding_ids})
        return json.dumps(
            {
                "ledger": [
                    {
                        "decision_id": "D001",
                        "finding_ids": finding_ids,
                        "status": "merged",
                        "enacted": True,
                        "addresses_candidate_regression": True,
                        "normalized_failure_mode": "candidate regression",
                        "decision_reason": "Supported in every batch.",
                        "affected_path": "system_prompt.md",
                        "final_rule": "Retain a validated candidate.",
                        "independent_batch_count": len(batch_ids),
                        "supporting_batch_ids": batch_ids,
                        "preservation_constraints": [
                            "Continue when validation fails."
                        ],
                        "conflicts_with": [],
                    }
                ],
                "proposal": {
                    "analysis": "Use one compact retention rule.",
                    "changes": [
                        {
                            "path": "system_prompt.md",
                            "content": "Retain a validated candidate.\n",
                            "reason": "Implements D001.",
                        }
                    ],
                },
            }
        ), usage()

    monkeypatch.setattr(phase2, "invoke_model", invoke)
    output_dir = tmp_path / "m3r"
    proposal = phase2.run_mapreduce_treatment(
        trace_path=trace_path,
        output_dir=output_dir,
        method="m3r",
        invoke=phase2.invoke_model,
    )

    critic = json.loads((output_dir / "proposal_critic.json").read_text())
    dispositions = json.loads((output_dir / "case_dispositions.json").read_text())
    assert proposal["changes"][0]["reason"] == "Implements D001."
    assert critic["passed"] is True
    assert critic["case_count"] == 32
    assert critic["enacted_decision_count"] == 1
    assert len(dispositions["case_dispositions"]) == 32
    assert len(observed) == 5
    assert all(
        call
        == {
            "max_tokens": 32000,
            "thinking": True,
            "json_mode": True,
        }
        for call in observed
    )


def test_reducer_orchestration_failure_is_recorded(tmp_path, monkeypatch):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})
    monkeypatch.setattr(phase2, "_validate_m2_selection", lambda *args: None)
    monkeypatch.setitem(
        phase2.PHASE2_CONFIGS["m2"], "reducer_max_prompt_characters", 1
    )

    def invoke(system_prompt, user_prompt, max_tokens):
        return json.dumps(map_payload(user_prompt)), usage()

    output_dir = tmp_path / "m2"
    with pytest.raises(ValueError, match="Reducer prompt"):
        phase2.run_mapreduce_treatment(
            trace_path=trace_path,
            output_dir=output_dir,
            method="m2",
            invoke=invoke,
        )

    manifest = json.loads((output_dir / "treatment_manifest.json").read_text())
    assert manifest["status"] == "reducer_failed"
    assert "Reducer prompt" in manifest["error"]


def test_single_reflection_resume_preserves_failed_attempts(tmp_path, monkeypatch):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})
    monkeypatch.setitem(phase2.PHASE2_CONFIGS["m1"], "retries", 0)

    output_dir = tmp_path / "m1"

    def invalid_invoke(system_prompt, user_prompt, max_tokens):
        return "", usage()

    with pytest.raises(RuntimeError, match="JSONDecodeError"):
        phase2.run_single_expanded(
            trace_path=trace_path,
            output_dir=output_dir,
            invoke=invalid_invoke,
        )

    assert (output_dir / "single_attempt_1.json").is_file()
    assert not (output_dir / "single_attempt_2.json").exists()

    proposal = {
        "analysis": "No safe change is supported.",
        "changes": [],
    }

    def valid_invoke(system_prompt, user_prompt, max_tokens):
        return json.dumps(proposal), usage()

    result = phase2.run_single_expanded(
        trace_path=trace_path,
        output_dir=output_dir,
        resume=True,
        invoke=valid_invoke,
    )

    manifest = json.loads((output_dir / "treatment_manifest.json").read_text())
    assert result == proposal
    assert manifest["status"] == "complete"
    assert manifest["usage"]["total"]["model_calls"] == 2
    assert (output_dir / "single_attempt_2.json").is_file()


def test_m1_locks_after_recorded_retry_sequence(tmp_path, monkeypatch):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})

    def invalid_invoke(system_prompt, user_prompt, max_tokens):
        return "", usage()

    output_dir = tmp_path / "m1"
    with pytest.raises(RuntimeError):
        phase2.run_single_expanded(
            trace_path=trace_path,
            output_dir=output_dir,
            invoke=invalid_invoke,
        )

    with pytest.raises(ValueError, match="M1 is locked"):
        phase2.run_single_expanded(
            trace_path=trace_path,
            output_dir=output_dir,
            resume=True,
            invoke=invalid_invoke,
        )


def test_single_resume_records_unmeasured_legacy_failure(tmp_path, monkeypatch):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})

    output_dir = tmp_path / "m1"

    def invalid_invoke(system_prompt, user_prompt, max_tokens):
        return "", usage()

    with pytest.raises(RuntimeError):
        phase2.run_single_expanded(
            trace_path=trace_path,
            output_dir=output_dir,
            invoke=invalid_invoke,
        )
    for path in output_dir.glob("single_attempt_*.json"):
        path.unlink()

    proposal = {"analysis": "No safe change.", "changes": []}

    def valid_invoke(system_prompt, user_prompt, max_tokens):
        return json.dumps(proposal), usage()

    phase2.run_single_expanded(
        trace_path=trace_path,
        output_dir=output_dir,
        resume=True,
        invoke=valid_invoke,
    )

    manifest = json.loads((output_dir / "treatment_manifest.json").read_text())
    assert manifest["prior_errors"]
    assert manifest["unmeasured_prior_model_calls"] == 1
    assert manifest["usage"]["total"]["status"] == "partial"
    assert manifest["usage"]["total"]["model_calls"] == 2


def test_m1b_uses_one_operational_budget_call(tmp_path, monkeypatch):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    monkeypatch.setattr(phase2, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(phase2, "_validate_phase2_source", lambda *args: {})
    calls = []

    def invoke(system_prompt, user_prompt, max_tokens):
        calls.append(max_tokens)
        return json.dumps({"analysis": "No safe change.", "changes": []}), usage()

    phase2.run_single_expanded(
        trace_path=trace_path,
        output_dir=tmp_path / "m1b",
        treatment_id="m1b-single-expanded-operational",
        method="m1b",
        invoke=invoke,
    )

    assert calls == [16000]
    with pytest.raises(ValueError, match="cannot be resumed"):
        phase2.run_single_expanded(
            trace_path=trace_path,
            output_dir=tmp_path / "m1b",
            treatment_id="m1b-single-expanded-operational",
            method="m1b",
            resume=True,
            invoke=invoke,
        )
