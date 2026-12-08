# Phase 1 decision log

- Date: 2026-08-16
- Experiment treatments: S0 first-20; S1 random at seeds 11, 29, and 47;
  S2 stratified at seed 11; S3 diverse at seeds 11, 29, and 47.
- Hypothesis: representative failure selection will produce safer or more
  accurate full-corpus challengers than the positional first-20 policy at the
  same 20-case and one-reflection-call budget.
- Fixed factors: `deepseek-v4-flash`, temperature 0, `phase0-baseline-a/v0`,
  the same frozen incumbent trace, unchanged reflection prompt and case view,
  20 failure cases, one reflection call, and all 77 evaluation questions.
- Primary results: S0 scored 64/77. Random scored 60, 64, and 64 (mean 62.67).
  Stratified scored 59. Diverse scored 59, 66, and 64 (mean 63.0).
- Guardrail results: S0 had three regressions. Random averaged four regressions;
  diverse averaged three; stratified had eight. Random and diverse both had
  mean pairwise correctness agreement of 80.09%, while diverse had the wider
  accuracy range and higher reflection-token cost.
- Cost: eight reflections and eight full challenger evaluations consumed
  9,953,580 tokens over 3,591 model calls. Reflection itself used 526,375 tokens.
- Unexpected results: all policies produced large improvements over the
  incumbent, but neither random nor diverse reliably improved on first-20.
  The best individual result, diverse seed 29 at 66/77, did not reproduce across
  diverse seeds. Stratification increased regressions rather than reducing them.
- Decision: do not claim that representative sampling outperforms first-20.
  Adopt deterministic random sampling to remove positional bias, with seed 29
  and sample size 20 frozen for the next phase. This evaluated configuration
  matched S0 at 64/77, had one regression, used the fewest reflection tokens,
  and proposed the smallest one-file change among the tied 64/77 treatments.
- Phase 2 handoff: reuse `s1-random-29` as M0. Use its exact `selection.json`
  (SHA-256 `219d8a099f928129ff3fad5ae766113e94462c2ca4077f25c2b4a01885beee33`)
  so Phase 2 does not resample or spend another M0 reflection/evaluation call.
- Remaining uncertainty: seed 29 was selected after observing closed-corpus
  outcomes; it may overfit this corpus. Only three random/diverse seeds were
  tested, challenger runs include measured model variance, and neither S0 nor S2
  has a same-policy replication.
