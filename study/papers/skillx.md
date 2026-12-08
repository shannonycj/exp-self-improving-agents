# SkillX — Automatically Constructing Skill Knowledge Bases for Agents

- **Source:** Wang et al. (2026), [arXiv v1](https://arxiv.org/html/2604.04804v1). Section references below follow this version.
- **Chapter:** [Harness improvement](../textbook.md#2-harness-improvement).
- **Progress:** Two reading passes complete. Closed-book review pending.
- **Placement:** L3 (our classification). The skill library is mutable **H**. The exploration stage also synthesizes tasks for acquisition. **Imp** remains the prescribed acquisition, refinement, and expansion procedure.

## Reconstruct the mechanism

| Skill type | Scope | What to remember |
| --- | --- | --- |
| Planning | Whole task | Compress a successful run into a reusable sequence of high-level steps. |
| Functional | Reusable subtask | Capture a procedure that coordinates actions or tools to accomplish a particular goal. |
| Atomic | One tool | Augment the tool schema with practical invocation patterns, parameters, and pitfalls. |

**Build loop (§3).** Roll out GLM-4.6 on training tasks → extract skills → merge and filter candidates → update the library → use it on fresh training rollouts. Expansion uses seed experience to target gaps in tool coverage, synthesizes tasks from exploration, and reruns acquisition and refinement.

**Inference (§4).** Retrieve planning skills from the task → rewrite a task-specific pseudo-plan → use its steps to retrieve functional and atomic candidates → deduplicate → LLM-filter for applicability → inject the selected skills into the execution prompt. The pseudo-plan serves as a retrieval query.

## Pass 2 — Method and experiments

### 1. Follow one rollout through extraction (§§3.1–3.2)

![Training tasks feed GLM-4.6 rollouts, then extraction and refinement produce a skill library that downstream agents reuse. Guided exploration feeds back into acquisition.](figures/skillx-acquisition.svg)

*Simplified reconstruction of the paper’s Figure 2, from the SkillX chat.*

Treat an execution trace as the record of a run. A successful trajectory is a trace whose task-level outcome passes the benchmark. GLM-4.6 samples four independent attempts per training task. Figure 2 shows the transformation of a trajectory. The four attempts give the extractor more chances to see a successful solution and more evidence about how the tools behave.

For a successful run, the extractor compresses the whole trajectory into a planning skill, removing incidental backtracking. It uses that plan and its source trajectory to extract one functional procedure for each applicable subtask. An atomic skill zooms in on a single tool and captures arguments, constraints, and pitfalls. A run can succeed overall and still contain failed calls worth learning from. Functional and atomic skills share a record format with a name, usage documentation, and a tool invocation pattern.

The paper explicitly requires success for planning and gives less detail on the atomic gate. In the released pipeline, the reward filter runs **before all direct extraction**, including atomic extraction. A task whose four attempts all fail contributes no direct skills that round. The full trace pool is available to enabled expansion, so failed runs can still inform where to explore. The code also offers two plan strategies, taking the shortest successful trace per task or extracting and merging plans from successful attempts. [Released extraction pipeline](https://github.com/zjunlp/SkillX/blob/main/pipeline.py)

### 2. Follow one library update (§§3.3–3.4, App. A.3 and C)

1. **Collect evidence.** The paper's loop uses the current library to run training tasks again. The resulting behavior can expose gaps or show a cleaner way to use a tool. The released generic pipeline takes a trace pool that it can reuse across epochs and augment through expansion.
2. **Merge.** Group semantically similar candidates. Appendix A.3 reports DBSCAN with a cosine similarity threshold of 0.9 and at most 15 skills retained per cluster. The merge step combines useful variants and can split a complicated result into reusable pieces.
3. **Filter and integrate.** General checks screen for portability and composability. Schema checks screen for invented tools or incompatible arguments. The library then adds, modifies, or keeps skills. Appendix C gives the prompts. The paper leaves room for model judgment on complexity and specialization, and describes library-level evaluation without a behavioral acceptance test for each edit.
4. **Expand coverage.** Seed traces reveal tools that were rarely used or frequently failed. Guided exploration targets those gaps, synthesizes new tasks from what it finds, and feeds the resulting data into acquisition. The reported setup budgets one exploration rollout per training task. In the released pipeline, enabled expansion runs after each non-final epoch. [Released expansion schedule](https://github.com/zjunlp/SkillX/blob/main/pipeline.py)

The L3 distinction shows up at step 3. Skills can change how the agent behaves in the next rollout. The procedure that decides how to extract, merge, filter, and incorporate skills stays fixed.

### 3. Follow one new task through retrieval (§4, App. A.3)

```mermaid
flowchart TD
    task["New task"] --> plan["1. Retrieve planning skills"]
    plan --> rewrite["Rewrite a task-specific pseudo-plan"]
    rewrite --> search["2. Search functional and atomic skills for each step"]
    search --> select["Pool, deduplicate, and select skills"]
    select --> agent["Inject selected skills into the execution prompt"]
```

*Two-stage retrieval. Only the selected skills enter the execution prompt.*

The first search uses the task to find plans for similar tasks. The model rewrites those plans into a pseudo-plan for the current task. The second search uses **each pseudo-plan step** to find lower-level skills. The system pools and deduplicates the candidates, then asks the model to select applicable skills for the agent's execution prompt. The pseudo-plan stays in the retrieval pipeline, where speculative steps serve as search queries. The agent can decide how to use the injected guidance during execution.

Appendix A.3 reports a FAISS/HNSW search over 100 initial candidates, a cosine floor of 0.45 and a maximum gap of 0.08 from the top score, near-duplicate removal above 0.95 similarity, and up to eight results after diversity reranking with an MMR weight of 0.75. Treat these as the paper's reported settings. The appendix leaves their stage-by-stage assignment unclear. Section 4 describes one logical per-step search over the two lower-level skill types.

### 4. Read the experiments as tests of specific claims (§§5–6)

```mermaid
flowchart TD
    glm["GLM-4.6 extracts skills"] --> kb["AppWorld skill library"]
    kb --> qwen["Qwen3-32B on AppWorld"]
    kb --> kimi["Kimi K2 on AppWorld"]
```

*Cross-model transfer in Table 1. The extraction model changes relative to the inference model, while the benchmark environment stays the same.*

```mermaid
flowchart TD
    shared["Reusable planning pattern"] --> a["Bind steps to tools in environment A"]
    shared --> b["Bind steps to tools in environment B"]
    a --> runa["Execute with A's tool schemas"]
    b --> runb["Execute with B's tool schemas"]
```

*Cross-environment transfer as a design illustration. A reusable plan may carry over, while tool-level guidance must match the target environment. Table 1’s cross-model comparisons do not establish direct library transfer between benchmarks.*

| Claim | Where to look | What the comparison tells us |
| --- | --- | --- |
| Skills transfer between models | Table 1 | A GLM-4.6-built library improves Qwen3-32B AppWorld Avg@4 by 7.44 percentage points over No Memory. |
| Refinement and expansion can help | Figure 3 and Table 3 | Compare iterations within vanilla and expanded runs. Gains depend on the round and metric. |
| Up-front injection is better than search during execution | §§4–6 | This remains open. A controlled comparison would use the same library and match the context budget. |

Library construction is offline. BFCL-v3 uses a 50/150 train/test split, AppWorld uses 90 training instances and Test Normal, and **τ²-Bench** uses domain-specific splits. Avg@4 measures average success across four independent evaluation runs. Pass@4 measures how often at least one run succeeds. Those evaluation repeats are separate from the four training attempts used for acquisition. Section 3.3 describes stopping when test performance plateaus, which raises a model-selection question even though test traces are separate from extraction.

## Questions from the second pass

| Question | Working answer and source |
| --- | --- |
| Is an atomic execution trace a different collection from a successful planning trajectory? | The same trace can support both. Planning compresses the whole successful run. Atomic extraction focuses on one tool and can learn from failed calls inside that run. The released pipeline applies a success filter before both. |
| Why does the figure show one trajectory if GLM-4.6 runs four attempts? Do we need labels? What if all four fail? | The figure illustrates extraction from one trajectory. The implementation samples four and uses a benchmark reward for filtering. In the released pipeline, four failures mean no direct extraction for that task in the round. The trace pool can still inform enabled expansion. |
| What triggers refinement, and does it use new traces? | Each acquisition round rolls out again on training tasks with the current library. Newly extracted candidates feed the update. The paper reports up to three rounds and describes stopping when test performance plateaus. The role of a separate validation set for stopping is unclear. §§3.3, 5.1 |
| Who picks the operators, and what counts as overly complex or specialized? | The pipeline prescribes merge and filter, then add, modify, or keep. Similarity clustering supplies merge candidates. A complex merge can be decomposed. General filters screen for portability and composability. Tool-specific filters check tool names and argument schemas. The paper gives examples of unsuitable skills and leaves the exact complexity cutoff and decision rubric open. §3.3, App. A.3 |
| Are functional and atomic retrieval separate? Does Appendix A.3 apply to both retrieval stages? | §4 describes one logical per-step retrieval operation for both lower-level types. The physical index layout is unspecified. Appendix A.3 describes the general FAISS retrieval settings, including the 0.45 cosine floor and up to eight returned skills. Stage-specific settings or confirmation that all settings apply identically are absent. |
| Why inject skills up front instead of letting a ReAct agent fetch them? | The reported setup uses pre-execution selection and prompt injection. Skill-type ablations and baseline comparisons evaluate parts of that setup. The paper gives no controlled comparison against agent-driven retrieval during execution with the same library. §§4–6 |
| Is this train/test or test-time improvement? When does expansion run? | The reported protocol constructs the library from training tasks and evaluates it on separate test tasks. For example, BFCL-v3 uses 50 training and 150 test instances. Expansion is a construction-stage procedure guided by seed rollouts, with one exploration rollout per training task in the reported setup. The paper specifies no online trigger. §§3.4, 5.1, 6.2, App. A.3 |

## Evidence to remember

- **Table 1:** On AppWorld, Qwen3-32B rises from 27.68 to 35.12 Avg@4 with GLM-4.6-extracted skills, a gain of 7.44 percentage points. This is evidence for cross-model reuse of the library.
- **Table 3:** GLM-4.6 AppWorld Avg@4 goes 62.35 → 64.29 → 61.46 across vanilla rounds. Additional rounds can hurt on this metric. The expansion condition reaches 64.88 at rounds two and three.
- **Experimental question:** If test-set performance guides the choice of refinement round, what would change with a dedicated validation split and one final test evaluation?

## Journal club discussion

Which part of SkillX matters most for a four-tool Text-to-SQL harness? A concrete first comparison would hold the model, tools, and benchmark split fixed and compare the existing harness against one augmented with a small set of functional SQL skills extracted from training traces. Measure execution accuracy and total inference cost. With a useful library in hand, compare up-front retrieval against agent-driven retrieval using that same library and a matched context budget.

## Closed-book review

1. Sketch both loops in 60 seconds. What does the pseudo-plan do and what enters the execution prompt?
2. Give one example at each skill level for a Text-to-SQL task. Which level explicitly needs a successful full trajectory?
3. What can happen after four failed rollout attempts? Which part of your answer is an inference?
4. Why is SkillX L3? Name one concrete change that would make Imp itself mutable.
5. Recall one numerical result. What does it tell you, and what question about retrieval or iteration does it leave open?

<details>
<summary>Answer cues</summary>

1. Build from training experience and reinvest the library in another rollout round. At inference, the pseudo-plan steers retrieval. The executor gets selected lower-level skills.
2. Planning: inspect the schema, draft SQL, and verify results. Functional: reconcile join grain before aggregating. Atomic: recall what the read-only SQL execution tool accepts. Planning explicitly starts from successful full trajectories.
3. No successful trajectory is available for plan extraction. The released pipeline also excludes those runs from direct lower-level extraction, and the trace pool can still inform enabled expansion.
4. The library changes and the updater stays fixed. An L4 candidate would autonomously revise, validate, and adopt its own extraction or acceptance procedure for later rounds.
5. For example, 27.68 → 35.12 Avg@4 on AppWorld shows cross-model reuse in the reported setup. It does not isolate pre-execution versus agent-driven retrieval.

</details>

| Review | Suggested date | Recall gaps |
| --- | --- | --- |
| First closed-book check | 2026-12-05 | Pending |
| Next day | 2026-12-06 | Pending |
| One week | 2026-12-12 | Pending |
| One month | 2027-01-05 | Pending |
