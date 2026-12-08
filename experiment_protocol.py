"""Reproducibility primitives for the fixed Text-to-SQL experiment."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from harness import HARNESS_FILES, ROOT, HarnessVersion
from llm import MODEL_ID, MODEL_TEMPERATURE


PROTOCOL_VERSION = "phase0-v1"
FIXED_DATASET_MANIFEST = ROOT / "experiment_protocol" / "dataset_manifest.json"
REFLECTION_PROMPT = ROOT / "plugins" / "reflection_prompt.md"


def sha256_file(path: Path) -> str:
    """Return the lowercase SHA-256 digest of a file's exact bytes."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_hash(value: Any) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def create_dataset_manifest(dataset: Path) -> dict[str, Any]:
    """Describe a dataset without copying questions or reference answers."""
    examples = json.loads(dataset.read_text(encoding="utf-8"))
    if not isinstance(examples, list):
        raise ValueError("Dataset must be a JSON array")
    question_ids = [example.get("question_id") for example in examples]
    if any(question_id is None for question_id in question_ids):
        raise ValueError("Every dataset row must have a question_id")
    duplicates = sorted(
        question_id
        for question_id in set(question_ids)
        if question_ids.count(question_id) > 1
    )
    if duplicates:
        raise ValueError(f"Dataset has duplicate question IDs: {duplicates}")
    raw_database_ids = {example.get("db_id") for example in examples}
    if None in raw_database_ids:
        raise ValueError("Every dataset row must have a db_id")
    database_ids = sorted(raw_database_ids)
    return {
        "schema_version": "dataset-manifest-v1",
        "dataset_path": "data/dev.json",
        "sha256": sha256_file(dataset),
        "question_count": len(examples),
        "ordered_question_ids": question_ids,
        "database_ids": database_ids,
    }


def load_dataset_manifest(path: Path = FIXED_DATASET_MANIFEST) -> dict[str, Any]:
    """Load the checked-in identity of the only allowed experiment corpus."""
    manifest = json.loads(path.read_text(encoding="utf-8"))
    required = {
        "schema_version",
        "dataset_path",
        "sha256",
        "question_count",
        "ordered_question_ids",
        "database_ids",
    }
    missing = required - manifest.keys()
    if missing:
        raise ValueError(f"Dataset manifest is missing fields: {sorted(missing)}")
    return manifest


