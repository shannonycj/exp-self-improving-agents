import json

import pytest

import history_transition
from harness import HARNESS_FILES


def test_load_fixed_trace_rejects_changed_order(tmp_path, monkeypatch):
    manifest = {
        "ordered_question_ids": [1, 2],
        "database_ids": ["db"],
        "sha256": "fixed",
    }
    monkeypatch.setattr(history_transition, "load_dataset_manifest", lambda: manifest)
    path = tmp_path / "trace.jsonl"
    rows = [
        {"question_id": 2, "db_id": "db"},
        {"question_id": 1, "db_id": "db"},
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))

    with pytest.raises(ValueError, match="fixed corpus"):
        history_transition.load_fixed_trace(path)


def test_compact_actions_preserves_order_and_error_status():
    trace = {
        "tool_calls": [
            {"tool": "list_tables", "args": {}, "result": "[]"},
            {
                "tool": "execute_sql",
                "args": {"sql": "SELECT bad"},
                "result": '{"error": "bad column"}',
            },
        ]
    }

    actions = history_transition.compact_actions(trace)

    assert [item["tool"] for item in actions] == ["list_tables", "execute_sql"]
    assert [item["success"] for item in actions] == [True, False]


def test_explicit_harness_diff_records_only_changed_files():
    previous = {relative: f"old {relative}" for relative in HARNESS_FILES}
    current = dict(previous)
    current["system_prompt.md"] = "new prompt"

    result = history_transition.diff_harness_contents(
        previous,
        current,
        previous_label="old/v0",
        current_label="new/v1",
    )

    assert [change["path"] for change in result["changes"]] == [
        "system_prompt.md"
    ]
    assert "-old system_prompt.md" in result["changes"][0]["unified_diff"]
    assert "+new prompt" in result["changes"][0]["unified_diff"]
