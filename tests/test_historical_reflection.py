import copy

import pytest

from historical_reflection import (
    enrich_reducer_ledger,
    validate_historical_map_response,
)


def finding():
    return {
        "normalized_failure_mode": "lost behavior",
        "supporting_case_ids": [1],
        "evidence": "Observed transition.",
        "affected_path": "system_prompt.md",
        "recommended_rule": "Preserve validated output shape.",
        "generality": "high",
        "confidence": 0.8,
        "likely_benefit": "Reduces regressions.",
        "regression_risk": "May be conservative.",
        "preserve_behavior": "Keep correct projections.",
        "transition_class": "regression",
        "causal_link": "Associated with a changed output rule.",
        "causal_confidence": 0.5,
        "preservation_constraint": "Keep exact requested projections.",
    }


def test_historical_map_validates_transition_fields():
    result = validate_historical_map_response(
        {
            "batch_id": "batch_001",
            "evidence_class": "regression",
            "findings": [finding()],
        },
        batch_id="batch_001",
        evidence_class="regression",
        allowed_case_ids={1},
        max_findings=8,
    )

    assert result["findings"][0]["finding_id"] == "batch_001-F001"
    assert result["findings"][0]["transition_class"] == "regression"


def test_historical_map_rejects_class_switch():
    payload = {
        "batch_id": "batch_001",
        "evidence_class": "regression",
        "findings": [finding()],
    }
    payload["findings"][0]["transition_class"] = "recovery"

    with pytest.raises(ValueError, match="changes transition class"):
        validate_historical_map_response(
            payload,
            batch_id="batch_001",
            evidence_class="regression",
            allowed_case_ids={1},
            max_findings=8,
        )


def test_historical_map_rejects_invalid_causal_confidence():
    payload = {
        "batch_id": "batch_001",
        "evidence_class": "regression",
        "findings": [copy.deepcopy(finding())],
    }
    payload["findings"][0]["causal_confidence"] = 2

    with pytest.raises(ValueError, match="causal_confidence"):
        validate_historical_map_response(
            payload,
            batch_id="batch_001",
            evidence_class="regression",
            allowed_case_ids={1},
            max_findings=8,
        )


def test_ledger_enrichment_links_regression_constraints():
    source = finding()
    source.update({"finding_id": "batch_001-F001", "batch_id": "batch_001"})
    ledger = [{"decision_id": "D001", "finding_ids": ["batch_001-F001"]}]

    enriched = enrich_reducer_ledger(ledger, [source])

    assert enriched[0]["regression_finding_ids"] == ["batch_001-F001"]
    assert enriched[0]["recovery_finding_ids"] == []
    assert enriched[0]["historical_preservation_constraints"] == [
        "Keep exact requested projections."
    ]
