from pathlib import Path

import pytest

from harness import HARNESS_FILES, initialize_experiment
from improve import commit_proposal


def make_plugins(tmp_path: Path) -> Path:
    root = tmp_path / "plugins"
    initial = root / "v0"
    for relative in HARNESS_FILES:
        path = initial / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"initial {relative}\n", encoding="utf-8")
    return root


def test_commit_creates_next_immutable_version(tmp_path):
    plugin_root = make_plugins(tmp_path)
    v0 = initialize_experiment("trial", plugin_root)
    proposal = {
        "changes": [
            {
                "path": "system_prompt.md",
                "content": "improved prompt",
                "reason": "test",
            }
        ]
    }
    v1 = commit_proposal(proposal, v0, plugin_root)

    assert v1 is not None
    assert v1.version == 1
    assert (v0.path / "system_prompt.md").read_text(encoding="utf-8").strip() == "initial system_prompt.md"
    assert (v1.path / "system_prompt.md").read_text(encoding="utf-8").strip() == "improved prompt"
    assert (v1.path / "tools/list_tables.md").read_text(encoding="utf-8") == (v0.path / "tools/list_tables.md").read_text(encoding="utf-8")


def test_reflection_cannot_edit_outside_harness(tmp_path):
    plugin_root = make_plugins(tmp_path)
    v0 = initialize_experiment("trial", plugin_root)
    proposal = {
        "changes": [{"path": "llm.py", "content": "malicious", "reason": "test"}]
    }
    with pytest.raises(ValueError, match="disallowed path"):
        commit_proposal(proposal, v0, plugin_root)


def test_cannot_commit_from_stale_version(tmp_path):
    plugin_root = make_plugins(tmp_path)
    v0 = initialize_experiment("trial", plugin_root)
    proposal = {
        "changes": [{"path": "system_prompt.md", "content": "v1", "reason": "test"}]
    }
    assert commit_proposal(proposal, v0, plugin_root) is not None
    with pytest.raises(ValueError, match="stale v0"):
        commit_proposal(proposal, v0, plugin_root)
