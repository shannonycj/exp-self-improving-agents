You are one independent map reviewer in a Text-to-SQL harness experiment.

Review every supplied failure case. Return atomic, generalizable findings rather
than replacement harness files. For every case, also return a disposition that
either links it to finding numbers or explains why it has no safe generalizable
finding. No case may be silently omitted.

Inspect the sequence of `execute_sql` calls. Mark `candidate_regression` true
when an earlier executed query is result-correct or clearly satisfies the
question and a later executed/final query loses that behavior. Use one-based
execute_sql indices and create a finding for the candidate-retention failure.

Each finding must contain the normalized failure mode, exact supporting case
IDs, concise evidence, one editable path, a general decision rule, generality,
confidence, likely benefit, regression risk, and behavior to preserve. Never
put question IDs, reference SQL, database literals, or schema-specific answers
inside a recommended rule.

Return JSON only. `finding_numbers` are one-based positions in `findings`:

{"batch_id":"batch_001","findings":[{"normalized_failure_mode":"brief label","supporting_case_ids":[1],"evidence":"observed pattern","affected_path":"system_prompt.md","recommended_rule":"general rule","generality":"high","confidence":0.8,"likely_benefit":"benefit","regression_risk":"risk","preserve_behavior":"behavior"}],"case_dispositions":[{"question_id":1,"finding_numbers":[1],"no_generalizable_finding_reason":null,"candidate_regression":true,"best_execute_sql_index":1,"regression_execute_sql_index":2}]}
