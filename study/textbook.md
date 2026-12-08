# Recursive self-improvement of agents

## 1. Foundations

Use Alibaba's [The Path to Recursive Self-Improving Agents](https://self-improving-agent.com/) as the organizing survey. Describe each system using two axes: what persistently changes, and how much autonomy the system has over those changes.

| Component | What can change |
| --- | --- |
| M | Foundation model parameters |
| H | Harness artifacts such as prompts, tools, skills, memory, and workflows |
| D | Data production, validation, selection, or curriculum |
| T | Training procedure, supervision, or optimization |
| Imp | Procedure that diagnoses, proposes, evaluates, and integrates changes |

| Level | Capability |
| --- | --- |
| L1 | Humans carry out improvement. |
| L2 | The system assists with proposals or diagnosis. Humans validate and apply substantive changes. |
| L3 | The system proposes, applies, and validates changes to operational components under a fixed or externally maintained improvement procedure. |
| L4 | The system also revises its own improvement procedure within a bounded domain. |
| L5 | The recursive improvement capability transfers across broad and evolving domains. |

For each case, trace one update from evidence to persistent state. Ask whether that update can change how subsequent updates are diagnosed, proposed, evaluated, or integrated.

## 2. Harness improvement

**First case: [SkillX](papers/skillx.md).** Skills are persistent harness state. Training rollouts with the current library generate experience for the next library version. The same procedure governs extraction, refinement, and expansion each round. This is our worked L3 case.

Next comparisons to develop: skill-library updates versus prompt updates, and pre-execution retrieval versus agent-driven retrieval during execution. The repo's Text-to-SQL experiments provide a local comparison for prompt and tool-description updates.

## 3. Model, data, and trainer improvement

Planned. Follow the feedback from a run to a durable change in weights, the data pipeline, or the training procedure. Identify how evaluation data are protected when training tasks are generated adaptively.

## 4. Cross-component co-improvement

Planned. Trace how changes in one component alter the feedback another component receives. Look for ablations that distinguish the effect of the joint loop from the effect of each update alone.

## 5. Bounded recursive self-improvement

Planned. Identify the mutable part of Imp, how a new improver is validated, and which tasks or environments bound the recursion.

## 6. Toward general recursive self-improvement

Planned. Distinguish transfer of a learned artifact from transfer of the ability to keep improving. Ask how an experiment could demonstrate sustained improvement after a change in domain.

The six chapters double as the pilot session sequence. Revisit the later readings after session three based on the comparison questions that emerge.
