import json

import pytest

import phase1
from experiment_protocol import load_dataset_manifest
from harness import HARNESS_FILES, HarnessVersion


def make_snapshot(tmp_path, tag="source"):
    path = tmp_path / "plugins" / tag / "v0"
    for relative in HARNESS_FILES:
        target = path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"content for {relative}\n", encoding="utf-8")
    return HarnessVersion(tag, 0, path)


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


def test_run_treatment_persists_selection_proposal_and_usage(
    tmp_path, monkeypatch
):
    snapshot = make_snapshot(tmp_path)
    trace_path = tmp_path / "traces.jsonl"
    make_fixed_traces(trace_path, snapshot)
    output_dir = tmp_path / "treatment"
    monkeypatch.setattr(phase1, "trace_harness", lambda path: snapshot)
    monkeypatch.setattr(
        phase1,
        "invoke_reflection",
        lambda incumbent, failures: (
            {"analysis": "test", "changes": []},
            {
                "status": "measured",
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "model_calls": 1,
                "latency_seconds": 0.5,
            },
        ),
    )

    proposal = phase1.run_treatment(
        trace_path=trace_path,
        output_dir=output_dir,
        treatment_id="s1-random-11",
        policy="random",
        seed=11,
        sample_size=20,
    )

    assert proposal["changes"] == []
    selection = json.loads((output_dir / "selection.json").read_text())
    treatment = json.loads((output_dir / "treatment_manifest.json").read_text())
    assert selection["selected_count"] == 20
    assert treatment["status"] == "complete"
    assert treatment["usage"]["total_tokens"] == 120
    assert (output_dir / "proposal.json").is_file()

    with pytest.raises(ValueError, match="not empty"):
        phase1.run_treatment(
            trace_path=trace_path,
            output_dir=output_dir,
            treatment_id="duplicate",
            policy="random",
            seed=11,
            sample_size=20,
        )


def test_materialize_challenger_forks_incumbent_and_records_provenance(
    tmp_path, monkeypatch
):
    incumbent = make_snapshot(tmp_path)
    plugin_root = tmp_path / "plugins"
    proposal_path = tmp_path / "treatment" / "proposal.json"
    proposal_path.parent.mkdir()
    proposal_path.write_text(
        json.dumps(
            {
                "analysis": "test",
                "changes": [
                    {
                        "path": "system_prompt.md",
                        "content": "challenger prompt",
                        "reason": "test",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(phase1, "PLUGIN_DIR", plugin_root)
    monkeypatch.setattr(phase1, "resolve_harness", lambda tag, version: incumbent)

    result = phase1.materialize_challenger(
        proposal_path=proposal_path,
        challenger_tag="phase1-test",
        incumbent_tag="source",
        incumbent_version=0,
    )

    assert result["version"] == 1
    assert result["effective_changes"] is True
    assert (
        plugin_root / "phase1-test" / "v1" / "system_prompt.md"
    ).read_text(encoding="utf-8").strip() == "challenger prompt"
    assert (proposal_path.parent / "challenger.json").is_file()
