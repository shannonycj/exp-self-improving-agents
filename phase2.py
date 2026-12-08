"""Run Phase 2 single-call and MapReduce reflection treatments."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from experiment_protocol import (
    FIXED_DATASET_MANIFEST,
    MODEL_ID,
    MODEL_TEMPERATURE,
    REFLECTION_PROMPT,
    harness_hash,
    load_dataset_manifest,
    sha256_file,
)
from failure_selection import select_failures
from harness import PLUGIN_DIR, ROOT
from improve import (
    _load_traces,
    _parse_json_response,
    build_reflection_prompt,
    reflection_cases,
    trace_harness,
    validate_proposal,
)
from map_reduce_reflection import (
    ModelInvoker,
    _parse_json,
    aggregate_usage,
    build_batches,
    current_harness,
    invoke_model,
    run_map_attempts,
    run_reducer_attempts,
    validate_proposed_harness_size,
)
from phase1 import (
    _validate_source_traces,
    finalize_treatment,
    materialize_challenger,
)
from refined_map_reduce import (
    normalize_refined_map_payload,
    run_refined_map_attempts,
    run_refined_reducer_attempt,
    validate_refined_map_response,
)


MAP_PROMPT_PATH = PLUGIN_DIR / "map_reflection_prompt.md"
REDUCER_PROMPT_PATH = PLUGIN_DIR / "reducer_reflection_prompt.md"
REFINED_MAP_PROMPT_PATH = PLUGIN_DIR / "map_reflection_prompt_v2.md"
REFINED_REDUCER_PROMPT_PATH = PLUGIN_DIR / "reducer_reflection_prompt_v2.md"
M0_INPUT_TOKENS = 52346
M0_OUTPUT_TOKENS = 5995
M0_TOTAL_TOKENS = 58341
PHASE2_PLAN_PATH = ROOT / "experiment_protocol" / "phase2_treatments.json"

PHASE2_CONFIGS: dict[str, dict[str, Any]] = {
    "m1": {
        "kind": "single",
        "sample_size": "all_failures",
        "max_output_tokens": 7000,
        "max_prompt_characters": 350000,
        "retries": 1,
        "resource_regime": "expanded_evidence",
    },
    "m1b": {
        "kind": "single",
        "sample_size": "all_failures",
        "max_output_tokens": 16000,
        "max_prompt_characters": 350000,
        "retries": 0,
        "resource_regime": "post_failure_operational_diagnostic",
    },
    "m2": {
        "kind": "mapreduce",
        "sample_size": 20,
        "batch_size": 10,
        "max_concurrency": 2,
        "max_findings_per_batch": 6,
        "map_max_output_tokens": 1500,
        "reducer_max_output_tokens": 4000,
        "map_max_prompt_characters": 140000,
        "reducer_max_prompt_characters": 120000,
        "retries": 1,
        "resource_regime": "approximately_equal_to_m0",
    },
    "m3": {
        "kind": "mapreduce",
        "sample_size": "all_failures",
        "batch_size": 8,
        "max_concurrency": 4,
        "max_findings_per_batch": 8,
        "map_max_output_tokens": 32000,
        "reducer_max_output_tokens": 32000,
        "map_max_prompt_characters": 140000,
        "reducer_max_prompt_characters": 180000,
        "retries": 0,
        "thinking": True,
        "json_mode": True,
        "resource_regime": "all_failures_operational",
    },
    "m3r": {
        "kind": "mapreduce_refined",
        "sample_size": "all_failures",
        "batch_size": 8,
        "max_concurrency": 4,
        "max_findings_per_batch": 8,
        "map_max_output_tokens": 32000,
        "reducer_max_output_tokens": 32000,
        "map_max_prompt_characters": 140000,
        "reducer_max_prompt_characters": 220000,
        "retries": 0,
        "thinking": True,
        "json_mode": True,
        "max_enacted_decisions": 6,
        "max_proposal_characters": 3000,
        "resource_regime": "bounded_phase2_refinement",
    },
}


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _validate_phase2_source(
    trace_path: Path,
    incumbent: Any,
    failure_count: int,
) -> dict[str, Any]:
    """Require the predeclared Phase 2 trace and incumbent identity."""
    plan = json.loads(PHASE2_PLAN_PATH.read_text(encoding="utf-8"))
    expected = plan["incumbent"]
    if sha256_file(trace_path) != expected["trace_sha256"]:
        raise ValueError("Source trace does not match the frozen Phase 2 trace")
    if (
        incumbent.tag != expected["tag"]
        or incumbent.version != expected["version"]
        or harness_hash(incumbent) != expected["harness_sha256"]
    ):
        raise ValueError("Incumbent harness does not match the Phase 2 plan")
    if failure_count != expected["failure_count"]:
        raise ValueError("Failure count does not match the Phase 2 plan")
    return plan


def _validate_m2_selection(selection: Any, plan: dict[str, Any]) -> None:
    """Require M2 to reuse the exact selected evidence used by M0."""
    frozen_selection = ROOT / "runs" / "phase1" / "s1-random-29" / "selection.json"
    if sha256_file(frozen_selection) != plan["selection"]["selection_sha256"]:
        raise ValueError("Frozen Phase 1 selection artifact has changed")
    expected_selection = json.loads(frozen_selection.read_text(encoding="utf-8"))
    if selection.record != expected_selection:
        raise ValueError("M2 selection does not match the frozen M0 selection")


def _prepare_treatment(
    trace_path: Path,
    output_dir: Path,
    treatment_id: str,
    config: dict[str, Any],
    resume: bool = False,
) -> tuple[
    list[dict[str, Any]],
    Any,
    Any,
    dict[str, Any],
    dict[str, Any],
]:
    traces = _load_traces(trace_path)
    dataset_manifest = load_dataset_manifest(FIXED_DATASET_MANIFEST)
    _validate_source_traces(traces, dataset_manifest)
    incumbent = trace_harness(trace_path)
    failure_count = sum(
        not bool(trace.get("evaluation", {}).get("correct")) for trace in traces
    )
    plan = _validate_phase2_source(trace_path, incumbent, failure_count)
    requested = config["sample_size"]
    sample_size = failure_count if requested == "all_failures" else requested
    selection = select_failures(
        traces,
        policy="random",
        sample_size=sample_size,
        seed=29,
    )
    if requested != "all_failures":
        _validate_m2_selection(selection, plan)
    if output_dir.exists() and any(output_dir.iterdir()):
        if not resume:
            raise ValueError(f"Treatment output directory is not empty: {output_dir}")
        manifest_path = output_dir / "treatment_manifest.json"
        selection_path = output_dir / "selection.json"
        if not manifest_path.is_file() or not selection_path.is_file():
            raise ValueError("Cannot resume without manifest and selection artifacts")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        saved_selection = json.loads(selection_path.read_text(encoding="utf-8"))
        if manifest.get("status") != "reflection_failed":
            raise ValueError("Only a failed single-call reflection can be resumed")
        if saved_selection != selection.record:
            raise ValueError("Saved selection does not match the frozen treatment")
        saved_method = manifest.get("method")
        legacy_method = {key: value for key, value in config.items() if key != "retries"}
        if (
            (saved_method != config and saved_method != legacy_method)
            or manifest.get("source_trace", {}).get("sha256") != sha256_file(trace_path)
            or manifest.get("incumbent", {}).get("sha256") != harness_hash(incumbent)
        ):
            raise ValueError("Saved treatment identity does not match the resume request")
        manifest["method"] = config
        return traces, incumbent, selection, dataset_manifest, manifest
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "selection.json", selection.record)
    manifest = {
        "schema_version": "phase2-treatment-v1",
        "protocol_version": "phase2-v1",
        "treatment_id": treatment_id,
        "method": config,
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
            "failure_count": failure_count,
        },
        "selection": selection.record,
        "budget_reference": {
            "m0_input_tokens": M0_INPUT_TOKENS,
            "m0_output_tokens": M0_OUTPUT_TOKENS,
            "m0_total_tokens": M0_TOTAL_TOKENS,
        },
        "usage": {"status": "not_yet_measured"},
        "status": "selection_complete",
    }
    _write_json(output_dir / "treatment_manifest.json", manifest)
    return traces, incumbent, selection, dataset_manifest, manifest


def run_single_expanded(
    *,
    trace_path: Path,
    output_dir: Path,
    treatment_id: str = "m1-single-expanded",
    method: str = "m1",
    resume: bool = False,
    invoke: ModelInvoker = invoke_model,
) -> dict[str, Any]:
    """Run an unchanged single reflection call over all current failures."""
    if method not in {"m1", "m1b"}:
        raise ValueError("Single-call method must be m1 or m1b")
    if method == "m1b" and resume:
        raise ValueError("M1b is a one-call diagnostic and cannot be resumed")
    config = PHASE2_CONFIGS[method]
    _, incumbent, selection, _, manifest = _prepare_treatment(
        trace_path, output_dir, treatment_id, config, resume=resume
    )
    prior_attempt_files = sorted(output_dir.glob("single_attempt_*.json"))
    if method == "m1" and resume and len(prior_attempt_files) >= 2:
        raise ValueError(
            "M1 is locked after its recorded retry sequence; run M1b instead"
        )
    if resume and manifest.get("error"):
        prior_error = manifest.pop("error")
        if prior_error not in manifest.setdefault("prior_errors", []):
            manifest["prior_errors"].append(prior_error)
        if not prior_attempt_files:
            manifest["unmeasured_prior_model_calls"] = 1
    batches, batch_record = build_batches(selection.traces, len(selection.traces))
    _write_json(output_dir / "batches.json", batch_record)
    manifest["batches"] = batch_record
    manifest["prompt_hashes"] = {"single_reflection": sha256_file(REFLECTION_PROMPT)}
    _write_json(output_dir / "treatment_manifest.json", manifest)
    prompt = build_reflection_prompt(incumbent, reflection_cases(batches[0]))
    if len(prompt) > config["max_prompt_characters"]:
        raise ValueError(
            f"Reflection prompt has {len(prompt)} characters; limit is "
            f"{config['max_prompt_characters']}"
        )
    system_prompt = REFLECTION_PROMPT.read_text(encoding="utf-8").strip()
    existing_attempts = prior_attempt_files
    attempts = [
        json.loads(path.read_text(encoding="utf-8")) for path in existing_attempts
    ]
    proposal = None
    last_error: Exception | None = None
    for offset in range(1, config["retries"] + 2):
        attempt_number = len(existing_attempts) + offset
        artifact: dict[str, Any] = {
            "attempt": attempt_number,
            "status": "started",
        }
        try:
            content, usage = invoke(system_prompt, prompt, config["max_output_tokens"])
            artifact["raw_content"] = content
            artifact["usage"] = usage
            candidate = _parse_json_response(content)
            validate_proposal(candidate)
            validate_proposed_harness_size(candidate)
            artifact["status"] = "valid"
            proposal = candidate
        except Exception as exc:
            artifact["status"] = "failed"
            artifact["error"] = f"{type(exc).__name__}: {exc}"
            last_error = exc
        attempts.append(artifact)
        _write_json(
            output_dir / f"single_attempt_{attempt_number}.json",
            artifact,
        )
        if proposal is not None:
            break
    usage = aggregate_usage([attempts])
    unmeasured_prior_calls = manifest.get("unmeasured_prior_model_calls", 0)
    if unmeasured_prior_calls:
        usage["model_calls"] += unmeasured_prior_calls
        usage["calls_with_missing_usage"] += unmeasured_prior_calls
        usage["status"] = "partial"
    if proposal is None:
        prior_error = manifest.pop("error", None)
        if prior_error:
            manifest.setdefault("prior_errors", []).append(prior_error)
        manifest["status"] = "reflection_failed"
        manifest["error"] = (
            f"{type(last_error).__name__}: {last_error}"
            if last_error is not None
            else "Reflection failed without a captured exception"
        )
        manifest["usage"] = {"single": usage, "total": usage}
        _write_json(output_dir / "treatment_manifest.json", manifest)
        raise RuntimeError(manifest["error"])
    _write_json(output_dir / "proposal.json", proposal)
    manifest["usage"] = {"single": usage, "total": usage}
    manifest["proposal_sha256"] = sha256_file(output_dir / "proposal.json")
    manifest["status"] = "complete"
    _write_json(output_dir / "treatment_manifest.json", manifest)
    return proposal


def _combine_usage(map_usage: dict[str, Any], reducer_usage: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {
        "status": (
            "measured"
            if map_usage["status"] == reducer_usage["status"] == "measured"
            else "partial"
        )
    }
    for field in ("input_tokens", "output_tokens", "total_tokens", "model_calls"):
        result[field] = map_usage[field] + reducer_usage[field]
    result["latency_seconds"] = round(
        map_usage["latency_seconds"] + reducer_usage["latency_seconds"], 6
    )
    result["calls_with_missing_usage"] = (
        map_usage["calls_with_missing_usage"]
        + reducer_usage["calls_with_missing_usage"]
    )
    return result


def run_mapreduce_treatment(
    *,
    trace_path: Path,
    output_dir: Path,
    method: str,
    treatment_id: str | None = None,
    invoke: ModelInvoker = invoke_model,
) -> dict[str, Any]:
    """Run M2 or M3 with bounded parallel maps and a sequential reducer."""
    if method not in {"m2", "m3", "m3r"}:
        raise ValueError("MapReduce method must be m2, m3, or m3r")
    config = PHASE2_CONFIGS[method]
    refined = method == "m3r"
    _, incumbent, selection, _, manifest = _prepare_treatment(
        trace_path,
        output_dir,
        treatment_id or f"{method}-mapreduce",
        config,
    )
    batches, batch_record = build_batches(selection.traces, config["batch_size"])
    _write_json(output_dir / "batches.json", batch_record)
    manifest["batches"] = batch_record
    map_prompt_path = REFINED_MAP_PROMPT_PATH if refined else MAP_PROMPT_PATH
    reducer_prompt_path = (
        REFINED_REDUCER_PROMPT_PATH if refined else REDUCER_PROMPT_PATH
    )
    manifest["prompt_hashes"] = {
        "map": sha256_file(map_prompt_path),
        "reducer": sha256_file(reducer_prompt_path),
    }
    _write_json(output_dir / "treatment_manifest.json", manifest)
    harness = current_harness(incumbent)
    map_system_prompt = map_prompt_path.read_text(encoding="utf-8").strip()
    reducer_system_prompt = reducer_prompt_path.read_text(encoding="utf-8").strip()
    configured_invoke = invoke
    if invoke is invoke_model:
        def configured_invoke(
            system_prompt: str,
            user_prompt: str,
            max_tokens: int,
        ) -> tuple[str, dict[str, Any]]:
            return invoke_model(
                system_prompt,
                user_prompt,
                max_tokens,
                thinking=config.get("thinking"),
                json_mode=bool(config.get("json_mode")),
            )
    maps_dir = output_dir / "maps"
    maps_dir.mkdir()
    map_results: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=config["max_concurrency"]) as executor:
        futures = {}
        for index, batch in enumerate(batches, start=1):
            batch_id = f"batch_{index:03d}"
            map_arguments = {
                "batch_id": batch_id,
                "cases": reflection_cases(batch),
                "harness": harness,
                "system_prompt": map_system_prompt,
                "output_dir": maps_dir,
                "max_findings": config["max_findings_per_batch"],
                "max_tokens": config["map_max_output_tokens"],
                "max_prompt_chars": config["map_max_prompt_characters"],
                "invoke": configured_invoke,
            }
            if refined:
                future = executor.submit(
                    run_refined_map_attempts,
                    **map_arguments,
                )
            else:
                future = executor.submit(
                    run_map_attempts,
                    retries=config["retries"],
                    **map_arguments,
                )
            futures[future] = batch_id
        for future in as_completed(futures):
            batch_id = futures[future]
            try:
                map_results[batch_id] = future.result()
            except Exception as exc:
                result = {
                    "batch_id": batch_id,
                    "findings": None,
                    "attempts": [
                        {
                            "attempt": 0,
                            "status": "orchestration_failed",
                            "error": f"{type(exc).__name__}: {exc}",
                        }
                    ],
                }
                map_results[batch_id] = result
                _write_json(maps_dir / f"{batch_id}_orchestration_error.json", result)
    ordered_results = [map_results[key] for key in sorted(map_results)]
    map_usage = aggregate_usage([result["attempts"] for result in ordered_results])
    failed_batches = [
        result["batch_id"] for result in ordered_results if result["findings"] is None
    ]
    manifest["usage"] = {"map": map_usage}
    if failed_batches:
        manifest["status"] = "map_failed"
        manifest["failed_batches"] = failed_batches
        _write_json(output_dir / "treatment_manifest.json", manifest)
        raise RuntimeError(f"Map stage failed for batches: {failed_batches}")
    findings = [
        finding
        for result in ordered_results
        for finding in result["findings"]
    ]
    _write_json(output_dir / "map_findings.json", {"findings": findings})
    dispositions = (
        [
            disposition
            for result in ordered_results
            for disposition in result["case_dispositions"]
        ]
        if refined
        else []
    )
    if refined:
        _write_json(
            output_dir / "case_dispositions.json",
            {"case_dispositions": dispositions},
        )
    manifest["status"] = "map_complete"
    manifest["finding_count"] = len(findings)
    _write_json(output_dir / "treatment_manifest.json", manifest)
    try:
        reducer_arguments = {
            "findings": findings,
            "harness": harness,
            "system_prompt": reducer_system_prompt,
            "output_dir": output_dir,
            "max_tokens": config["reducer_max_output_tokens"],
            "max_prompt_chars": config["reducer_max_prompt_characters"],
            "invoke": configured_invoke,
        }
        if refined:
            reducer = run_refined_reducer_attempt(
                dispositions=dispositions,
                max_enacted_decisions=config["max_enacted_decisions"],
                max_proposal_characters=config["max_proposal_characters"],
                **reducer_arguments,
            )
        else:
            reducer = run_reducer_attempts(
                retries=config["retries"],
                **reducer_arguments,
            )
    except Exception as exc:
        manifest["status"] = "reducer_failed"
        manifest["error"] = f"{type(exc).__name__}: {exc}"
        _write_json(output_dir / "treatment_manifest.json", manifest)
        raise
    reducer_usage = aggregate_usage([reducer["attempts"]])
    manifest["usage"] = {
        "map": map_usage,
        "reducer": reducer_usage,
        "total": _combine_usage(map_usage, reducer_usage),
    }
    if reducer["proposal"] is None:
        manifest["status"] = "reducer_failed"
        _write_json(output_dir / "treatment_manifest.json", manifest)
        raise RuntimeError("Reducer failed after all attempts")
    proposal = reducer["proposal"]
    _write_json(output_dir / "proposal.json", proposal)
    manifest["proposal_sha256"] = sha256_file(output_dir / "proposal.json")
    manifest["reducer_decision_sha256"] = sha256_file(
        output_dir / "reducer_decision.json"
    )
    if refined:
        manifest["proposal_critic_sha256"] = sha256_file(
            output_dir / "proposal_critic.json"
        )
        manifest["critic"] = reducer["critic"]
    manifest["status"] = "complete"
    _write_json(output_dir / "treatment_manifest.json", manifest)
    return proposal


def resume_refined_mapreduce_treatment(
    *,
    trace_path: Path,
    output_dir: Path,
    invoke: ModelInvoker = invoke_model,
) -> dict[str, Any]:
    """Revalidate persisted M3r maps without another map-model call."""
    config = PHASE2_CONFIGS["m3r"]
    manifest_path = output_dir / "treatment_manifest.json"
    selection_path = output_dir / "selection.json"
    if not manifest_path.is_file() or not selection_path.is_file():
        raise ValueError("M3r resume requires existing manifest and selection files")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (
        manifest.get("treatment_id") != "m3r-mapreduce-refined"
        or manifest.get("method") != config
        or manifest.get("status") != "map_failed"
    ):
        raise ValueError("Only the recorded failed M3r map stage can be resumed")
    traces = _load_traces(trace_path)
    dataset_manifest = load_dataset_manifest(FIXED_DATASET_MANIFEST)
    _validate_source_traces(traces, dataset_manifest)
    incumbent = trace_harness(trace_path)
    failure_count = sum(
        not bool(trace.get("evaluation", {}).get("correct")) for trace in traces
    )
    _validate_phase2_source(trace_path, incumbent, failure_count)
    selection = select_failures(
        traces,
        policy="random",
        sample_size=failure_count,
        seed=29,
    )
    saved_selection = json.loads(selection_path.read_text(encoding="utf-8"))
    if selection.record != saved_selection:
        raise ValueError("Saved M3r selection does not match the frozen source")
    batches, batch_record = build_batches(selection.traces, config["batch_size"])
    if manifest.get("batches") != batch_record:
        raise ValueError("Saved M3r batches do not match the frozen selection")
    maps_dir = output_dir / "maps"
    ordered_results = []
    repair_records = []
    for index, batch in enumerate(batches, start=1):
        batch_id = f"batch_{index:03d}"
        attempt_path = maps_dir / f"{batch_id}_attempt_1.json"
        artifact = json.loads(attempt_path.read_text(encoding="utf-8"))
        payload, normalizations = normalize_refined_map_payload(
            _parse_json(artifact["raw_content"])
        )
        validated = validate_refined_map_response(
            payload,
            batch_id=batch_id,
            allowed_case_ids={
                case["question_id"] for case in reflection_cases(batch)
            },
            max_findings=config["max_findings_per_batch"],
        )
        result = {**validated, "attempts": [artifact]}
        _write_json(maps_dir / f"{batch_id}.json", result)
        ordered_results.append(result)
        repair = {
            "batch_id": batch_id,
            "source_attempt_sha256": sha256_file(attempt_path),
            "normalizations": normalizations,
            "contract_interpretations": [
                "A non-regression disposition may retain a positive best-query index."
            ],
            "status": "valid",
        }
        _write_json(maps_dir / f"{batch_id}_revalidation.json", repair)
        repair_records.append(repair)
    findings = [
        finding
        for result in ordered_results
        for finding in result["findings"]
    ]
    dispositions = [
        disposition
        for result in ordered_results
        for disposition in result["case_dispositions"]
    ]
    _write_json(output_dir / "map_findings.json", {"findings": findings})
    _write_json(
        output_dir / "case_dispositions.json",
        {"case_dispositions": dispositions},
    )
    map_usage = aggregate_usage([result["attempts"] for result in ordered_results])
    manifest.pop("failed_batches", None)
    manifest["status"] = "map_complete_after_deterministic_revalidation"
    manifest["finding_count"] = len(findings)
    manifest["map_revalidation"] = {
        "new_model_calls": 0,
        "reason": (
            "The original prompt omitted two validator constraints; all raw map "
            "responses were complete and were deterministically revalidated."
        ),
        "repairs": repair_records,
    }
    manifest["usage"] = {"map": map_usage}
    _write_json(manifest_path, manifest)
    harness = current_harness(incumbent)
    reducer_system_prompt = REFINED_REDUCER_PROMPT_PATH.read_text(
        encoding="utf-8"
    ).strip()
    configured_invoke = invoke
    if invoke is invoke_model:
        def configured_invoke(
            system_prompt: str,
            user_prompt: str,
            max_tokens: int,
        ) -> tuple[str, dict[str, Any]]:
            return invoke_model(
                system_prompt,
                user_prompt,
                max_tokens,
                thinking=True,
                json_mode=True,
            )
    reducer = run_refined_reducer_attempt(
        findings=findings,
        dispositions=dispositions,
        harness=harness,
        system_prompt=reducer_system_prompt,
        output_dir=output_dir,
        max_tokens=config["reducer_max_output_tokens"],
        max_prompt_chars=config["reducer_max_prompt_characters"],
        max_enacted_decisions=config["max_enacted_decisions"],
        max_proposal_characters=config["max_proposal_characters"],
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
        raise RuntimeError("Reducer failed after deterministic map revalidation")
    proposal = reducer["proposal"]
    _write_json(output_dir / "proposal.json", proposal)
    manifest["proposal_sha256"] = sha256_file(output_dir / "proposal.json")
    manifest["reducer_decision_sha256"] = sha256_file(
        output_dir / "reducer_decision.json"
    )
    manifest["proposal_critic_sha256"] = sha256_file(
        output_dir / "proposal_critic.json"
    )
    manifest["critic"] = reducer["critic"]
    manifest["status"] = "complete"
    _write_json(manifest_path, manifest)
    return proposal


def register_m0(output_dir: Path) -> dict[str, Any]:
    """Register the frozen Phase 1 random-29 result as Phase 2 M0."""
    source_dir = ROOT / "runs" / "phase1" / "s1-random-29"
    source_manifest = source_dir / "treatment_manifest.json"
    source_report = source_dir / "paired_report.json"
    if not source_manifest.is_file() or not source_report.is_file():
        raise ValueError("Frozen Phase 1 M0 artifacts are missing")
    manifest = json.loads(source_manifest.read_text(encoding="utf-8"))
    report = json.loads(source_report.read_text(encoding="utf-8"))
    value = {
        "schema_version": "phase2-m0-reference-v1",
        "protocol_version": "phase2-v1",
        "treatment_id": "m0-single-selected-subset",
        "source_treatment": "phase1/s1-random-29",
        "source_manifest_sha256": sha256_file(source_manifest),
        "source_paired_report_sha256": sha256_file(source_report),
        "selection_sha256": sha256_file(source_dir / "selection.json"),
        "proposal_sha256": manifest["proposal_sha256"],
        "reflection_usage": manifest["usage"],
        "challenger_evaluation": manifest["challenger_evaluation"],
        "paired_accuracy": report["accuracy"],
        "paired_counts": report["paired_counts"],
        "status": "reused_evaluated",
    }
    _write_json(output_dir / "treatment_manifest.json", value)
    return value


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    propose = commands.add_parser("propose")
    propose.add_argument("trace", type=Path)
    propose.add_argument(
        "--method", choices=("m1", "m1b", "m2", "m3", "m3r"), required=True
    )
    propose.add_argument("--output-dir", type=Path, required=True)
    propose.add_argument("--resume", action="store_true")
    reuse = commands.add_parser("reuse-m0")
    reuse.add_argument("--output-dir", type=Path, default=ROOT / "runs" / "phase2" / "m0")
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
        if args.method in {"m1", "m1b"}:
            if args.method == "m1b" and args.resume:
                parser.error("M1b is a one-call diagnostic and cannot be resumed")
            result = run_single_expanded(
                trace_path=args.trace,
                output_dir=args.output_dir,
                treatment_id=(
                    "m1-single-expanded"
                    if args.method == "m1"
                    else "m1b-single-expanded-operational"
                ),
                method=args.method,
                resume=args.resume,
            )
        else:
            if args.resume and args.method != "m3r":
                parser.error("MapReduce resume is supported only for M3r")
            if args.resume:
                result = resume_refined_mapreduce_treatment(
                    trace_path=args.trace,
                    output_dir=args.output_dir,
                )
            else:
                result = run_mapreduce_treatment(
                    trace_path=args.trace,
                    output_dir=args.output_dir,
                    method=args.method,
                    treatment_id=(
                        "m3-mapreduce-all-failures"
                        if args.method == "m3"
                        else (
                            "m3r-mapreduce-refined"
                            if args.method == "m3r"
                            else "m2-mapreduce-equal-budget"
                        )
                    ),
                )
    elif args.command == "reuse-m0":
        result = register_m0(args.output_dir)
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
