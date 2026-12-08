"""Run Phase 3 historical transition-aware reflection treatments."""

from __future__ import annotations

import argparse
import json
import random
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from experiment_protocol import MODEL_ID, MODEL_TEMPERATURE, harness_hash, sha256_file
from harness import HARNESS_FILES, PLUGIN_DIR, ROOT, HarnessVersion, resolve_harness
from historical_reflection import enrich_reducer_ledger, run_historical_map
from history_transition import (
    build_transition_matrix,
    diff_harness_contents,
    load_fixed_trace,
    reconstruct_harness,
)
from improve import reflection_cases
from map_reduce_reflection import (
    aggregate_usage,
    current_harness,
    invoke_model,
    run_reducer_attempts,
)


SOURCE_TAG = "phase3-bsl77-v2-source"
MAP_PROMPT_PATH = PLUGIN_DIR / "historical_map_prompt.md"
REDUCER_PROMPT_PATH = PLUGIN_DIR / "historical_reducer_prompt.md"
TREATMENTS = {
    "h0": ["current_failure"],
    "h1": ["current_failure", "regression"],
    "h2": ["current_failure", "regression", "recovery"],
    "h3": [
        "current_failure",
        "regression",
        "recovery",
        "persistent_failure",
        "stable_correct",
    ],
}
CONFIG = {
    "batch_size": 8,
    "stable_correct_sample_size": 8,
    "stable_correct_seed": 29,
    "max_concurrency": 4,
    "max_findings_per_batch": 8,
    "map_max_output_tokens": 32000,
    "reducer_max_output_tokens": 32000,
    "map_max_prompt_characters": 140000,
    "reducer_max_prompt_characters": 220000,
    "thinking": True,
    "json_mode": True,
    "retries": 0,
}


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def prepare_retrospective_source(
    tag: str = SOURCE_TAG,
    plugin_root: Path = PLUGIN_DIR,
) -> HarnessVersion:
    """Create a content-checked v2 reconstruction as an isolated v0 source."""
    expected = reconstruct_harness(2)
    target = plugin_root / tag
    snapshot_path = target / "v0"
    if target.exists():
        snapshot = resolve_harness(tag, 0, plugin_root)
        actual = current_harness(snapshot)
        if actual != expected:
            raise ValueError("Existing Phase 3 source does not match reconstructed v2")
        return snapshot
    target.mkdir(parents=True)
    shutil.copytree(plugin_root / "v0", snapshot_path)
    for relative, content in expected.items():
        path = snapshot_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
    return resolve_harness(tag, 0, plugin_root)


