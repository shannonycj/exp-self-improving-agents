# Learning agent skills from experience

Study and experiment report · 8 December 2026

## Introduction

Our work asks whether an agent can improve from execution experience while its
foundation model stays fixed. The persistent changes are outside the weights:
instructions, tool descriptions, procedures, and skill libraries. This makes an
improvement inspectable, versionable, and potentially reusable across tasks.

The central difficulty is turning a local observation into guidance that helps
the next execution. A repaired training case can teach a useful procedure, but
can also teach a benchmark convention or an instruction that is harmful outside
its original conditions. A larger skill can cover more cases while making every
execution more expensive. A checker can label an output successful while leaving
part of the actual user deliverable unexamined.

We investigated these issues through three complementary environments:

| Environment | What it exposes | What we can measure |
| --- | --- | --- |
| SBS dollar C-60 analysis | Numerical analysis, evidence use, and analytical writing in synthetic portfolio worlds | Structured arithmetic and evidence checks; separately reviewed answer quality |
| AppWorld | Multi-step workflows across simulated apps, executed through Python and documented APIs | Official state/answer checks, paired task changes, tool traces, and deliverable audits |
| BIRD-style Text-to-SQL | A small editable harness around four fixed read-only database tools | SQL execution-result agreement, recoveries, regressions, and reflection usage |

