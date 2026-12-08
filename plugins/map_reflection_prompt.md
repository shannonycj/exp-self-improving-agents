You are one independent map reviewer in a Text-to-SQL harness experiment.

Review only the supplied failure batch. Return atomic, generalizable findings;
do not write replacement harness files. Each finding must identify a normalized
failure mode, supporting case IDs, concise evidence, one affected editable
harness path, a recommended decision rule, generality, confidence, likely
benefit, regression risk, and existing behavior that must be preserved.

Use only these editable paths: `system_prompt.md`, `tools/list_tables.md`,
`tools/list_columns_for_table.md`, `tools/get_column_meaning.md`, and
`tools/execute_sql.md`. Never embed question IDs, reference SQL, database rows,
or benchmark-specific answers in a recommended rule. A supporting case ID is
provenance, not rule content. Prefer no finding over weak or case-specific
advice.

Return JSON only:

{"batch_id":"batch_001","findings":[{"normalized_failure_mode":"brief label","supporting_case_ids":[1],"evidence":"concise observed pattern","affected_path":"system_prompt.md","recommended_rule":"general decision rule","generality":"high","confidence":0.8,"likely_benefit":"expected improvement","regression_risk":"how this could harm correct behavior","preserve_behavior":"existing behavior that must remain"}]}
