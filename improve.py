"""Reflect on traces and commit immutable, versioned harness snapshots."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import time
from pathlib import Path
from typing import Any

from experiment_protocol import record_reflection_selection, record_reflection_usage
from failure_selection import (
    DEFAULT_SELECTION_POLICY,
    DEFAULT_SELECTION_SEED,
    DEFAULT_SELECTION_SIZE,
    FailureSelection,
    select_failures,
)
from harness import (
    HARNESS_FILES,
    PLUGIN_DIR,
    HarnessVersion,
    latest_harness,
    load_harness_file,
    load_reflection_prompt,
    resolve_harness,
)
from llm import get_model


def _load_traces(trace_path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in trace_path.read_text(encoding="utf-8").splitlines()
        if line
    ]


def trace_harness(trace_path: Path) -> HarnessVersion:
    """Resolve the single harness tag/version recorded in a trace file."""
    traces = _load_traces(trace_path)
    references = {
        (trace.get("harness", {}).get("tag"), trace.get("harness", {}).get("version"))
        for trace in traces
    }
    if len(references) != 1:
        raise ValueError("Trace file must contain exactly one harness tag/version")
    tag, version = references.pop()
    if not isinstance(tag, str) or not isinstance(version, int):
        raise ValueError("Traces do not contain valid harness metadata")
    return resolve_harness(tag, version)


def reflection_cases(traces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build the unchanged Phase 0 reflection view for selected traces."""
    return [
        {
            "question_id": trace["question_id"],
            "question": trace["question"],
            "evidence": trace.get("evidence"),
            "predicted_sql": trace.get("predicted_sql"),
            "reference_sql": trace.get("reference_sql"),
            "evaluation": trace.get("evaluation"),
            "tool_calls": trace.get("tool_calls"),
        }
        for trace in traces
    ]


def _load_failures(trace_path: Path, max_failures: int = 20) -> list[dict[str, Any]]:
    selection = select_failures(
        _load_traces(trace_path), "first", sample_size=max_failures, seed=0
    )
    return reflection_cases(selection.traces)


def _parse_json_response(content: str) -> dict[str, Any]:
    match = re.search(r"```(?:json)?\s*(.*?)```", content, re.DOTALL | re.IGNORECASE)
    return json.loads(match.group(1) if match else content)


