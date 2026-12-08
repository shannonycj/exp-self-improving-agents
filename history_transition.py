"""Deterministic historical transition packages for Phase 3."""

from __future__ import annotations

import difflib
import json
from pathlib import Path
from typing import Any

from experiment_protocol import load_dataset_manifest, sha256_file
from harness import HARNESS_FILES, PLUGIN_DIR, ROOT


TRANSITION_CLASSES = {
    "regression",
    "recovery",
    "persistent_failure",
    "stable_correct",
}


def load_fixed_trace(path: Path) -> list[dict[str, Any]]:
    """Load an old or current trace after validating fixed corpus identity."""
    traces = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    manifest = load_dataset_manifest()
    if [row.get("question_id") for row in traces] != manifest["ordered_question_ids"]:
        raise ValueError(f"Historical trace does not match fixed corpus: {path}")
    if {row.get("db_id") for row in traces} != set(manifest["database_ids"]):
        raise ValueError(f"Historical trace has unexpected database IDs: {path}")
    hashes = {row.get("dataset_hash") for row in traces if row.get("dataset_hash")}
    if hashes and hashes != {manifest["sha256"]}:
        raise ValueError(f"Historical trace has unexpected dataset hash: {path}")
    return traces


def reconstruct_harness(version: int) -> dict[str, str]:
    """Reconstruct a bsl77 snapshot from canonical v0 and saved proposals."""
    if version < 0:
        raise ValueError("Harness version must be non-negative")
    files = {
        relative: (PLUGIN_DIR / "v0" / relative).read_text(encoding="utf-8").strip()
        for relative in HARNESS_FILES
    }
    for proposal_version in range(version):
        path = ROOT / "runs" / "bsl77" / f"v{proposal_version}" / "proposal.json"
        proposal = json.loads(path.read_text(encoding="utf-8"))
        for change in proposal["changes"]:
            if change["path"] not in files:
                raise ValueError(f"Historical proposal changes invalid path: {path}")
            files[change["path"]] = change["content"].strip()
    return files


def harness_diff(previous_version: int, current_version: int) -> dict[str, Any]:
    """Return exact editable-file diffs between reconstructed snapshots."""
    previous = reconstruct_harness(previous_version)
    current = reconstruct_harness(current_version)
    changes = []
    for relative in HARNESS_FILES:
        if previous[relative] == current[relative]:
            continue
        diff = "\n".join(
            difflib.unified_diff(
                previous[relative].splitlines(),
                current[relative].splitlines(),
                fromfile=f"v{previous_version}/{relative}",
                tofile=f"v{current_version}/{relative}",
                lineterm="",
            )
        )
        changes.append({"path": relative, "unified_diff": diff})
    return {
        "previous_version": previous_version,
        "current_version": current_version,
        "changes": changes,
    }


def diff_harness_contents(
    previous: dict[str, str],
    current: dict[str, str],
    *,
    previous_label: str,
    current_label: str,
) -> dict[str, Any]:
    """Return exact diffs for two explicitly supplied harness snapshots."""
    if set(previous) != set(HARNESS_FILES) or set(current) != set(HARNESS_FILES):
        raise ValueError("Harness content maps must contain every editable file")
    changes = []
    for relative in HARNESS_FILES:
        if previous[relative] == current[relative]:
            continue
        diff = "\n".join(
            difflib.unified_diff(
                previous[relative].splitlines(),
                current[relative].splitlines(),
                fromfile=f"{previous_label}/{relative}",
                tofile=f"{current_label}/{relative}",
                lineterm="",
            )
        )
        changes.append({"path": relative, "unified_diff": diff})
    return {
        "previous_label": previous_label,
        "current_label": current_label,
        "changes": changes,
    }


def compact_actions(trace: dict[str, Any]) -> list[dict[str, Any]]:
    """Derive a bounded ordered action summary without replacing raw traces."""
    actions = []
    for index, call in enumerate(trace.get("tool_calls", []), start=1):
        result = call.get("result", "")
        actions.append(
            {
                "index": index,
                "tool": call.get("tool"),
                "args": call.get("args", {}),
                "success": not (isinstance(result, str) and '"error"' in result),
            }
        )
    return actions


def build_transition_matrix(
    previous_trace: Path,
    current_trace: Path,
    *,
    previous_version: int,
    current_version: int,
    harness_diff_value: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Join adjacent fixed traces and build all Phase 3 evidence populations."""
    previous_rows = load_fixed_trace(previous_trace)
    current_rows = load_fixed_trace(current_trace)
    diff = harness_diff_value or harness_diff(previous_version, current_version)
    records = []
    populations = {name: [] for name in sorted(TRANSITION_CLASSES)}
    for previous, current in zip(previous_rows, current_rows, strict=True):
        old_correct = bool(previous.get("evaluation", {}).get("correct"))
        new_correct = bool(current.get("evaluation", {}).get("correct"))
        if old_correct and new_correct:
            transition_class = "stable_correct"
        elif old_correct:
            transition_class = "regression"
        elif new_correct:
            transition_class = "recovery"
        else:
            transition_class = "persistent_failure"
        record = {
            "question_id": current["question_id"],
            "transition_class": transition_class,
            "question": current["question"],
            "evidence": current.get("evidence"),
            "reference_sql": current.get("reference_sql"),
            "previous": {
                "predicted_sql": previous.get("predicted_sql"),
                "evaluation": previous.get("evaluation"),
                "actions": compact_actions(previous),
            },
            "current": {
                "predicted_sql": current.get("predicted_sql"),
                "evaluation": current.get("evaluation"),
                "actions": compact_actions(current),
            },
            "harness_diff": diff,
            "causality_label": "observed_association_not_proven_cause",
        }
        records.append(record)
        populations[transition_class].append(record)
    return {
        "schema_version": "phase3-transition-matrix-v1",
        "previous_trace_sha256": sha256_file(previous_trace),
        "current_trace_sha256": sha256_file(current_trace),
        "previous_version": previous_version,
        "current_version": current_version,
        "counts": {key: len(value) for key, value in populations.items()},
        "populations": populations,
        "records": records,
    }
