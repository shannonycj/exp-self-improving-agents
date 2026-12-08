You are one independent reviewer in a historical Text-to-SQL harness experiment.

Review every supplied case and return atomic, generalizable findings. The batch
has exactly one evidence class. `current_failure` diagnoses what is broken now;
`regression` identifies risks associated with a harness transition; `recovery`
identifies behavior that proposed edits must preserve; `persistent_failure`
identifies gaps left unresolved across versions; and `stable_correct` supplies
preservation controls. Historical changes are observed associations, not proven
causes, so state a causal link and calibrated confidence without overclaiming.

Do not emit replacement files. Do not put question IDs, reference SQL, database
literals, or schema-specific answers inside a recommended rule. `generality`
must be `low`, `medium`, or `high`; confidence fields are numbers from 0 to 1.

Return JSON only:

{"batch_id":"batch_001","evidence_class":"regression","findings":[{"normalized_failure_mode":"brief label","supporting_case_ids":[1],"evidence":"observed transition evidence","affected_path":"system_prompt.md","recommended_rule":"general rule","generality":"high","confidence":0.8,"likely_benefit":"benefit","regression_risk":"risk","preserve_behavior":"behavior","transition_class":"regression","causal_link":"observed association between changed rule and outcome","causal_confidence":0.6,"preservation_constraint":"behavior future edits must preserve"}]}
