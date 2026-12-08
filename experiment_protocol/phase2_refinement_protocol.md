# Phase 2.1 bounded MapReduce refinement

## Motivation

The primary M3 treatment consumed all 32 incumbent failures and recovered 21
of them, but it scored 63/77 versus M0's 64/77. Residual analysis found that
eight of M3's fourteen final errors had an earlier result-correct
`execute_sql` candidate, versus three of M0's thirteen. The M3 reducer also
accepted or merged every finding and expanded the harness more than M0. This
refinement tests whether case-complete accounting plus selective enactment can
retain the global view while reducing those candidate regressions.

## Frozen treatment

Run exactly one model-backed treatment, `m3r-mapreduce-refined`, from the same
`phase0-baseline-a/v0` trace used by M3. It uses all 32 failures, four batches
of eight, four concurrent map calls, and one reducer call. Every call uses the
fixed model with thinking and native JSON enabled, a 32,000-token completion
ceiling, and no retry.

Every map must disposition every assigned case. It must explicitly identify
candidate regression when a correct intermediate SQL candidate was abandoned.
The reducer must disposition every finding, may enact at most six decisions,
and may emit at most 3,000 replacement characters across complete replacement
files. Accepted and merged decisions are enacted; `deferred`, `rejected`,
`conflicting`, and `covered_by_existing_rule` decisions are not. At least one
traceable enacted decision must address candidate regression when the maps
report any such case. A deterministic critic enforces these conditions before
the proposal can be materialized.

## Execution and stopping rule

Generate the proposal once. A malformed map or reducer response is a recorded
treatment failure; do not retry or alter the prompts. If the critic passes,
inspect the proposal for benchmark-specific text, materialize it, and run one
complete 77-question evaluation. Do not tune Phase 2.1 after observing that
evaluation; proceed to Phase 3 regardless of outcome.

Compare the challenger with both the baseline and M0. Report accuracy,
recoveries, regressions, paired outcomes, and exact McNemar p-values. Also
re-run the candidate-regression residual analysis on the challenger. The
refinement is directionally successful if it improves M3's 63/77 score or
reduces M3's eight erroneous traces with a result-correct intermediate without
losing more recoveries. These are descriptive gates, not grounds for another
Phase 2 refinement.

### Recorded implementation amendment

The first M3r map stage returned four complete, normally terminated JSON
responses, but the validator rejected batches 001 and 003 because the map
prompt omitted two closed-contract details. Batch 001 used the intuitive label
`medium-high`; it is conservatively normalized to `medium`. Batch 003 retained
a positive best-query index while correctly using a null regression index for
non-regression cases; this is now accepted as informative metadata. The
original raw responses and usage remain immutable, each revalidation is
content-hashed and recorded, and no map call is repeated. `--resume` performs
only this deterministic revalidation and the still-unrun reducer call. This is
an implementation repair, not a second treatment sample.

## Commands

```powershell
python phase2.py propose runs/phase0-baseline-a/v0/traces.jsonl --method m3r --output-dir runs/phase2/m3r-mapreduce-refined
python phase2.py materialize runs/phase2/m3r-mapreduce-refined/proposal.json --tag phase2-m3r-mapreduce-refined --incumbent-tag phase0-baseline-a --incumbent-version 0
python experiment.py --tag phase2-m3r-mapreduce-refined --version 1
python compare_traces.py runs/phase0-baseline-a/v0/traces.jsonl runs/phase2-m3r-mapreduce-refined/v1/traces.jsonl --output runs/phase2/m3r-mapreduce-refined/paired_report.json
python compare_traces.py runs/phase1-s1-random-29/v1/traces.jsonl runs/phase2-m3r-mapreduce-refined/v1/traces.jsonl --output runs/phase2/m3r-mapreduce-refined/vs_m0_paired_report.json
python candidate_regression.py runs/phase2-m3r-mapreduce-refined/v1/traces.jsonl --output runs/phase2/m3r-mapreduce-refined/candidate_regression_report.json
```

Run the commands one at a time. The first and third commands are model-backed
and intentionally left to the experiment operator.

## Frozen result

M3r scored 55/77. Against the baseline it produced 14 recoveries and 4
regressions (exact McNemar p = 0.0308837890625). Against primary M3 (63/77),
M3r had 4 recoveries and 12 regressions (p = 0.076812744140625). Against M0
(64/77), it had 4 recoveries and 13 regressions (p = 0.049041748046875).

The candidate-regression count fell from 8 of M3's 14 errors to 7 of M3r's 22
errors. This is only one fewer absolute candidate regression while adding
eight total errors. The refinement therefore fails the frozen directional
gate: it reduced one targeted symptom but lost substantially more correct
behavior and recoveries. Do not tune or promote the M3r harness. Preserve it as
a negative result and proceed to Phase 3, where historical stable-correct and
regression evidence can directly constrain proposal enactment.
