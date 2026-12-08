import json

import pytest

from compare_traces import compare_traces
from experiment_protocol import create_dataset_manifest


def prepare_dataset(tmp_path):
    dataset = tmp_path / "dev.json"
    dataset.write_text(
        json.dumps(
            [
                {
                    "question_id": index,
                    "db_id": "financial",
                    "question": f"q{index}",
                    "SQL": "SELECT 1",
                }
                for index in range(1, 5)
            ]
        ),
        encoding="utf-8",
    )
    manifest = create_dataset_manifest(dataset)
    manifest_path = tmp_path / "dataset_manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    return manifest, manifest_path


def write_traces(path, manifest, outcomes, ids=(1, 2, 3, 4), dataset_hash=None):
    rows = []
    for question_id, correct in zip(ids, outcomes):
        row = {
            "question_id": question_id,
            "db_id": "financial",
            "evaluation": {
                "correct": correct,
                "reason": "result_match" if correct else "result_mismatch",
            },
        }
        if dataset_hash is not None:
            row["dataset_hash"] = dataset_hash
        rows.append(row)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_paired_report_is_deterministic_and_counts_all_outcomes(tmp_path):
    manifest, manifest_path = prepare_dataset(tmp_path)
    incumbent = tmp_path / "incumbent.jsonl"
    challenger = tmp_path / "challenger.jsonl"
    write_traces(incumbent, manifest, [True, True, False, False])
    write_traces(challenger, manifest, [True, False, True, False])

    first = compare_traces(incumbent, challenger, manifest_path)
    second = compare_traces(incumbent, challenger, manifest_path)

    assert first == second
    assert first["paired_counts"] == {
        "stable_correct": 1,
        "regression": 1,
        "recovery": 1,
        "stable_wrong": 1,
    }
    assert first["exact_mcnemar_p_value"] == 1.0


@pytest.mark.parametrize("ids", [(1, 2, 3), (2, 1, 3, 4), (1, 1, 3, 4)])
def test_comparison_rejects_missing_reordered_or_duplicate_ids(tmp_path, ids):
    manifest, manifest_path = prepare_dataset(tmp_path)
    incumbent = tmp_path / "incumbent.jsonl"
    challenger = tmp_path / "challenger.jsonl"
    write_traces(incumbent, manifest, [True] * len(ids), ids=ids)
    write_traces(challenger, manifest, [True] * 4)

    with pytest.raises(ValueError):
        compare_traces(incumbent, challenger, manifest_path)


def test_comparison_rejects_a_different_corpus_hash(tmp_path):
    manifest, manifest_path = prepare_dataset(tmp_path)
    incumbent = tmp_path / "incumbent.jsonl"
    challenger = tmp_path / "challenger.jsonl"
    write_traces(incumbent, manifest, [True] * 4, dataset_hash=manifest["sha256"])
    write_traces(challenger, manifest, [True] * 4, dataset_hash="0" * 64)

    with pytest.raises(ValueError, match="different dataset corpus"):
        compare_traces(incumbent, challenger, manifest_path)
