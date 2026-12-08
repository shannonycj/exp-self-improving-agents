# Phase 2 decision log

- Date: 2026-08-17
- Experiment treatments: M0 reused the evaluated Phase 1 random-29 single-call
  treatment; M1 expanded the single call to all 32 failures; M2 used two
  equal-budget map batches; M3 used four operational map batches. M1b was a
  post-failure diagnostic added after M1 exhausted its completion budget.
- Hypothesis: structured independent map reviews followed by a reducer can
  consume all current failures, improve diagnostic coverage, and produce a
  safer or more accurate harness proposal. Token cost is a secondary operational
  measure rather than the primary constraint.
- Fixed factors: `deepseek-v4-flash`, temperature 0,
  `phase0-baseline-a/v0`, the frozen 77-question trace, the same reflection
  case representation, and the five-file editable harness allowlist.
- M0 result: the reused challenger scored 64/77 with one regression and 20
  recoveries. No new Phase 2 model calls were made for M0.
- M1 result: the 7,000-token ceiling was infeasible. Four measured attempts
  reached `finish_reason: length`; three returned empty content and one returned
  truncated JSON. An earlier unmeasured attempt also failed JSON parsing.
- M2 result: all four map attempts consumed exactly 1,500 output tokens and
  returned empty content. Both batches failed, so the reducer was correctly
  skipped.
- M1b result: the 16,000-token diagnostic completed in one call using 10,479
  output tokens, but its proposal named benchmark-specific tables and columns,
  including `account`, `disp`, `card`, `loan`, `trans`/`order`, and
  district/region. The proposal was rejected before materialization to preserve
  the generalization guardrail.
- Low-ceiling M3 pilot: all four maps reached `finish_reason: length` at 6,000
  tokens and returned empty content. The reducer was correctly skipped.
- Primary all-failures M3 result: all four maps and the reducer completed on
  their first attempts. They reviewed all 32 failures, emitted 23 findings and
  14 traceable reducer decisions, and produced a two-file general proposal.
  The challenger scored 63/77 with three regressions and 21 recoveries from the
  baseline.
- Direct comparison with M0: M0 scored 64/77 and M3 scored 63/77. Fifty-five
  questions were correct in both, nine were correct only in M0, eight were
  correct only in M3, and five were wrong in both. The exact paired McNemar
  p-value was 1.0, so this run establishes complementary behavior but no M3
  accuracy advantage.
- Cost: primary M3 reflection consumed 164,033 tokens over five calls, versus
  M0's 58,341 tokens in one call. Including the primary challenger evaluation,
  M3 consumed 1,471,223 treatment tokens versus 1,289,077 for M0. Across all
  Phase 2 pilots, primary reflection, and primary evaluation, 461 measured calls
  consumed 2,172,338 tokens; one initial M1 call lacks usage metadata.
- Unexpected result: completion-token usage includes extensive hidden reasoning.
  Splitting evidence across calls duplicates that overhead, so the nominally
  equal-budget M2 treatment could not emit findings, and even the adaptive M3
  pilot maps could not emit final JSON. Once adequately provisioned, the primary
  maps succeeded and produced eight correct answers that M0 missed, but also
  lost nine answers that M0 got right.
- Decision: do not replace M0 as the default reflection method. The primary
  treatment proves that MapReduce can consume all failures and generate a safe,
  fully traceable proposal, but it did not improve full-corpus accuracy and cost
  2.81 times as many reflection tokens. Retain MapReduce as an operational
  option because its eight M0-only recoveries show complementary evidence use.
- Failure investigation: DeepSeek V4 defaults to thinking mode, and its
  completion ceiling includes both hidden reasoning and final content. Raw
  `tool_calls` also contribute approximately 89–91% of serialized case-field
  characters in the M3 map prompts. The treatments requested JSON in prose but
  did not enable native API JSON mode. The first diagnostic changes only the
  thinking toggle while preserving frozen M3 batch 1 and its 6,000-token
  ceiling. This isolated probe was superseded before execution by the simpler
  primary all-failures operational treatment.
- Residual analysis: maps cited 31/32 failures, so missing evidence was not the
  main limitation. Seven of the nine M0-only successes had a correct candidate
  executed earlier in the M3 trace and then replaced by an incorrect final
  query. Across all errors this occurred in 8/14 M3 cases versus 3/13 M0 cases.
  The reducer also enacted every finding, producing a 4,449-character harness
  versus M0's 2,125 characters. Refine candidate retention, per-case map
  dispositions, preservation controls, and reducer instruction budgeting.
- Phase 3 handoff: use refined current-failures-only MapReduce as the internal
  H0 so H0-H3 hold reflection architecture fixed while varying historical
  evidence. Keep M0's 64/77 result as an external accuracy reference. M1b is
  not eligible because its proposal failed the benchmark-specificity review.
