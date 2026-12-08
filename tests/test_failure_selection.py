import copy

import pytest

from failure_selection import SELECTION_POLICIES, select_failures


def make_traces(count=12):
    traces = []
    questions = (
        "How many accounts are there?",
        "Which district has the highest income?",
        "List loans after 1996",
        "Is the average balance higher than the amount?",
    )
    sql = (
        "SELECT COUNT(*) FROM account",
        "SELECT district_id FROM district ORDER BY income DESC LIMIT 1",
        "SELECT DISTINCT loan_id FROM loan WHERE date > 1996",
        "SELECT AVG(balance) > AVG(amount) FROM trans",
    )
    for index in range(count):
        traces.append(
            {
                "question_id": index + 1,
                "question": questions[index % len(questions)],
                "predicted_sql": sql[index % len(sql)],
                "reference_sql": f"REFERENCE {index}",
                "evaluation": {
                    "correct": index in {3, 9},
                    "reason": (
                        "result_match" if index in {3, 9} else "result_mismatch"
                    ),
                },
                "tool_calls": [
                    {"tool": "list_tables"},
                    {"tool": "execute_sql"},
                ],
            }
        )
    return traces


@pytest.mark.parametrize("policy", SELECTION_POLICIES)
def test_selection_is_deterministic(policy):
    traces = make_traces()

    first = select_failures(traces, policy, sample_size=6, seed=17)
    second = select_failures(traces, policy, sample_size=6, seed=17)

    assert first.record == second.record
    assert [trace["question_id"] for trace in first.traces] == first.record[
        "selected_question_ids"
    ]
    assert first.record["selected_count"] == 6


def test_random_seed_changes_selection():
    traces = make_traces(30)

    first = select_failures(traces, "random", sample_size=5, seed=1)
    second = select_failures(traces, "random", sample_size=5, seed=2)

    assert first.record["selected_question_ids"] != second.record[
        "selected_question_ids"
    ]


@pytest.mark.parametrize("policy", SELECTION_POLICIES)
def test_selection_returns_all_when_fewer_than_requested(policy):
    traces = make_traces(5)

    result = select_failures(traces, policy, sample_size=20, seed=3)

    assert result.record["failure_count"] == 4
    assert result.record["selected_count"] == 4
    assert set(result.record["selected_question_ids"]) == {1, 2, 3, 5}


def test_selection_rejects_duplicate_ids_and_invalid_bounds():
    traces = make_traces()
    traces[1]["question_id"] = traces[0]["question_id"]

    with pytest.raises(ValueError, match="duplicate question IDs"):
        select_failures(traces, "first")
    with pytest.raises(ValueError, match="positive"):
        select_failures(make_traces(), "first", sample_size=0)


def test_selection_does_not_depend_on_reference_sql():
    traces = make_traces(30)
    changed = copy.deepcopy(traces)
    for trace in changed:
        trace["reference_sql"] = "COMPLETELY DIFFERENT"

    for policy in SELECTION_POLICIES:
        before = select_failures(traces, policy, sample_size=7, seed=9)
        after = select_failures(changed, policy, sample_size=7, seed=9)
        assert before.record == after.record


def test_stratified_handles_sparse_strata():
    traces = make_traces(8)
    traces[0]["evaluation"]["reason"] = "predicted_sql_error"
    traces[0]["predicted_sql"] = None

    result = select_failures(traces, "stratified", sample_size=4, seed=4)

    assert result.record["selected_count"] == 4
    assert result.record["population_stratum_counts"][
        "reason:predicted_sql_error"
    ] == 1
