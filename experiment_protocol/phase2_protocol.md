# Phase 2 protocol: all-failures MapReduce reflection

## Primary question

Can MapReduce reflection consume all 32 failures from the frozen
`phase0-baseline-a/v0` trace and produce a safe harness proposal that improves
the full 77-question evaluation?

The principal incentive is evidence coverage. Token use is measured and
reported, but the primary operational treatment is not constrained to the
single-call budget.

## Primary treatment

`m3-mapreduce-all-failures` uses:

- all 32 failures selected deterministically;
- four batches of eight cases;
- four bounded-parallel map calls;
- atomic findings rather than complete harness files from each map;
- one sequential reducer after all maps validate;
- thinking mode retained to keep the fixed model behavior;
- native JSON output plus strict local schema validation;
- an independent 32,000-token ceiling for every map and for the reducer;
- no automatic retry, so any failure remains explicit and inspectable.

The reducer must account for every finding exactly once as accepted, merged,
rejected, or conflicting. Every final edit must be traceable to an accepted or
merged decision for the same path. Prompt and proposed-harness size limits
remain enforced.

## Historical pilot artifacts

M0 reuses the evaluated Phase 1 random-29 result: 64/77, one regression, and 20
recoveries. M1, M2, M1b, and the earlier low-ceiling M3 runs are retained for
audit, but they are not the main MapReduce test:

- M1 and the low-ceiling M3 established that DeepSeek completion ceilings
  include substantial thinking tokens.
- M2 tested an equal-budget question that is secondary to the evidence-coverage
  objective and could not emit map findings at 1,500 tokens per call.
- M1b was a post-hoc diagnostic whose proposal failed the benchmark-specificity
  review and was not materialized.

These artifacts must not be deleted or silently reclassified as accuracy
results.

## Proposal generation

Run the primary model-backed treatment:

```powershell
python phase2.py propose runs/phase0-baseline-a/v0/traces.jsonl --method m3 --output-dir runs/phase2/m3-mapreduce-all-failures
```

Inspect `proposal.json`, `treatment_manifest.json`, `map_findings.json`, every
file under `maps/`, and `reducer_decision.json`. Do not materialize a proposal
that contains question-specific answers, benchmark-specific schema shortcuts,
untraceable edits, or an empty `changes` list.

## Challenger evaluation

After proposal review, materialize the accepted challenger:

```powershell
python phase2.py materialize runs/phase2/m3-mapreduce-all-failures/proposal.json --tag phase2-m3-mapreduce-all-failures --incumbent-tag phase0-baseline-a --incumbent-version 0
```

Run the long full-corpus evaluation:

```powershell
python experiment.py --tag phase2-m3-mapreduce-all-failures --version 1
```

Finalize the paired comparison:

```powershell
python phase2.py finalize --output-dir runs/phase2/m3-mapreduce-all-failures --incumbent-trace runs/phase0-baseline-a/v0/traces.jsonl --challenger-trace runs/phase2-m3-mapreduce-all-failures/v1/traces.jsonl
```

## Decision rule

Adopt MapReduce only if the primary treatment produces a generalizable,
traceable proposal and its paired 77-question outcome is competitive with or
better than M0 at an operationally acceptable measured cost. Equal-budget
results remain secondary diagnostics, not a prerequisite for adoption.

## Outcome

The primary treatment completed all maps and reduction, producing 23 findings
and 14 traceable decisions. Its challenger scored 63/77 versus M0 at 64/77.
Directly, M0 had nine uniquely correct questions and M3 had eight; the exact
paired McNemar p-value was 1.0. MapReduce therefore remains a viable
all-failures operational option, but M0 remains the default for Phase 3 because
M3 did not improve accuracy and used 2.81 times as many reflection tokens.
