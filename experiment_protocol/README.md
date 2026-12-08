# Experiment protocols and recorded results

This directory records the experiment designs, validation schemas, and curated
results through Phase 3. The original questions, reference SQL, database, traces,
and model responses are now versioned in `data/` and `runs/` alongside these
summaries. Credentials remain excluded. See [the asset inventory](../docs/assets.md)
and [migration record](../docs/migration.md) for sizes and provenance.

| Phase | Protocol | Recorded evidence | Status |
| --- | --- | --- | --- |
| 0 | Foundation described below | [Decision](phase0_decision_log.md), [report](baseline_report.json) | Two baselines completed: 45/77 and 46/77. |
| 1 | [Failure selection](phase1_protocol.md) | [Decision](phase1_decision_log.md), [report](phase1_report.json) | Eight treatments evaluated; random-29 selected as working default. |
| 2 | [Reflection orchestration](phase2_protocol.md) | [Decision](phase2_decision_log.md), [report](phase2_report.json), [residual analysis](phase2_residual_analysis.md) | M3 63/77 versus M0 64/77; budget failures and rejected proposal also recorded. |
| 2 refinement | [Selective MapReduce](phase2_refinement_protocol.md) | Frozen result within the protocol | M3r 55/77; negative result, not promoted. |
| 3 | [Historical evidence](phase3_protocol.md) | Retrospective result within the protocol; [aggregate report](phase3_report.json) | H0/H3 69/77, H1 66/77, H2 65/77 from 71/77; prospective confirmation pending. |

The phase documents retain their original research chronology. A command example
is not evidence of an executed experiment. The original [research plan](../docs/experiment_plan.md)
also describes later work that has not been established as complete.

## Phase 0 foundation

`data/dev.json` is the only experiment corpus. Its exact byte hash, 77 ordered
question IDs, count, and database ID are frozen in `dataset_manifest.json`.
Evaluation validates the complete input file before applying an optional
development `--limit`, so a changed or reordered corpus fails before model use.

An experiment is named by its tag. A treatment is named `<tag>/v<N>` and writes
artifacts below `runs/<tag>/v<N>/`. `runs/<tag>/experiment_manifest.json` fixes
the shared protocol; `treatment_manifest.json` records model settings, content
hashes, evidence selection, seed, batches, budget regime, and measured usage.

Two resource regimes are predeclared:

- `equal_budget`: matched model-call and approximate input/output token budgets.
- `operational`: each method's intended real-world call and token budget.

The proposal, treatment manifest, and paired metric formats are defined by the
JSON Schema files in this directory. Generated manifests and detailed reports
are versioned under `runs/`; these schemas, the dataset identity, and reviewed
result summaries provide the compact index to that evidence.

Compare two complete 77-question traces with:

```powershell
python compare_traces.py runs/<tag>/v0/traces.jsonl runs/<tag>/v1/traces.jsonl --output runs/<tag>/v1/validation_report.json
```

The report includes all four paired outcomes, their question IDs, accuracy and
net change, regression/recovery rates, challenger reason counts, and an exact
two-sided McNemar p-value. No timestamps or filesystem paths are embedded, so
the same trace bytes always produce the same report.

The Phase 0 model-backed handoff is intentionally separate from implementation:

```powershell
python experiment.py --tag phase0-baseline-a
python experiment.py --tag phase0-baseline-b
python compare_traces.py runs/phase0-baseline-a/v0/traces.jsonl runs/phase0-baseline-b/v0/traces.jsonl --output runs/phase0-baseline-repeatability.json
```

Both tags start from byte-identical `v0` harnesses. The final command freezes
run-to-run agreement and accuracy variance in a content-hashed JSON report. Fill
in `decision_log_template.md` after reviewing that report and before Phase 1.

Later phases have dedicated frozen protocols:

- `phase1_protocol.md` compares failure-selection policies.
- `phase2_protocol.md` compares single-call and MapReduce reflection.
- `phase2_refinement_protocol.md` freezes the one-run selective MapReduce
  refinement before Phase 3.
- `phase3_protocol.md` compares fixed-architecture historical evidence arms.
