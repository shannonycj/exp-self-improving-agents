# Phase 0 decision log

- Date: 2026-08-14
- Experiment tags: `phase0-baseline-a`, `phase0-baseline-b`
- Hypothesis and treatments: establish corpus identity, artifact reconstruction,
  deterministic paired reporting, and baseline run-to-run variance. Both runs
  evaluate the same canonical `v0` harness independently.
- Fixed factors: `deepseek-v4-flash`, temperature 0, canonical `v0` harness,
  all 77 ordered questions, `financial` database, execution-based evaluation.
- Varied factors: ordinary model/service run variance only.
- Dataset hash:
  `5572c7c7b2229684612d716194f16e135e8d4dc9e74102da224748574c0c24c1`
- Reflection selections, seeds, and budgets: no reflection; full corpus in fixed
  order; no sampling seed; operational resource regime.
- Primary results: run A scored 45/77 (58.44%); run B scored 46/77 (59.74%).
  Accuracy differed by one question (1.30 percentage points).
- Guardrail results: 41 stable correct, 4 regressions, 5 recoveries, and 27
  stable wrong. Per-question agreement was 68/77 (88.31%); exact two-sided
  McNemar p = 1.0. The two runs used the same dataset and harness hashes.
- Resource results: 929 model calls, 2,059,857 input tokens, 250,765 output
  tokens, 2,310,622 total tokens, and 2,810.24 seconds across both runs.
- Unexpected failures or confounders: temperature zero still produced nine
  different per-question outcomes. Two repetitions estimate variance only
  coarsely and do not establish a stable confidence interval.
- Decision: adopt the Phase 0 foundation and proceed to Phase 1. Treat changes
  of roughly one question as within observed baseline noise unless replicated.
- Configuration frozen for the next phase: fixed dataset manifest, full-corpus
  challenger evaluation, content hashes, treatment manifests, and paired report
  schema.
- Remaining uncertainty: repeatability beyond two runs, provider-side model
  revisions, and cost estimates (token usage is measured; monetary pricing is
  intentionally not assumed).
