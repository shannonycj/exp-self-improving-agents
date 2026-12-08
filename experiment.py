"""Run and evaluate Text-to-SQL benchmark examples."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

from evaluation import append_evaluation
from experiment_protocol import (
    FIXED_DATASET_MANIFEST,
    trace_token_usage,
    validate_fixed_dataset,
    write_run_manifests,
)
from harness import ROOT, HarnessVersion, default_harness, resolve_harness
from text_to_sql import run_example


def load_examples(
    path: Path,
    limit: int | None = None,
    dataset_manifest_path: Path = FIXED_DATASET_MANIFEST,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    examples, manifest = validate_fixed_dataset(path, dataset_manifest_path)
    return examples[:limit], manifest


def run_benchmark(
    dataset: Path,
    trace_path: Path,
    snapshot: HarnessVersion,
    limit: int | None = None,
    resume: bool = False,
    dataset_manifest_path: Path = FIXED_DATASET_MANIFEST,
) -> dict[str, Any]:
    """Run examples with one snapshot, writing evaluated JSONL traces."""
    examples, dataset_manifest = load_examples(dataset, limit, dataset_manifest_path)
    started = time.perf_counter()
    trace_path.parent.mkdir(parents=True, exist_ok=True)
    metadata = snapshot.metadata()
    completed: list[dict[str, Any]] = []
    if resume and trace_path.exists():
        for line_number, line in enumerate(
            trace_path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if not line.strip():
                continue
            try:
                completed.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Cannot resume malformed trace line {line_number}: {trace_path}"
                ) from exc

        if len(completed) > len(examples):
            raise ValueError(
                f"Trace has {len(completed)} rows but the selected dataset has "
                f"only {len(examples)} examples"
            )
        for index, (trace, example) in enumerate(zip(completed, examples), start=1):
            if trace.get("question_id") != example.get("question_id"):
                raise ValueError(
                    f"Cannot resume: trace question {index} does not match the dataset"
                )
            harness = trace.get("harness", {})
            if (
                harness.get("tag") != snapshot.tag
                or harness.get("version") != snapshot.version
            ):
                raise ValueError(
                    f"Cannot resume: trace question {index} belongs to a different "
                    "harness version"
                )

    write_run_manifests(
        trace_path=trace_path,
        snapshot=snapshot,
        dataset_manifest=dataset_manifest,
        selected_question_ids=[example["question_id"] for example in examples],
        selection_policy=(
            "fixed_order_full_corpus"
            if limit is None
            else "fixed_order_development_prefix"
        ),
    )

    correct = sum(
        int(trace.get("evaluation", {}).get("correct", False)) for trace in completed
    )
    mode = "a" if resume and trace_path.exists() else "w"
    with trace_path.open(mode, encoding="utf-8") as output:
        for index, example in enumerate(
            examples[len(completed) :], start=len(completed) + 1
        ):
            harness = default_harness(example["db_id"], snapshot)
            try:
                trace = run_example(example, harness)
                append_evaluation(trace, harness.db_path)
            except Exception as exc:  # Preserve failed runs for reflection.
                trace = {
                    "question_id": example["question_id"],
                    "db_id": example["db_id"],
                    "question": example["question"],
                    "evidence": example.get("evidence", ""),
                    "reference_sql": example["SQL"],
                    "predicted_sql": None,
                    "messages": [],
                    "tool_calls": harness.calls,
                    "evaluation": {
                        "correct": False,
                        "reason": "agent_error",
                        "error": str(exc),
                    },
                }
            trace["harness"] = metadata
            trace["dataset_hash"] = dataset_manifest["sha256"]
            correct += int(trace["evaluation"]["correct"])
            output.write(json.dumps(trace, ensure_ascii=False) + "\n")
            output.flush()
            print(
                f"[{index}/{len(examples)}] question={example['question_id']} "
                f"correct={trace['evaluation']['correct']}"
            )
    final_traces = [
        json.loads(line)
        for line in trace_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    usage = trace_token_usage(final_traces)
    usage["latency_seconds"] = round(time.perf_counter() - started, 6)
    usage["examples_evaluated_this_invocation"] = len(examples) - len(completed)
    write_run_manifests(
        trace_path=trace_path,
        snapshot=snapshot,
        dataset_manifest=dataset_manifest,
        selected_question_ids=[example["question_id"] for example in examples],
        selection_policy=(
            "fixed_order_full_corpus"
            if limit is None
            else "fixed_order_development_prefix"
        ),
        token_usage=usage,
    )
    return {
        "tag": snapshot.tag,
        "version": snapshot.version,
        "correct": correct,
        "total": len(examples),
        "accuracy": correct / len(examples) if examples else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True, help="Experiment name")
    parser.add_argument(
        "--version", type=int, help="Run an older version; default is latest"
    )
    parser.add_argument("--dataset", type=Path, default=ROOT / "data" / "dev.json")
    parser.add_argument("--trace", type=Path)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    snapshot = resolve_harness(args.tag, args.version)
    trace_path = args.trace or (
        ROOT / "runs" / snapshot.tag / snapshot.name / "traces.jsonl"
    )
    print(
        json.dumps(
            run_benchmark(
                args.dataset,
                trace_path,
                snapshot,
                args.limit,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