def invoke_reflection(
    snapshot: HarnessVersion,
    failures: list[dict[str, Any]],
    *,
    max_tokens: int | None = None,
    max_prompt_chars: int | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Invoke the unchanged single-call reflection prompt and return usage."""
    prompt = build_reflection_prompt(snapshot, failures)
    if max_prompt_chars is not None and len(prompt) > max_prompt_chars:
        raise ValueError(
            f"Reflection prompt has {len(prompt)} characters; limit is "
            f"{max_prompt_chars}"
        )
    started = time.perf_counter()
    response = get_model(max_tokens=max_tokens).invoke(
        [
            {"role": "system", "content": load_reflection_prompt()},
            {"role": "user", "content": prompt},
        ]
    )
    latency = time.perf_counter() - started
    usage = getattr(response, "usage_metadata", None)
    metadata = {
        "status": "measured" if isinstance(usage, dict) else "unmeasured",
        "input_tokens": usage.get("input_tokens") if isinstance(usage, dict) else None,
        "output_tokens": (
            usage.get("output_tokens") if isinstance(usage, dict) else None
        ),
        "total_tokens": usage.get("total_tokens") if isinstance(usage, dict) else None,
        "model_calls": 1,
        "latency_seconds": round(latency, 6),
        "prompt_characters": len(prompt),
        "max_output_tokens": max_tokens,
    }
    return _parse_json_response(str(response.content)), metadata


def build_reflection_prompt(
    snapshot: HarnessVersion, failures: list[dict[str, Any]]
) -> str:
    """Build the fixed single-call user prompt without invoking a model."""
    current = {
        path: load_harness_file(snapshot, path) for path in HARNESS_FILES
    }
    return (
        f"HARNESS TAG: {snapshot.tag}\nHARNESS VERSION: {snapshot.name}\n\n"
        "CURRENT EDITABLE HARNESS:\n"
        + json.dumps(current, indent=2)
        + "\n\nEVALUATED FAILURES:\n"
        + json.dumps(failures, ensure_ascii=False, indent=2)
    )


def propose_changes(
    trace_path: Path,
    snapshot: HarnessVersion | None = None,
    *,
    selection_policy: str = DEFAULT_SELECTION_POLICY,
    seed: int = DEFAULT_SELECTION_SEED,
    sample_size: int = DEFAULT_SELECTION_SIZE,
) -> dict[str, Any]:
    """Select failures and ask the fixed model for one harness proposal."""
    snapshot = snapshot or trace_harness(trace_path)
    selection: FailureSelection = select_failures(
        _load_traces(trace_path), selection_policy, sample_size, seed
    )
    selection_path = trace_path.parent / "selection.json"
    selection_path.write_text(
        json.dumps(selection.record, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    record_reflection_selection(trace_path, selection.record)
    proposal, usage = invoke_reflection(snapshot, reflection_cases(selection.traces))
    record_reflection_usage(trace_path, usage, usage["latency_seconds"])
    return proposal


def commit_proposal(
    proposal: dict[str, Any],
    snapshot: HarnessVersion,
    plugin_root: Path = PLUGIN_DIR,
) -> HarnessVersion | None:
    """Commit a proposal as the next immutable snapshot for the same tag."""
    validate_proposal(proposal)
    latest = latest_harness(snapshot.tag, plugin_root)
    if latest.version != snapshot.version:
        raise ValueError(
            f"Cannot commit from stale {snapshot.name}; latest is {latest.name}"
        )

    replacements: dict[str, str] = {}
    for change in proposal.get("changes", []):
        relative = change.get("path", "")
        content = change.get("content", "").strip()
        if relative not in HARNESS_FILES:
            raise ValueError(
                f"Reflection attempted to edit disallowed path: {relative}"
            )
        if not content:
            raise ValueError(f"Reflection proposed empty content for: {relative}")
        replacements[relative] = content

    replacements = {
        path: content
        for path, content in replacements.items()
        if load_harness_file(snapshot, path) != content
    }
    if not replacements:
        return None

    next_version = snapshot.version + 1
    target = plugin_root / snapshot.tag / f"v{next_version}"
    if target.exists():
        raise ValueError(f"Target harness version already exists: {target}")

    target.mkdir()
    try:
        shutil.copytree(snapshot.path, target, dirs_exist_ok=True)
        for relative, content in replacements.items():
            (target / relative).write_text(content + "\n", encoding="utf-8")
        for relative in HARNESS_FILES:
            load_harness_file(target, relative)
    except Exception:
        shutil.rmtree(target)
        raise
    return HarnessVersion(snapshot.tag, next_version, target)


def validate_proposal(proposal: dict[str, Any]) -> None:
    """Validate the Phase 0 proposal contract before filesystem mutation."""
    if not isinstance(proposal, dict) or not isinstance(proposal.get("changes"), list):
        raise ValueError("Proposal must be an object with a changes list")
    for change in proposal["changes"]:
        if not isinstance(change, dict):
            raise ValueError("Every proposal change must be an object")
        relative = change.get("path")
        if relative not in HARNESS_FILES:
            raise ValueError(
                f"Reflection attempted to edit disallowed path: {relative}"
            )
        if not isinstance(change.get("content"), str) or not change["content"].strip():
            raise ValueError(f"Reflection proposed empty content for: {relative}")
        if not isinstance(change.get("reason"), str) or not change["reason"].strip():
            raise ValueError(f"Reflection omitted a reason for: {relative}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("trace", type=Path)
    parser.add_argument(
        "--selection-policy",
        choices=("first", "random", "stratified", "diverse"),
        default=DEFAULT_SELECTION_POLICY,
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SELECTION_SEED)
    parser.add_argument(
        "--sample-size", type=int, default=DEFAULT_SELECTION_SIZE
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Save the proposal as the tag's next harness version (does not use Git)",
    )
    args = parser.parse_args()
    snapshot = trace_harness(args.trace)
    proposal = propose_changes(
        args.trace,
        snapshot,
        selection_policy=args.selection_policy,
        seed=args.seed,
        sample_size=args.sample_size,
    )
    print(json.dumps(proposal, ensure_ascii=False, indent=2))
    if args.commit:
        committed = commit_proposal(proposal, snapshot)
        if committed:
            print(f"Committed harness {committed.tag}/{committed.name}")
        else:
            print("Proposal contains no effective harness changes")


if __name__ == "__main__":
    main()