def validate_fixed_dataset(
    dataset: Path, manifest_path: Path = FIXED_DATASET_MANIFEST
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load the dataset and fail before model use if its identity has changed."""
    expected = load_dataset_manifest(manifest_path)
    actual = create_dataset_manifest(dataset)
    for field in ("question_count", "ordered_question_ids", "database_ids", "sha256"):
        if actual[field] != expected[field]:
            raise ValueError(
                f"Dataset does not match the fixed corpus: {field} differs "
                f"(expected {expected[field]!r}, got {actual[field]!r})"
            )
    examples = json.loads(dataset.read_text(encoding="utf-8"))
    return examples, expected


def harness_hash(snapshot: HarnessVersion) -> str:
    """Hash editable harness contents independently of their filesystem path."""
    contents = {
        relative: (snapshot.path / relative).read_text(encoding="utf-8")
        for relative in HARNESS_FILES
    }
    return _canonical_hash(contents)


def trace_token_usage(traces: list[dict[str, Any]]) -> dict[str, Any]:
    """Sum model-reported usage from serialized AI messages."""
    totals = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
    calls = 0
    missing_calls = 0
    for trace in traces:
        for message in trace.get("messages", []):
            if message.get("type") != "ai":
                continue
            calls += 1
            usage = message.get("usage_metadata")
            if not isinstance(usage, dict):
                missing_calls += 1
                continue
            for key in totals:
                value = usage.get(key)
                if isinstance(value, int):
                    totals[key] += value
    return {
        **totals,
        "model_calls": calls,
        "calls_missing_usage": missing_calls,
        "status": (
            "measured" if calls and not missing_calls else "partial_or_unmeasured"
        ),
    }


def write_run_manifests(
    *,
    trace_path: Path,
    snapshot: HarnessVersion,
    dataset_manifest: dict[str, Any],
    selected_question_ids: list[Any],
    selection_policy: str = "fixed_order_full_corpus",
    seed: int | None = None,
    batch_membership: list[dict[str, Any]] | None = None,
    resource_regime: str = "operational",
    token_budget: dict[str, int | None] | None = None,
    token_usage: dict[str, Any] | None = None,
) -> Path:
    """Write reconstructable experiment and per-treatment manifests."""
    tag_dir = trace_path.parent.parent
    version_dir = trace_path.parent
    tag_dir.mkdir(parents=True, exist_ok=True)
    version_dir.mkdir(parents=True, exist_ok=True)

    dataset_copy = tag_dir / "dataset_manifest.json"
    if dataset_copy.exists():
        existing_dataset = json.loads(dataset_copy.read_text(encoding="utf-8"))
        if existing_dataset != dataset_manifest:
            raise ValueError(f"Run directory has a different dataset: {tag_dir}")
    else:
        dataset_copy.write_text(
            json.dumps(dataset_manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    experiment = {
        "schema_version": "experiment-manifest-v1",
        "protocol_version": PROTOCOL_VERSION,
        "tag": snapshot.tag,
        "dataset_hash": dataset_manifest["sha256"],
        "evaluation_population": "all_77_fixed_questions",
        "baseline_repeatability": {"status": "unmeasured"},
        "resource_regimes": {
            "equal_budget": "matched call and approximate input/output token budgets",
            "operational": "intended real method budget",
        },
        "artifact_naming": "runs/<tag>/v<N>/<artifact>; treatment_id=<tag>/v<N>",
    }
    experiment_path = tag_dir / "experiment_manifest.json"
    if experiment_path.exists():
        existing_experiment = json.loads(
            experiment_path.read_text(encoding="utf-8")
        )
        for field in ("schema_version", "protocol_version", "tag", "dataset_hash"):
            if existing_experiment.get(field) != experiment[field]:
                raise ValueError(
                    f"Run directory experiment manifest differs at {field}: {tag_dir}"
                )
    else:
        experiment_path.write_text(
            json.dumps(experiment, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    treatment = {
        "schema_version": "treatment-manifest-v1",
        "protocol_version": PROTOCOL_VERSION,
        "treatment_id": f"{snapshot.tag}/{snapshot.name}",
        "model": {"identity": MODEL_ID, "temperature": MODEL_TEMPERATURE},
        "harness": {
            "tag": snapshot.tag,
            "version": snapshot.version,
            "sha256": harness_hash(snapshot),
        },
        "reflection_prompt_hash": sha256_file(REFLECTION_PROMPT),
        "dataset_hash": dataset_manifest["sha256"],
        "selection": {
            "policy": selection_policy,
            "seed": seed,
            "selected_question_ids": selected_question_ids,
            "batch_membership": batch_membership or [],
        },
        "budget": {
            "regime": resource_regime,
            "limits": token_budget
            or {"input_tokens": None, "output_tokens": None, "calls": None},
        },
        "token_usage": {
            "evaluation": token_usage or {
                "status": "not_yet_measured",
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "model_calls": None,
                "calls_missing_usage": None,
            },
            "reflection": {
                "status": "not_yet_measured",
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "model_calls": None,
                "latency_seconds": None,
            },
        },
    }
    path = version_dir / "treatment_manifest.json"
    path.write_text(
        json.dumps(treatment, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def record_reflection_usage(
    trace_path: Path, usage: dict[str, Any] | None, latency_seconds: float
) -> None:
    """Append one reflection call's measured usage to its treatment manifest."""
    path = trace_path.parent / "treatment_manifest.json"
    if not path.exists():
        return
    manifest = json.loads(path.read_text(encoding="utf-8"))
    reported = usage if isinstance(usage, dict) else {}
    manifest["token_usage"]["reflection"] = {
        "status": reported.get("status", "measured" if reported else "unmeasured"),
        "input_tokens": reported.get("input_tokens"),
        "output_tokens": reported.get("output_tokens"),
        "total_tokens": reported.get("total_tokens"),
        "model_calls": reported.get("model_calls", 1),
        "latency_seconds": reported.get(
            "latency_seconds", round(latency_seconds, 6)
        ),
    }
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def record_reflection_selection(trace_path: Path, selection: dict[str, Any]) -> None:
    """Attach the exact reflection evidence assignment to a run manifest."""
    path = trace_path.parent / "treatment_manifest.json"
    if not path.exists():
        return
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["reflection_selection"] = selection
    path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