In SBS, dollar C-60 is a synthetic portfolio rate: summed `age60_bal` divided
by summed `curr_bal_lag_2m` exposure. Tasks compare periods and explain the
change through segment-rate effects, mix, entry/exit, and reconciliation, then
produce evidence-backed findings. These are descriptive fixtures, not causal
or stateful migration analyses. [S14](05-sources.md#s14)

AppWorld provides state-based tests for app workflows and unwanted side effects.
It is the execution benchmark, rather than a skill-learning algorithm.
[AppWorld paper](https://arxiv.org/abs/2407.18901)

The strongest positive finding is that learned SBS skills substantially improved
held-out **machine-contract success** once the initial knowledge stopped supplying
the calculation method. The strongest cross-study caution is that automatic
refinement did not establish reliable improvement in our AppWorld comparisons,
and increased reflection complexity did not beat the simpler SQL baseline.

## Research questions

1. Can successful and failed trajectories produce reusable procedures that improve
   fresh executions?
2. Does refinement add value beyond a handwritten skill or simply making skills
   available to the agent?
3. Which part of a change transfers: the procedure, its applicability conditions,
   its tool bindings, or a checker-specific convention?
4. How do labeling, retrieval, instruction growth, and final-submission behavior
   affect the measured outcome?
5. What evidence is needed before adopting a new skill or harness version?

## Methodology

### Two approaches to retaining experience

**Trace2Skill** turns trajectories into edits to a target skill. Independent
success and error analysts propose patches against the same starting skill;
agentic error analysis can test repairs, and a hierarchy merges the proposals
into a consolidated skill. Our SBS and AppWorld implementations adapt that
idea to different execution and feedback contracts. They are local adaptations,
not reproductions of the paper's reported benchmark results.
[Trace2Skill paper v5](https://arxiv.org/html/2603.25158v5), [S12](05-sources.md#s12)

**SkillX** retains a library of planning, functional, and atomic skills, rather
than consolidating everything into one target document. Its retrieval procedure
uses a task-specific pseudo-plan to find relevant lower-level guidance. Our
AppWorld rerun used the released two-epoch construction pipeline on a fixed
saved corpus, then exposed retrieved files through native DeepAgents loading.
[SkillX paper v1](https://arxiv.org/html/2604.04804v1), [S11](05-sources.md#s11)

Our operational classification is harness improvement under an externally
maintained improvement procedure. Neither local method autonomously rewrites
and validates the procedure that will govern its own future updates. The work
therefore supports bounded experience learning; it does not demonstrate general
recursive self-improvement.

### Evaluation principles

Within each comparison we preserve the task population, starting artifact,
model route, runtime, and evaluation contract as far as the registered design
allows. We retain failed analyses and acquisitions, freeze candidates before
evaluation, and compare paired gains and losses rather than aggregate scores
alone. Resource interruptions are distinguished from delivered task errors.

The units differ across studies. SBS repeated episodes are clustered within
synthetic worlds. AppWorld's current matched comparisons use 100 scenarios and
one execution per task per condition; their bootstrap intervals describe task
composition uncertainty, not repeated-execution variance. SQL uses a closed
77-question corpus from one database for both reflection and evaluation, so its
results measure optimization on that corpus, not unseen-task generalization.
The [methodology companion](02-methodology.md) gives the full distinctions.

## Experiment results

### SBS established both a positive learning result and a checker boundary

The original SBS quality comparison reviewed 143 delivered answers from 144
attempts. Provisional ready-for-use counts were 30/48 without a skill, 38/48
with the vetted skill, and 33/48 with a generated skill. The vetted procedure
performed best in that unblinded review. The review was completed across the
delivered answers, but remained uncalibrated; it is stronger coverage than the
earlier 34-answer sample, not a calibrated ground-truth evaluation.
[S01](05-sources.md#s01)

A later semantic-feedback experiment produced a working review-and-repair
workflow but readiness of 11/16 for the semantic candidate versus 13/16 for its
seed. Three semantic executions hit resource limits; two were regressions.
That score is readiness under the frozen resource protocol, not evidence that
semantic feedback necessarily worsens completed answers with adequate compute.
[S02](05-sources.md#s02)

The machine-first definitions study then separated the calculation method from
the accessible knowledge. Definitions remained available, but allocation formulas
were removed. It collected 128 labeled training episodes and evaluated six
finished packages in 384 held-out episodes across 16 final worlds.

| Starting skill | Unchanged | Learned replicate A | Learned replicate B |
| --- | ---: | ---: | ---: |
| Interface-only | 29/64 | 62/64 | 59/64 |
| Vetted | 34/64 | 55/64 | 50/64 |

The interface-only learned packages were one-repair ablations; the vetted
packages allowed six repairs. Both full six-repair interface acquisitions failed
before producing a package. This prevents a matched conclusion about repair
depth. Final execution used 137,888,389 verified tokens and 5,109 model calls;
combined creator-plus-repair acquisition usage was not verified. No package was
selected, and final narrative review remained pending in the owning report and
saved summary. [S03](05-sources.md#s03)

![SBS machine-check results by starting skill and learned replicate](figures/sbs-machine-first.png)

The result supports learning the checked analytical procedure from experience.
It does not certify the quality of every free-form answer. An audit found cases
where structured findings were correct but prose or table cells were wrong:
the grader checked a deterministic report rendered from structured findings,
not the agent's full raw answer. [S04](05-sources.md#s04)

### Trace2Skill on AppWorld did not establish reliable refinement gains

The repaired DeepSeek comparison provides the clearest separation between
having a skill and refining it:

| Condition | Official successes | Evaluation tokens |
| --- | ---: | ---: |
| No skill | 80/100 | 40.30 million |
| Handwritten seed | 87/100 | 47.64 million |
| Trace2Skill-refined | 90/100 | 57.91 million |

The full no-skill-to-refined difference is ten percentage points. The incremental
refinement comparison is **87 to 90**, with eight gains, five losses, and a
95% scenario-bootstrap interval of **−4 to +10 points**. Refinement increased
evaluation tokens by 21.6% over the seed. [S06](05-sources.md#s06), [S07](05-sources.md#s07)

The Qwen comparison moved in the opposite direction: **88 to 85**, with two
gains, five losses, a **−8 to +2 point** interval, and 13.9% more evaluation
tokens. There is no Qwen no-skill control under that Trace2Skill setup. Both
optimizer and executor changed model relative to DeepSeek, so the difference
between rounds cannot be assigned to one role. [S08](05-sources.md#s08)

![AppWorld Trace2Skill results separated by model and available controls](figures/appworld-trace2skill.png)

Training and evaluation were task- and scenario-disjoint in the challenge rounds,
but the fixed evaluation set had already been inspected. The first train/dev
round's 67-to-64 test result remains historical because runtime defects confound
its interpretation. The study closed with the handwritten seed retained and
all learned candidates frozen. [S05](05-sources.md#s05)

Case analysis explains why the aggregate result is inconclusive. Sixteen
DeepSeek training failures and all seven Qwen failures had failing-original,
passing-corrected replay evidence. Those local repairs did not establish safe
transfer of the resulting instruction. Some gains depended on checker details;
some losses came from overgeneralized content, record-selection, or attachment
guidance. [S05](05-sources.md#s05)

### SkillX built usable libraries but did not clear the positive-pilot criterion

The paper reports AppWorld Avg@4 of 27.68 without memory and 35.12 using a
GLM-4.6-built library with Qwen3-32B. Its vanilla GLM-4.6 iteration scores are
62.35, 64.29, and 61.46. Those are paper-reported metrics under its protocol,
not our challenge-100 measurements or evidence that more iterations always help.
[SkillX Tables 1 and 3](https://arxiv.org/html/2604.04804v1)

Our local pilot scored 51/100 without skills, 52/100 with the initial library,
and 57/100 with its update. All paired intervals included zero. A subsequent
released-pipeline rerun used a fresh matched control and two epochs over the same
64 saved training trajectories, 40 of which succeeded:

| Rerun arm | Official successes | All non-answer checks passed | Evaluation tokens |
| --- | ---: | ---: | ---: |
| A: no skills | 46/100 | 85/100 | 47.89 million |
| B: epoch 1 | 40/100 | 87/100 | 40.22 million |
| C: epoch 2 | 49/100 | 88/100 | 34.19 million |

The primary B-minus-A comparison was **−6 points**, interval **−18 to +6**.
C-minus-B was **+9**, interval **−3 to +21**; C-minus-A was **+3**, interval
**−9 to +15**. None establishes a reliable improvement. The diagnostic
non-answer column is not a replacement for official task success.
[S09](05-sources.md#s09), [S10](05-sources.md#s10)

![SkillX official outcomes and the final-submission diagnostic](figures/appworld-skillx.png)

Final submission dominated the failure analysis. Across the rerun, 125 failures
missed only the completion answer, and 122 of those expected `answer=None`.
The nine-point C-over-B improvement came entirely from net answer-only flips.
The evidence therefore gives little support for improved underlying app execution
from the second epoch. The prompt already stated the completion contract, so this
was an execution/interface failure despite available instructions.
[S10](05-sources.md#s10)

The libraries grew from 84 to 151 accepted skills while retaining 38 plans.
Of 99 matched retrieval tasks, epoch 2 selected near-duplicate pairs at cosine
similarity at least 0.95 on 83 tasks; epoch 1 did so on none. Larger coverage
did not ensure a better selected context. Construction consumed 158.42 million
chat tokens over 4,316 calls, excluding separate embedding accounting. Evaluation
tokens decreased in the skill arms, but lower token counts did not directly imply
lower recorded dollar charges. [S10](05-sources.md#s10)

### Text-to-SQL supplied a smaller test of evidence selection and preservation

Two identical-harness baselines scored 45/77 and 46/77, with nine per-question
outcome changes even at temperature zero. Failure-selection treatments improved
the baseline substantially, but representative policies did not reliably beat
first-20. The working random-29 default scored 64/77; its seed was chosen after
observing the closed-corpus outcomes. [Q00](05-sources.md#q00), [Q01](05-sources.md#q01)

All-failures MapReduce scored 63/77 versus single-call M0's 64/77, with 2.81
times the reflection tokens. A candidate-preservation/selective-reducer
refinement fell to 55/77. In the historical-evidence comparison, no H0–H3 arm
beat the 71/77 incumbent: scores were 69, 66, 65, and 69. H3 lowered regressions
from H0's six to four, but also reduced recoveries from four to two and used
more reflection tokens. Prospective confirmation is still pending.
[Q02](05-sources.md#q02), [Q03](05-sources.md#q03), [Q04](05-sources.md#q04)

## Learnings

**Evaluation coverage defines the learning target.** SBS demonstrates the gap
between a structured numerical contract and actual prose. AppWorld demonstrates
both submission-only failures after other checks pass and official passes with
unresolved deliverable concerns. Preserve the official metric and audit the
specific gap; neither silently relabeling passes nor discarding answer checks
solves the problem.

**Local repair and general instruction are different claims.** Replay can verify
that a correction works on its source task. Transfer additionally needs the
instruction's preconditions, exceptions, postconditions, and counterexamples.
This applies both to a consolidated Trace2Skill document and a retrieved SkillX
entry.

**Attribution needs more than a read event.** A selected skill may not be opened;
an opened file may not be applied; several procedures may affect different steps
of one workflow. Evidence should connect an instruction to a particular decision
and outcome before assigning responsibility for the whole task.

**Preservation matters as much as recovery.** More evidence, more rules, another
epoch, or a sophisticated reducer can improve some cases and lose others.
Report paired transitions and protect previous successes before promoting an
artifact on its aggregate score.

**Cost is measured, not inferred from document size or call count.** Skill text
and accumulated context raised AppWorld Trace2Skill tokens with little change in
call count. SkillX reduced evaluation tokens but incurred a substantial build
cost; incomplete acquisition accounting remains explicit in SBS. Token counts,
provider charges, and end-to-end cost are separate quantities.

## Conclusions and open questions

The combined evidence supports a narrower, useful claim: agents can acquire
procedures that improve a well-defined checked task, and the procedure can be
stored outside model weights. Our experiments do not establish that automatic
skill refinement reliably improves broad workflow quality, that library growth
is monotonically beneficial, or that a verified local repair safely generalizes.

The next research questions concern independent checks of the actual deliverable,
lesson applicability, training-time submission interfaces, and preservation of
known-correct behavior. The SBS final narrative comparison remains unfinished;
AppWorld Trace2Skill is closed rather than awaiting another run. These are
different statuses and should remain separate when preparing future material.
The [learnings companion](04-learnings.md) gives concrete examples and testable
follow-up designs without scheduling new experiments.
