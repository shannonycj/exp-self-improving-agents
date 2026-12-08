"""Run isolated Phase 1 selection treatments and materialize challengers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from compare_traces import compare_traces
from experiment_protocol import (
    FIXED_DATASET_MANIFEST,
    MODEL_ID,
    MODEL_TEMPERATURE,
    REFLECTION_PROMPT,
    harness_hash,
    load_dataset_manifest,
    sha256_file,
)
from failure_selection import SELECTION_POLICIES, select_failures
from harness import PLUGIN_DIR, fork_experiment, resolve_harness
from improve import (
    _load_traces,
    commit_proposal,
    invoke_reflection,
    reflection_cases,
    trace_harness,
    validate_proposal,
)


def _validate_source_traces(
    traces: list[dict[str, Any]], dataset_manifest: dict[str, Any]
) -> None:
    ids = [trace.get("question_id") for trace in traces]
    if ids != dataset_manifest["ordered_question_ids"]:
        raise ValueError("Source traces do not match the fixed ordered corpus")
    hashes = {trace.get("dataset_hash") for trace in traces}
    if hashes != {dataset_manifest["sha256"]}:
        raise ValueError("Source traces do not identify the fixed dataset hash")


def run_treatment(
    *,
    trace_path: Path,
    output_dir: Path,
    treatment_id: str,
    policy: str,
    seed: int,
    sample_size: int,
) -> dict[str, Any]:
    """Select evidence, make one reflection call, and persist all artifacts."""
    traces = _load_traces(trace_path)
    dataset_manifest = load_dataset_manifest(FIXED_DATASET_MANIFEST)
    _validate_source_traces(traces, dataset_manifest)
    incumbent = trace_harness(trace_path)
    selection = select_failures(traces, policy, sample_size, seed)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Treatment output directory is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    selection_path = output_dir / "selection.json"
    selection_path.write_text(
        json.dumps(selection.record, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest: dict[str, Any] = {
        "schema_version": "phase1-treatment-v1",
        "protocol_version": "phase1-v1",
        "treatment_id": treatment_id,
        "method": {
            "reflection_calls": 1,
            "failure_case_budget": sample_size,
            "representation": "phase0_reflection_view",
            "resource_regime": "equal_case_and_call_budget",
        },
        "model": {"identity": MODEL_ID, "temperature": MODEL_TEMPERATURE},
        "incumbent": {
            "tag": incumbent.tag,
            "version": incumbent.version,
            "sha256": harness_hash(incumbent),
        },
        "source_trace": {
            "sha256": sha256_file(trace_path),
            "dataset_hash": dataset_manifest["sha256"],
            "question_count": dataset_manifest["question_count"],
        },
        "reflection_prompt_hash": sha256_file(REFLECTION_PROMPT),
        "selection": selection.record,
        "usage": {"status": "not_yet_measured"},
        "status": "selection_complete",
    }
    manifest_path = output_dir / "treatment_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        proposal, usage = invoke_reflection(
            incumbent, reflection_cases(selection.traces)
        )
        validate_proposal(proposal)
    except Exception as exc:
        manifest["status"] = "reflection_failed"
        manifest["error"] = f"{type(exc).__name__}: {exc}"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        raise
    proposal_path = output_dir / "proposal.json"
    proposal_path.write_text(
        json.dumps(proposal, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    manifest["usage"] = usage
    manifest["proposal_sha256"] = sha256_file(proposal_path)
    manifest["status"] = "complete"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return proposal


def materialize_challenger(
    *,
    proposal_path: Path,
    challenger_tag: str,
    incumbent_tag: str,
    incumbent_version: int,
) -> dict[str, Any]:
    """Fork an incumbent into an isolated tag and apply one saved proposal."""
    proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
    validate_proposal(proposal)
    incumbent = resolve_harness(incumbent_tag, incumbent_version)
    forked = fork_experiment(challenger_tag, incumbent, PLUGIN_DIR)
    challenger = commit_proposal(proposal, forked, PLUGIN_DIR)
    result = {
        "tag": challenger_tag,
        "incumbent": f"{incumbent_tag}/v{incumbent_version}",
        "incumbent_harness_sha256": harness_hash(incumbent),
        "proposal_sha256": sha256_file(proposal_path),
        "version": challenger.version if challenger else 0,
        "effective_changes": challenger is not None,
    }
    artifact_path = proposal_path.parent / "challenger.json"
    artifact_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return result


def finalize_treatment(
    *,
    output_dir: Path,
    incumbent_trace: Path,
    challenger_trace: Path,
) -> dict[str, Any]:
    """Attach full-corpus paired results and usage to a Phase 1 treatment."""
    manifest_path = output_dir / "treatment_manifest.json"
    if not manifest_path.is_file():
        raise ValueError(f"Treatment manifest is missing: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("status") not in {"complete", "evaluated"}:
        raise ValueError("Treatment must have a complete reflection before evaluation")
    report = compare_traces(incumbent_trace, challenger_trace)
    report_path = output_dir / "paired_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    evaluation_manifest_path = challenger_trace.parent / "treatment_manifest.json"
    if not evaluation_manifest_path.is_file():
        raise ValueError(
            f"Challenger evaluation manifest is missing: {evaluation_manifest_path}"
        )
    evaluation_manifest = json.loads(
        evaluation_manifest_path.read_text(encoding="utf-8")
    )
    manifest["challenger_evaluation"] = {
        "trace_sha256": sha256_file(challenger_trace),
        "harness": evaluation_manifest["harness"],
        "usage": evaluation_manifest["token_usage"]["evaluation"],
        "paired_report_sha256": sha256_file(report_path),
        "accuracy": report["accuracy"],
        "paired_counts": report["paired_counts"],
        "rates": report["rates"],
        "exact_mcnemar_p_value": report["exact_mcnemar_p_value"],
    }
    manifest["status"] = "evaluated"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    propose = commands.add_parser("propose")
    propose.add_argument("trace", type=Path)
    propose.add_argument("--output-dir", type=Path, required=True)
    propose.add_argument("--treatment-id", required=True)
    propose.add_argument("--policy", choices=SELECTION_POLICIES, required=True)
    propose.add_argument("--seed", type=int, default=0)
    propose.add_argument("--sample-size", type=int, default=20)

    materialize = commands.add_parser("materialize")
    materialize.add_argument("proposal", type=Path)
    materialize.add_argument("--tag", required=True)
    materialize.add_argument("--incumbent-tag", required=True)
    materialize.add_argument("--incumbent-version", type=int, required=True)
    finalize = commands.add_parser("finalize")
    finalize.add_argument("--output-dir", type=Path, required=True)
    finalize.add_argument("--incumbent-trace", type=Path, required=True)
    finalize.add_argument("--challenger-trace", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "propose":
        result = run_treatment(
            trace_path=args.trace,
            output_dir=args.output_dir,
            treatment_id=args.treatment_id,
            policy=args.policy,
            seed=args.seed,
            sample_size=args.sample_size,
        )
    elif args.command == "materialize":
        result = materialize_challenger(
            proposal_path=args.proposal,
            challenger_tag=args.tag,
            incumbent_tag=args.incumbent_tag,
            incumbent_version=args.incumbent_version,
        )
    else:
        result = finalize_treatment(
            output_dir=args.output_dir,
            incumbent_trace=args.incumbent_trace,
            challenger_trace=args.challenger_trace,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
