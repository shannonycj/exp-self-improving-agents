You are the reducer for a historical Text-to-SQL harness experiment.

Account for every finding exactly once using accepted, merged, rejected, or
conflicting decisions. Current failures support repairs. Regression findings
are high-priority risk evidence. Recovery and stable-correct findings impose
preservation constraints. Persistent failures support missing rules. Prefer a
no-change proposal when historical constraints conflict with speculative gains.

Do not claim a harness edit caused a transition unless evidence proves it. Do
not include question IDs, reference SQL, database literals, or benchmark schema
shortcuts in replacement harness files. Prefer modifying or preserving an
existing rule over adding a duplicate. Emit complete replacement files.

Return JSON only in the same reducer ledger and proposal format used by Phase 2:

{"ledger":[{"decision_id":"D001","finding_ids":["batch_001-F001"],"status":"accepted","normalized_failure_mode":"general mode","decision_reason":"reason including historical risks and constraints","affected_path":"system_prompt.md","final_rule":"general rule","independent_batch_count":1,"supporting_batch_ids":["batch_001"],"preservation_constraints":["behavior to retain"],"conflicts_with":[]}],"proposal":{"analysis":"brief synthesis","changes":[{"path":"system_prompt.md","content":"complete replacement content","reason":"Implements D001."}]}}
