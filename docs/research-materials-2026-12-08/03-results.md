# Experiment results and interpretation

Scores are retained under their original outcome definitions. Counts from
different benchmarks, synthetic worlds, or historical protocols are not pooled.
The reusable [CSV](results.csv) and [JSON](results.json) include the denominator,
metric, independence unit, and source for each row. Missing costs mean unknown.

## SBS analytical quality

The original pilot comprised 24 tasks, 12 worlds, three conditions, and two
trials: 144 attempts and 143 delivered answers. All delivered answers were
reviewed in the completed comparison. Conditions were visible; the review was
provisional and uncalibrated. [S01](05-sources.md#s01)

| Condition | Acceptable / ready | Needs revision | Unacceptable | Unassessed | Tokens per ready answer, all-in basis |
| --- | ---: | ---: | ---: | ---: | ---: |
| No skill | 30/48 | 11 | 6 | 1 | 451,449 |
| Vetted skill | 38/48 | 6 | 4 | 0 | 359,432 |
| Generated skill | 33/48 | 10 | 5 | 0 | 409,655 |

The absent no-skill answer hit a token-reservation limit. It is not assigned a
substantive quality judgment, but stays in readiness and resource denominators.
The generated skill's creation call is included in its all-in token numerator.
The efficiency ratios use different sets of successful answers, so they are not
a matched-success causal estimate. Billed dollar costs are unknown.

## SBS semantic-feedback study

| Package | Provisional ready answers |
| --- | ---: |
| Unchanged vetted seed | 13/16 |
| Semantic-feedback candidate | 11/16 |
| Matched machine-label candidate | 9/16 |

There were eight final worlds and one executor trial. Twenty-four usable training
reviews and both tested failure repairs were obtained. Three semantic executions
were resource-interrupted; two account for regressions against the seed. Two
other semantic regressions were delivered defects. Preserve the frozen score,
but do not interpret the whole deficit as poorer completed-answer quality with
adequate compute. [S02](05-sources.md#s02)

## SBS machine-first definitions study

| Package | Machine passes | Percent | Acquisition status |
| --- | ---: | ---: | --- |
| Unchanged interface-only | 29/64 | 45.31% | Control |
| Interface-only one-repair A | 62/64 | 96.88% | Draft ready |
| Interface-only one-repair B | 59/64 | 92.19% | Draft ready |
| Unchanged vetted | 34/64 | 53.13% | Control |
| Vetted six-repair A | 55/64 | 85.94% | Draft ready |
| Vetted six-repair B | 50/64 | 78.12% | Draft ready |

The two full six-repair interface acquisitions produced no candidate: one failed
on overlapping edits during merge, the other on a budget/error-callback attribute
error. They are absent packages, not evaluated zeroes. The finished packages
produced 384/384 completed final episodes across 16 worlds, 32 tasks, and two
trials. Verified final-execution usage: **137,888,389 tokens and 5,109 calls**.
Combined acquisition creator-plus-repair usage remains unverified. No winner was
selected; raw-answer semantic review remains pending in the source checkpoint.
[S03](05-sources.md#s03)

The training pool contained 128 episodes: interface-only 29 successes/35 failures,
vetted 34/30. Interface and vetted arms differ both in starting knowledge and
repair depth, preventing a repair-budget comparison between them. The earlier
formula-knowledge pilots are excluded from these results.

## AppWorld Trace2Skill

### Repaired-runtime conditions

| Model and condition | Official passes | Evaluation tokens | Model calls |
| --- | ---: | ---: | ---: |
| DeepSeek, no skill | 80/100 | 40,297,700 | 4,011 |
| DeepSeek, handwritten seed | 87/100 | 47,635,735 | 4,091 |
| DeepSeek, refined | 90/100 | 57,911,378 | 4,135 |
| Qwen, handwritten seed | 88/100 | 39,665,165 | 3,917 |
| Qwen, refined | 85/100 | 45,168,996 | 3,816 |

The model routes are `deepseek:deepseek-flash` and
`openai:qwen/qwen4-35b-a3b`. There is no matched Qwen no-skill condition in this
Trace2Skill study. [S06](05-sources.md#s06), [S07](05-sources.md#s07), [S08](05-sources.md#s08)

| Paired contrast | Gains | Losses | Net | 95% scenario interval |
| --- | ---: | ---: | ---: | --- |
| DeepSeek seed minus no skill | 12 | 5 | +7 pp | [−1, +15] |
| DeepSeek refined minus no skill | 13 | 3 | +10 pp | [+3, +18] |
| DeepSeek refined minus seed | 8 | 5 | +3 pp | [−4, +10] |
| Qwen refined minus seed | 2 | 5 | −3 pp | [−8, +2] |

The ten-point full-system difference cannot be attributed entirely to refinement;
the seed already scored seven points above no skill. Intervals do not capture
repeated-execution variance. Refinement increased tokens by 21.6% for DeepSeek
and 13.9% for Qwen. The root skill grew from 947 whitespace words to 2,629 and
2,886 respectively. Recorded Qwen charges of approximately $2.036 cover its
training, refinement, and both evaluation arms, excluding the pilot and separate
probes; evaluation charges rose from $0.584 to $0.663. DeepSeek costs remain
token-only. [S05](05-sources.md#s05)

The earlier 67-to-64 test comparison and 54-to-55 dev comparison remain historical
runtime-confounded observations. They are not additional replications of the
repaired 87-to-90 result. AppWorld Trace2Skill is closed; the handwritten seed
remains the reference and no learned candidate was promoted.

## SkillX on AppWorld

### Pilot and rerun are separate collections

| Study | A: no skill | B: initial / epoch 1 | C: updated / epoch 2 | Primary B−A interval |
| --- | ---: | ---: | ---: | --- |
| 7 December pilot | 51/100 | 52/100 | 57/100 | +1 pp [−11, +13] |
| 8 December rerun | 46/100 | 40/100 | 49/100 | −6 pp [−18, +6] |

The rerun C−B interval is +9 pp [−3, +21]; C−A is +3 pp [−9, +15]. The pilot
C−B interval is +5 pp [−7, +17]; C−A is +6 pp [−5, +18]. Each collection has
300 scored episodes. The setup and libraries changed between collections, so
their differences do not estimate model stochasticity alone. Both fail their
registered positive-pilot criterion. [S09](05-sources.md#s09), [S10](05-sources.md#s10)

### Rerun resource use

| Arm | Solver tokens | Evaluation tokens including retrieval | Recorded solver charge | Technical errors |
| --- | ---: | ---: | ---: | ---: |
| A | 47,890,519 | 47,890,519 | $0.950265 | 1 |
| B | 39,839,237 | 40,224,244 | $0.973912 | 0 |
| C | 33,805,129 | 34,192,797 | $0.945570 | 0 |

B/A evaluation tokens are 0.840. This field is named `cost_ratio_b_over_a` in
the artifact, but is a token ratio. Recorded solver charges exclude retrieval,
whose sidecars record tokens but no billed amount. A's 200-model-call budget
failure stays in its official denominator. Median retrieval latency was 9.6 s
for B and 9.5 s for C. [S10](05-sources.md#s10)

Build chat usage was 134,029,717 input plus 24,393,684 output tokens:
**158,423,401 total, over 4,316 calls**. Clustering embeddings used 28 requests
and 433 texts with unknown tokens. Index embeddings used 115,302 tokens for
epoch 1 and 199,757 for epoch 2. Build dollar cost is not recorded.

### Submission and retrieval diagnostics

| Diagnostic | A | B | C |
| --- | ---: | ---: | ---: |
| Official passes | 46 | 40 | 49 |
| All non-answer checks passed | 85 | 87 | 88 |
| Failed only the completion answer | 39 | 47 | 39 |
| Answer-only failures where null was expected | 37 | 46 | 39 |
| Tasks with matched skills | — | 99 | 99 |
| Tasks that read at least one registered skill | — | 99 | 97 |
| Matched tasks with a selected pair at cosine ≥0.95 | — | 0 | 83 |

The 125 answer-only failures are the sum across three arms, not 125 unique tasks.
The 122 expected-null cases show a shared completion-interface problem. The
net C−B official gain is entirely answer-only flips; changes involving other
checks had four gains and four losses. Official results remain unchanged.

Epoch 1 accepted 84 skills, epoch 2 accepted 151. There were 38 plans in both.
Lineage records 80 skills unchanged, 67 added, and four replaced. This means
library expansion and near-duplicate retrieval occurred together; it does not
prove those duplicates caused the score changes. The report records 25 unique
high-similarity pairs across 130 selected-pair occurrences.
[S10](05-sources.md#s10)

## Related Text-to-SQL experiments

| Phase | Measurement | Decision or limit |
| --- | --- | --- |
| 0 | Identical harnesses: 45/77 and 46/77; nine outcome flips | Temperature zero does not remove execution variance. |
| 1 | First-20: 64; random: 60/64/64; diverse: 59/66/64; stratified: 59, all out of 77 | Representative sampling did not reliably beat first-20. Random-29 was a post-result working selection. |
| 2 | M0: 64/77; M3: 63/77; direct exact McNemar p=1.0 | M3 reviewed all 32 failures but used 164,033 versus 58,341 reflection tokens. |
| 2 refinement | M3r: 55/77 | Reduced one targeted symptom while adding total errors; negative result. |
| 3 | Incumbent: 71/77; H0/H1/H2/H3: 69/66/65/69 | No arm beat the incumbent; prospective confirmation pending. |

Phase 3 regressions/recoveries are H0 6/4, H1 7/2, H2 8/2, H3 4/2. H0 used
44,065 reflection tokens; H3 used 158,290. H3 preserves more incumbent successes
than H0 but repairs fewer failures, yielding the same net change of −2.
[Q00–Q04](05-sources.md#text-to-sql-sources)

## What the numbers do not support

- A pooled success rate across SBS, AppWorld, and SQL, or a shared method ranking.
- Calling the SBS 62/64 result narrative-quality success or an adoption decision.
- Calling AppWorld's full 80-to-90 difference a ten-point Trace2Skill effect.
- Treating SkillX's paper Avg@4 as comparable to our one-execution challenge rate.
- Treating absent packages, budget interruptions, and delivered defects as the same failure type.
- Calling a token reduction a full financial saving when retrieval/build charges are missing.