def _current_failure_cases(current_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    failures = [
        row for row in current_rows if not bool(row.get("evaluation", {}).get("correct"))
    ]
    return [
        {
            **case,
            "transition_class": "current_failure",
            "causality_label": "current_failure_no_historical_causal_claim",
        }
        for case in reflection_cases(failures)
    ]


def build_treatment_populations(
    previous_trace: Path,
    current_trace: Path,
    *,
    harness_diff_value: dict[str, Any] | None = None,
    previous_version: int = 1,
    current_version: int = 2,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """Build fixed H0-H3 populations using history only through current v2."""
    current_rows = load_fixed_trace(current_trace)
    matrix = build_transition_matrix(
        previous_trace,
        current_trace,
        previous_version=previous_version,
        current_version=current_version,
        harness_diff_value=harness_diff_value,
    )
    populations = {
        "current_failure": _current_failure_cases(current_rows),
        "regression": matrix["populations"]["regression"],
        "recovery": matrix["populations"]["recovery"],
        "persistent_failure": matrix["populations"]["persistent_failure"],
    }
    stable = list(matrix["populations"]["stable_correct"])
    random.Random(CONFIG["stable_correct_seed"]).shuffle(stable)
    populations["stable_correct"] = sorted(
        stable[: CONFIG["stable_correct_sample_size"]],
        key=lambda item: item["question_id"],
    )
    return populations, matrix


def build_evidence_batches(
    method: str,
    populations: dict[str, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Keep each historical class in dedicated deterministic batches."""
    if method not in TREATMENTS:
        raise ValueError(f"Unknown Phase 3 method: {method}")
    batches = []
    records = []
    batch_number = 0
    for evidence_class in TREATMENTS[method]:
        cases = populations[evidence_class]
        for offset in range(0, len(cases), CONFIG["batch_size"]):
            batch_number += 1
            batch_id = f"batch_{batch_number:03d}"
            batch_cases = cases[offset : offset + CONFIG["batch_size"]]
            batches.append(
                {
                    "batch_id": batch_id,
                    "evidence_class": evidence_class,
                    "cases": batch_cases,
                }
            )
            records.append(
                {
                    "batch_id": batch_id,
                    "evidence_class": evidence_class,
                    "question_ids": [case["question_id"] for case in batch_cases],
                }
            )
    return batches, records


def _combine_usage(map_usage: dict[str, Any], reducer_usage: dict[str, Any]) -> dict[str, Any]:
    value = {
        "status": (
            "measured"
            if map_usage["status"] == reducer_usage["status"] == "measured"
            else "partial"
        )
    }
    for field in ("input_tokens", "output_tokens", "total_tokens", "model_calls"):
        value[field] = map_usage[field] + reducer_usage[field]
    value["latency_seconds"] = round(
        map_usage["latency_seconds"] + reducer_usage["latency_seconds"], 6
    )
    value["calls_with_missing_usage"] = (
        map_usage["calls_with_missing_usage"]
        + reducer_usage["calls_with_missing_usage"]
    )
    return value


def run_treatment(
    *,
    method: str,
    previous_trace: Path,
    current_trace: Path,
    output_dir: Path,
    incumbent_tag: str = SOURCE_TAG,
    incumbent_version: int = 0,
    previous_harness_tag: str | None = None,
    previous_harness_version: int | None = None,
    invoke=invoke_model,
) -> dict[str, Any]:
    """Run one fixed-architecture H0-H3 proposal treatment."""
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Treatment output directory is not empty: {output_dir}")
    if incumbent_tag == SOURCE_TAG and incumbent_version == 0:
        snapshot = prepare_retrospective_source()
    else:
        snapshot = resolve_harness(incumbent_tag, incumbent_version)
    explicit_diff = None
    matrix_previous_version = 1
    matrix_current_version = 2
    if previous_harness_tag is not None:
        if previous_harness_version is None:
            raise ValueError("Previous harness version is required with its tag")
        previous_snapshot = resolve_harness(
            previous_harness_tag, previous_harness_version
        )
        explicit_diff = diff_harness_contents(
            current_harness(previous_snapshot),
            current_harness(snapshot),
            previous_label=f"{previous_snapshot.tag}/v{previous_snapshot.version}",
            current_label=f"{snapshot.tag}/v{snapshot.version}",
        )
        matrix_previous_version = previous_snapshot.version
        matrix_current_version = snapshot.version
    populations, matrix = build_treatment_populations(
        previous_trace,
        current_trace,
        harness_diff_value=explicit_diff,
        previous_version=matrix_previous_version,
        current_version=matrix_current_version,
    )
    batches, batch_records = build_evidence_batches(method, populations)
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "transition_matrix.json", matrix)
    _write_json(output_dir / "batches.json", {"batches": batch_records})
    manifest = {
        "schema_version": "phase3-treatment-v1",
        "protocol_version": "phase3-retrospective-v1",
        "treatment_id": method,
        "evidence_classes": TREATMENTS[method],
        "config": CONFIG,
        "model": {"identity": MODEL_ID, "temperature": MODEL_TEMPERATURE},
        "incumbent": {
            "tag": snapshot.tag,
            "version": snapshot.version,
            "sha256": harness_hash(snapshot),
            "historical_identity": (
                "reconstructed_bsl77_v2"
                if snapshot.tag == SOURCE_TAG
                else "explicit_prospective_incumbent"
            ),
        },
        "source_traces": {
            "previous_sha256": sha256_file(previous_trace),
            "current_sha256": sha256_file(current_trace),
        },
        "population_counts": {key: len(value) for key, value in populations.items()},
        "batches": batch_records,
        "prompt_hashes": {
            "map": sha256_file(MAP_PROMPT_PATH),
            "reducer": sha256_file(REDUCER_PROMPT_PATH),
        },
        "usage": {"status": "not_yet_measured"},
        "status": "prepared",
    }
    manifest_path = output_dir / "treatment_manifest.json"
    _write_json(manifest_path, manifest)
    harness = current_harness(snapshot)
    map_system = MAP_PROMPT_PATH.read_text(encoding="utf-8").strip()
    reducer_system = REDUCER_PROMPT_PATH.read_text(encoding="utf-8").strip()
    configured_invoke = invoke
    if invoke is invoke_model:
        def configured_invoke(system_prompt, user_prompt, max_tokens):
            return invoke_model(
                system_prompt,
                user_prompt,
                max_tokens,
                thinking=True,
                json_mode=True,
            )
    maps_dir = output_dir / "maps"
    maps_dir.mkdir()
    results = {}
    with ThreadPoolExecutor(max_workers=CONFIG["max_concurrency"]) as executor:
        futures = {
            executor.submit(
                run_historical_map,
                batch_id=batch["batch_id"],
                evidence_class=batch["evidence_class"],
                cases=batch["cases"],
                harness=harness,
                system_prompt=map_system,
                output_dir=maps_dir,
                max_findings=CONFIG["max_findings_per_batch"],
                max_tokens=CONFIG["map_max_output_tokens"],
                max_prompt_chars=CONFIG["map_max_prompt_characters"],
                invoke=configured_invoke,
            ): batch["batch_id"]
            for batch in batches
        }
        for future in as_completed(futures):
            results[futures[future]] = future.result()
    ordered = [results[key] for key in sorted(results)]
    map_usage = aggregate_usage([result["attempts"] for result in ordered])
    failed = [result["batch_id"] for result in ordered if result["findings"] is None]
    manifest["usage"] = {"map": map_usage}
    if failed:
        manifest.update({"status": "map_failed", "failed_batches": failed})
        _write_json(manifest_path, manifest)
        raise RuntimeError(f"Historical map stage failed for batches: {failed}")
    findings = [finding for result in ordered for finding in result["findings"]]
    _write_json(output_dir / "map_findings.json", {"findings": findings})
    manifest.update({"status": "map_complete", "finding_count": len(findings)})
    _write_json(manifest_path, manifest)
    reducer = run_reducer_attempts(
        findings=findings,
        harness=harness,
        system_prompt=reducer_system,
        output_dir=output_dir,
        max_tokens=CONFIG["reducer_max_output_tokens"],
        max_prompt_chars=CONFIG["reducer_max_prompt_characters"],
        retries=0,
        invoke=configured_invoke,
    )
    reducer_usage = aggregate_usage([reducer["attempts"]])
    manifest["usage"] = {
        "map": map_usage,
        "reducer": reducer_usage,
        "total": _combine_usage(map_usage, reducer_usage),
    }
    if reducer["proposal"] is None:
        manifest["status"] = "reducer_failed"
        _write_json(manifest_path, manifest)
        raise RuntimeError("Historical reducer failed")
    decision_path = output_dir / "reducer_decision.json"
    decision_artifact = json.loads(decision_path.read_text(encoding="utf-8"))
    decision_artifact["historical_ledger"] = enrich_reducer_ledger(
        reducer["ledger"], findings
    )
    _write_json(decision_path, decision_artifact)
    _write_json(output_dir / "proposal.json", reducer["proposal"])
    manifest.update(
        {
            "status": "complete",
            "proposal_sha256": sha256_file(output_dir / "proposal.json"),
            "reducer_decision_sha256": sha256_file(decision_path),
        }
    )
    _write_json(manifest_path, manifest)
    return reducer["proposal"]


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare-source")
    propose = commands.add_parser("propose")
    propose.add_argument("--method", choices=tuple(TREATMENTS), required=True)
    propose.add_argument("--previous-trace", type=Path, required=True)
    propose.add_argument("--current-trace", type=Path, required=True)
    propose.add_argument("--output-dir", type=Path, required=True)
    propose.add_argument("--incumbent-tag", default=SOURCE_TAG)
    propose.add_argument("--incumbent-version", type=int, default=0)
    propose.add_argument("--previous-harness-tag")
    propose.add_argument("--previous-harness-version", type=int)
    args = parser.parse_args()
    if args.command == "prepare-source":
        snapshot = prepare_retrospective_source()
        result = {
            "tag": snapshot.tag,
            "version": snapshot.version,
            "sha256": harness_hash(snapshot),
        }
    else:
        result = run_treatment(
            method=args.method,
            previous_trace=args.previous_trace,
            current_trace=args.current_trace,
            output_dir=args.output_dir,
            incumbent_tag=args.incumbent_tag,
            incumbent_version=args.incumbent_version,
            previous_harness_tag=args.previous_harness_tag,
            previous_harness_version=args.previous_harness_version,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
