import json
from pathlib import Path
from types import SimpleNamespace

import experiment
from experiment_protocol import create_dataset_manifest
from harness import HarnessVersion


def test_run_benchmark_resumes_valid_trace_prefix(tmp_path, monkeypatch):
    dataset = tmp_path / "dev.json"
    examples = [
        {
            "question_id": index,
            "db_id": "db",
            "question": f"q{index}",
            "SQL": "SELECT 1",
        }
        for index in range(1, 4)
    ]
    dataset.write_text(json.dumps(examples), encoding="utf-8")
    manifest_path = tmp_path / "dataset_manifest.json"
    manifest_path.write_text(
        json.dumps(create_dataset_manifest(dataset)), encoding="utf-8"
    )
    snapshot = HarnessVersion("trial", 1, tmp_path / "plugins" / "trial" / "v1")
    trace_path = tmp_path / "traces.jsonl"
    existing = {
        "question_id": 1,
        "evaluation": {"correct": True},
        "harness": snapshot.metadata(),
    }
    trace_path.write_text(json.dumps(existing) + "\n", encoding="utf-8")

    calls = []
    monkeypatch.setattr(
        experiment,
        "default_harness",
        lambda db_id, harness_snapshot: SimpleNamespace(
            db_path=tmp_path / "db.sqlite", calls=[]
        ),
    )

    def fake_run_example(example, harness):
        calls.append(example["question_id"])
        return {
            "question_id": example["question_id"],
            "evaluation": {"correct": example["question_id"] == 2},
        }

    monkeypatch.setattr(experiment, "run_example", fake_run_example)
    monkeypatch.setattr(experiment, "append_evaluation", lambda trace, db_path: trace)
    monkeypatch.setattr(experiment, "write_run_manifests", lambda **kwargs: None)

    metrics = experiment.run_benchmark(
        dataset,
        trace_path,
        snapshot,
        resume=True,
        dataset_manifest_path=manifest_path,
    )

    assert calls == [2, 3]
    assert metrics == {
        "tag": "trial",
        "version": 1,
        "correct": 2,
        "total": 3,
        "accuracy": 2 / 3,
    }
    assert len(trace_path.read_text(encoding="utf-8").splitlines()) == 3


def test_run_benchmark_rejects_a_different_resume_dataset(tmp_path):
    dataset = tmp_path / "dev.json"
    dataset.write_text(
        json.dumps(
            [
                {
                    "question_id": 2,
                    "db_id": "db",
                    "question": "q",
                    "SQL": "SELECT 1",
                }
            ]
        ),
        encoding="utf-8",
    )
    manifest_path = tmp_path / "dataset_manifest.json"
    manifest_path.write_text(
        json.dumps(create_dataset_manifest(dataset)), encoding="utf-8"
    )
    snapshot = HarnessVersion("trial", 0, tmp_path / "v0")
    trace_path = tmp_path / "traces.jsonl"
    trace_path.write_text(
        json.dumps(
            {
                "question_id": 1,
                "evaluation": {"correct": False},
                "harness": snapshot.metadata(),
            }
        )
        + "\n",
        encoding="utf-8",
    )

    try:
        experiment.run_benchmark(
            dataset,
            trace_path,
            snapshot,
            resume=True,
            dataset_manifest_path=manifest_path,
        )
    except ValueError as exc:
        assert "does not match the dataset" in str(exc)
    else:
        raise AssertionError("Expected mismatched resume data to be rejected")
