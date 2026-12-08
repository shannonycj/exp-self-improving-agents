from pathlib import Path

import pytest

from harness import (
    HARNESS_FILES,
    fork_experiment,
    initialize_experiment,
    resolve_harness,
    validate_tag,
)


def make_plugins(tmp_path: Path) -> Path:
    root = tmp_path / "plugins"
    initial = root / "v0"
    for relative in HARNESS_FILES:
        path = initial / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"initial {relative}\n", encoding="utf-8")
    return root


def test_tag_initialization_copies_canonical_v0(tmp_path):
    plugin_root = make_plugins(tmp_path)
    snapshot = initialize_experiment("prompt-ablation", plugin_root)

    assert snapshot.version == 0
    assert snapshot.path == plugin_root / "prompt-ablation" / "v0"
    for relative in HARNESS_FILES:
        assert (snapshot.path / relative).read_text(encoding="utf-8") == (plugin_root / "v0" / relative).read_text(encoding="utf-8")
    assert resolve_harness("prompt-ablation", 0, plugin_root) == snapshot


def test_fork_experiment_copies_an_exact_incumbent(tmp_path):
    plugin_root = make_plugins(tmp_path)
    incumbent = initialize_experiment("source", plugin_root)
    (incumbent.path / "system_prompt.md").write_text(
        "source incumbent\n", encoding="utf-8"
    )

    forked = fork_experiment("challenger", incumbent, plugin_root)

    assert forked.tag == "challenger"
    assert forked.version == 0
    for relative in HARNESS_FILES:
        assert (forked.path / relative).read_bytes() == (
            incumbent.path / relative
        ).read_bytes()

    with pytest.raises(ValueError, match="already exists"):
        fork_experiment("challenger", incumbent, plugin_root)


@pytest.mark.parametrize("tag", ["../escape", "nested/tag", "v2", "has space", ""])
def test_invalid_tags_are_rejected(tag):
    with pytest.raises(ValueError):
        validate_tag(tag)
