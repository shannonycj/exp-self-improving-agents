# Phase 2 residual analysis

## Scope

This analysis compares the evaluated M0 random-29 challenger (64/77) with the
primary all-failures MapReduce challenger (63/77), focusing on the nine
questions correct only in M0. Intermediate `execute_sql` candidates were
re-evaluated against the frozen reference query using the same read-only
execution evaluator.

## Main findings

Map coverage was high: 31 of the 32 baseline failures appeared in at least one
map finding (96.9%). Question 19 was the only baseline failure omitted from all
findings. Of the eight questions correct only in M3, seven were baseline
failures and every one of those seven was cited by a map finding; question 103
was baseline-correct and therefore absent from the failure batches.

The dominant residual was final-candidate regression rather than missing
evidence. Seven of the nine M0-only successes had a result-correct SQL candidate
executed earlier in the M3 trace and then replaced it with an incorrect final
query. Across all M3 errors, 8/14 had a correct intermediate candidate; M0 had
the same problem in only 3/13 errors.

The M3 reducer enacted all 23 findings as 14 accepted or merged decisions. It
rejected none and reported no conflicts. Eight decisions had support from only
one batch. The resulting replacement harness contains 4,449 characters and 12
major system-prompt bullets, versus M0's one-file, 2,125-character proposal.

## M0-only residuals

| ID | Baseline | Map evidence | Correct intermediate | Diagnosis |
|---:|---|---|---|---|
| 10 | wrong | Two findings; D004 and D006 | Execute 1 of 2 | The final query broadened projection and dropped the top-1 condition despite explicit final-candidate and superlative rules. |
| 19 | wrong | No finding; only omitted baseline failure | Execute 2 of 3 | Map coverage miss followed by replacement of a correct self-contained top-1 query with a hard-coded, broad exploratory query. |
| 26 | correct | Not eligible for failure maps | Execute 1 of 2 | Preservation gap: a correct one-column `LIMIT 1` query was replaced by a seven-column `LIMIT 5` query. |
| 36 | wrong | One finding; D005 | None | The mapper identified semantic column ambiguity, but the final agent still selected region rather than district name. |
| 40 | correct | Not eligible for failure maps | Execute 3 of 4 | Preservation gap: the direct client-district candidate was correct, but the final query switched back to the account-district path. |
| 45 | wrong | Two findings; D001 and D009 | None | The mapper diagnosed projection and shape, but the remaining error was semantic mapping of branch location; the root cause was incomplete. |
| 50 | correct | Not eligible for failure maps | Execute 2 of 4 | Preservation gap: the correct direct client count was replaced by an account-district relationship query. |
| 59 | wrong | One finding; D010 | Execute 5 of 6 | A correct candidate was followed by an unsupported `OWNER` predicate, violating the final no-invented-filter rule. |
| 100 | wrong | One finding; D001 | Execute 1 of 2 | The correct minimum-amount query was replaced by a broad multi-column ordered listing. |

Three M0-only cases (26, 40, and 50) were baseline-correct, so failure-only
reflection could not provide preservation evidence for them. Six were baseline
failures; five were cited by findings, but the final agent failed to apply the
accepted rule or abandoned a correct candidate. More raw failure coverage alone
cannot solve these two failure classes.

## Recommended MapReduce refinements

### 1. Require per-case map dispositions

Every map response should account for every case in its batch. A case must cite
one or more finding IDs or carry an explicit `no_generalizable_finding` reason.
This would have made the omission of question 19 visible before reduction.

Maps should separately label:

- root cause;
- observable final-query symptom;
- whether an earlier `execute_sql` candidate was result-correct or clearly
  better aligned with the requested shape;
- which later action caused candidate regression.

### 2. Add preservation controls

Failure-only maps cannot protect baseline-correct behavior. Add dedicated
stable-correct or prior-recovery batches selected for the same modes and schema
paths affected by proposed rules. The reducer must attach their constraints to
each enacted edit. This directly anticipates Phase 3's regression, recovery,
and stable-correct evidence classes.

### 3. Separate accepted findings from enacted instructions

Diagnostic coverage should remain broad, but not every valid finding should
become prompt text. Extend reducer decisions with `enacted`, `deferred`, or
`covered_by_existing_rule`. Require stronger justification for single-batch
rules and an explicit check against preservation controls. Keep all findings in
the ledger even when they are not enacted.

### 4. Impose an instruction budget

The reducer should target one compact system-prompt checklist and enact at most
roughly five or six non-overlapping rules unless additional rules have
independent cross-batch support. Merge overlapping decisions such as exact
projection and output-shape validation. Proposal size is a risk signal, not
only a hard safety limit.

### 5. Make candidate selection monotonic

Replace the broad instruction that runtime success is insufficient with a
stopping rule:

1. After each successful execution, compare the candidate with a short fixed
   checklist: requested columns, requested row count/order, stated filters, and
   requested aggregation.
2. Once a candidate satisfies the checklist, retain it as the final candidate
   and stop exploration.
3. Replace it only to fix a named checklist defect; never broaden projection,
   add an unstated predicate, or drop a top-N constraint afterward.

The `execute_sql` description can reinforce this candidate-retention contract.
This refinement directly targets the seven M0-only cases and eight total M3
errors where the correct answer existed earlier in the trace.

### 6. Add a reducer proposal critic

Before materialization, run a deterministic validation pass over the reducer
artifact to check:

- every case disposition is covered;
- every enacted rule is linked to findings and preservation constraints;
- no two enacted rules duplicate or weaken each other;
- the proposed checklist stays within its instruction budget;
- high-risk single-batch findings are deferred when controls are absent.

This critic need not see raw traces and therefore adds little context pressure.

## Phase 3 implication

MapReduce remains a strong structural fit for Phase 3, but Phase 3 should use
the refinements above. Dedicated regression and stable-correct batches address
the three unseen preservation failures, while transition-aware maps can detect
correct-candidate-to-wrong-final transitions directly. Use the same refined
MapReduce architecture for H0–H3 to avoid confounding reflection method with
historical evidence, and keep M0 as an external accuracy reference.
