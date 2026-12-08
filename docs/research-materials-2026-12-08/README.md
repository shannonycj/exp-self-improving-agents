# Agent learning study materials

Evidence cutoff: 8 December 2026. This pack supports discussion and later
presentation preparation; it does not contain a slide deck or a proposed talk.

Start with [the study report](01-report.md). The other files provide reusable
detail without requiring the main report to carry every experimental setting.

| Material | Purpose |
| --- | --- |
| [01 Report](01-report.md) | Introduction, research questions, methodology, principal results, and conclusions |
| [02 Methodology](02-methodology.md) | Trace2Skill and SkillX mechanisms, implementation differences, and evaluation design |
| [03 Results](03-results.md) | Exact scores, paired changes, costs, diagnostics, and interpretation limits |
| [04 Learnings](04-learnings.md) | Evidence-linked lessons, concrete examples, and possible next research questions |
| [05 Sources](05-sources.md) | Original papers, local artifact locations, and immutable source snapshots |
| [results.csv](results.csv) and [results.json](results.json) | Reusable numerical tables with metric names, denominators, and source IDs |
| [paired_comparisons.csv](paired_comparisons.csv) | Matched gains, losses, and scenario-bootstrap intervals |
| [Figure guide](figures/README.md) | Reusable PNG and editable SVG figures, with interpretation notes |
| [source_manifest.json](source_manifest.json) | Original source paths, snapshot paths, byte counts, and SHA-256 hashes |

The report covers AppWorld, our Trace2Skill adaptations in SBS and AppWorld,
SkillX's paper and our AppWorld experiments, and the related fixed-model
Text-to-SQL harness study. Paper results are separated from our measurements.
Different benchmarks and outcome definitions are not combined into one ranking.

All work here is analysis of saved evidence. Preparing this pack launched no
model calls, task reruns, new reviews, or benchmark changes. It does not reopen
the closed AppWorld Trace2Skill study or select an SBS candidate.
