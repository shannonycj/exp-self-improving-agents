# Learnings and research implications

## Evaluation must cover the delivered answer

**Observed.** The SBS checker could accept correct structured findings while the
raw answer misstated a percentage, a contribution, or a table cell. One audited
case printed a value approximately ten times its correct value. The so-called
narrative consistency check compared a deterministic host-rendered report with
its renderer, rather than validating the complete raw answer. The audit counted
56 archived machine-pass/semantic-fail disagreements across heterogeneous studies;
that is an inventory, not a pooled error rate. [S04](05-sources.md#s04)

**Implication.** Define the object each check certifies. A structured-output
contract is valuable, but its pass label cannot silently become a complete
answer-quality label. Check the values that actually reach the user, not just
the intermediate representation from which a separate report could be built.

**Possible design.** For a user-certified successful trace, propose consequential
checkpoints for expert review and then implement checks for those agreed facts.
For a failed trace, begin with the expert's diagnosed defect. The resulting label
is scoped to checkpoint coverage. Review a sample of passing answers to test
whether important defects escape. This is a proposed workflow and carries a
domain-expert time cost; it has not been validated by the reported studies.

## A valid local repair does not establish safe transfer

**Observed.** AppWorld failure replays verified corrections on 16 DeepSeek and
seven Qwen training cases. Final refined performance nevertheless moved by +3
and −3 points, with intervals including zero. An attachment-reference lesson
improved a source grader outcome while leaving recipient access unresolved.
The learned candidate later omitted an original PDF. [S05](05-sources.md#s05),
[S13](05-sources.md#s13)

**Implication.** Preserve the distinction between a source-task repair and a
portable rule. A merger should receive the conditions under which the lesson
was verified, the postcondition it achieved, and cases where it should not apply.

**Possible design.** Store each lesson with: triggering state, requested operation,
verified postcondition, excluded operations, source cases, and checker caveats.
Compare this representation against prose-only consolidation using matched
training evidence. Do not substitute a new representation into a frozen run and
continue calling its result the same experiment.

## Skill attribution is a subtask problem

**Observed.** SkillX epoch 2 registered files on 99 tasks but recorded reads on
97. Even a complete read is only evidence that the text was available to an
actor. AppWorld workflows combine selection, API use, content creation, and final
submission; failure in one step does not assign responsibility to every skill.
[S10](05-sources.md#s10)

**Implication.** Track exposure, access, application, and outcome separately.
An attribution claim needs a link between a particular instruction, the relevant
decision, and a checked postcondition. Whole-task success/failure is too coarse
when several skills govern different workflow stages.

**Possible design.** Annotate trace spans with candidate skill applicability,
retain uncertainty when the deciding actor or action is missing, and use bounded
ablation or controlled replay for important causal claims. This is a research
direction, not an attribution capability already demonstrated here.

## Final submission deserves its own interface contract

**Observed.** SkillX's rerun had 125 answer-only failures across three arms;
122 expected `answer=None`. On the saved shopping example `07bb666_1`, all arms
made the required app changes. The no-skill arm completed with null and passed;
the skill arms submitted summaries and failed. The nine-point epoch-2-over-epoch-1
official improvement came entirely from net answer-only flips.
[S10](05-sources.md#s10)

**Implication.** An instruction can be present in the prompt and still fail at
the final action. Adding more prose about the same convention may be less useful
than making the action's type explicit.

**Possible design.** On training tasks, test separate completion actions for
“finish an action-only workflow” and “submit a requested value,” leaving the
supervisor in charge of when to finish. Keep the official evaluator unchanged
and report answer-only errors separately. Reuse frozen libraries for this test
rather than paying for another extraction campaign first.

## More library entries do not guarantee better retrieval

**Observed.** SkillX grew from 84 to 151 accepted skills. Epoch 2 selected a
pair with cosine similarity at least 0.95 on 83 of 99 matched tasks; epoch 1
did so on none. Most duplicate-pair occurrences linked a retained older entry
with a newly added entry. The released update replaces exact-name matches, while
similar procedures with different names can coexist. This is a structural
explanation for redundancy, not proof that redundancy caused lower accuracy.
[S10](05-sources.md#s10)

**Implication.** Measure library coverage, library redundancy, selected-set
redundancy, and actual use as separate quantities. File counts are not a quality
metric, and a larger index can spend its retrieval slots on overlapping advice.

**Possible design.** Compare cross-epoch semantic deduplication or diversity-aware
selection on the same frozen library, tasks, and context budget. Measure what
coverage is lost as well as what duplicate exposure is removed.

## Preserve successful behavior while repairing failures

**Observed.** In SQL, 31/32 baseline failures were cited by MapReduce findings,
but broader coverage did not beat single-call reflection. In 8/14 M3 errors,
the trace had already executed a result-correct intermediate query and then
returned a wrong final query. A refinement that targeted this symptom reduced
its absolute count by one while total errors increased by eight. Historical
H3 reduced regressions relative to H0 but also reduced recoveries.
[Q02](05-sources.md#q02), [Q04](05-sources.md#q04), [Q05](05-sources.md#q05)

**Implication.** Better diagnosis is not the same as better enactment or final
candidate choice. A repair mechanism must protect successful behavior, and its
acceptance rule must consider both gains and losses.

**Possible design.** Associate proposed edits with preservation cases, allow
defer/no-change decisions, and test adoption gates prospectively. Keep failed
refinements as negative results rather than tuning them on the same evaluation
until their score rises.

## The information available before learning determines headroom

**Observed.** SBS pilots with formula-containing knowledge left too few genuine
failures to qualify acquisition. Removing formulas while retaining definitions
produced a usable failure pool and large held-out machine-check gains. Both
seeds saw the same knowledge snapshot in that new study.
[S03](05-sources.md#s03)

**Implication.** A ceiling effect can make a learning method look unnecessary;
an artificially weak starting condition can make it look unusually effective.
Describe what the model, initial skill, and retrievable knowledge already know
before attributing the change to learning.

**Possible design.** Hold the evidence boundary fixed across controls, publish
that boundary, and vary initial knowledge as a separate experimental factor.
Do not mix the formula-knowledge pilots into the definitions-only final table.

## Efficiency has several denominators

**Observed.** Trace2Skill's longer AppWorld skills increased evaluation tokens
while model-call counts barely changed. SkillX reduced evaluation tokens but
paid 158.42 million build chat tokens. SBS's combined acquisition spending was
not verified, despite verified final-execution usage. Cache-aware recorded charges
did not move in exact proportion to token totals.
[S03](05-sources.md#s03), [S05](05-sources.md#s05), [S10](05-sources.md#s10)

**Implication.** Report quality before cost-based selection, and distinguish
build cost, per-task cost, cost per checked success, and full economic cost.
Fewer tokens are an operational result; incomplete billed amounts cannot support
a complete ROI claim.

## Candidate status and next questions

| Workstream | Current decision | Useful next question, if separately authorized |
| --- | --- | --- |
| SBS machine-first | No winner selected; narrative review pending | Do the frozen raw answers retain the machine-check improvement under blinded final-only review? |
| AppWorld Trace2Skill | Closed; handwritten seed retained | Which applicability conditions distinguish useful local repairs from harmful transferred rules? |
| SkillX AppWorld | Positive-pilot criterion not met | Can a training-tested completion interface fix answer-only errors before another library build? |
| SQL MapReduce/refinement | Single-call default retained; M3r negative | Can edit-level preservation controls prevent regressions without suppressing recoveries? |
| SQL historical evidence | Retrospective H3 signal unconfirmed | Does H3 preserve more correct behavior on a fresh history under a predeclared adoption rule? |

These are decision inputs, not queued experiments. The material does not authorize
additional model spending, reruns of frozen studies, or deployment of a candidate.
