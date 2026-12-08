import json

import pytest

from experiment_protocol import create_dataset_manifest, validate_fixed_dataset


def write_dataset(path, ids):
    path.write_text(
        json.dumps(
            [
                {
                    "question_id": question_id,
                    "db_id": "financial",
                    "question": f"q{question_id}",
                    "SQL": "SELECT 1",
                }
                for question_id in ids
            ]
        ),
        encoding="utf-8",
    )


def freeze(dataset, path):
    path.write_text(json.dumps(create_dataset_manifest(dataset)), encoding="utf-8")


def test_fixed_dataset_accepts_exact_bytes(tmp_path):
    dataset = tmp_path / "dev.json"
    manifest = tmp_path / "manifest.json"
    write_dataset(dataset, [1, 2, 3])
    freeze(dataset, manifest)

    examples, identity = validate_fixed_dataset(dataset, manifest)

    assert [row["question_id"] for row in examples] == [1, 2, 3]
    assert identity["question_count"] == 3


@pytest.mark.parametrize(
    "changed_ids, message",
    [([1, 2], "question_count"), ([2, 1, 3], "ordered_question_ids")],
)
def test_fixed_dataset_rejects_missing_or_reordered_ids(
    tmp_path, changed_ids, message
):
    dataset = tmp_path / "dev.json"
    manifest = tmp_path / "manifest.json"
    write_dataset(dataset, [1, 2, 3])
    freeze(dataset, manifest)
    write_dataset(dataset, changed_ids)

    with pytest.raises(ValueError, match=message):
        validate_fixed_dataset(dataset, manifest)


def test_dataset_manifest_rejects_duplicate_ids(tmp_path):
    dataset = tmp_path / "dev.json"
    write_dataset(dataset, [1, 1, 2])

    with pytest.raises(ValueError, match="duplicate question IDs"):
        create_dataset_manifest(dataset)


def test_fixed_dataset_rejects_content_change_with_same_ids(tmp_path):
    dataset = tmp_path / "dev.json"
    manifest = tmp_path / "manifest.json"
    write_dataset(dataset, [1, 2, 3])
    freeze(dataset, manifest)
    rows = json.loads(dataset.read_text(encoding="utf-8"))
    rows[0]["question"] = "changed"
    dataset.write_text(json.dumps(rows), encoding="utf-8")

    with pytest.raises(ValueError, match="sha256"):
        validate_fixed_dataset(dataset, manifest)


def test_noncanonical_dataset_is_rejected_by_default(tmp_path):
    dataset = tmp_path / "dev.json"
    write_dataset(dataset, [1, 2, 3])

    with pytest.raises(ValueError, match="fixed corpus"):
        validate_fixed_dataset(dataset)
