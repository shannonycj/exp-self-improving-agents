import phase3


def cases(count, evidence_class):
    return [
        {"question_id": index, "transition_class": evidence_class}
        for index in range(1, count + 1)
    ]


def test_historical_classes_get_dedicated_deterministic_batches():
    populations = {
        "current_failure": cases(9, "current_failure"),
        "regression": cases(2, "regression"),
        "recovery": cases(8, "recovery"),
        "persistent_failure": cases(4, "persistent_failure"),
        "stable_correct": cases(8, "stable_correct"),
    }

    _, records = phase3.build_evidence_batches("h3", populations)

    assert [record["evidence_class"] for record in records] == [
        "current_failure",
        "current_failure",
        "regression",
        "recovery",
        "persistent_failure",
        "stable_correct",
    ]
    assert all(len(record["question_ids"]) <= 8 for record in records)


def test_h0_to_h3_only_add_evidence_classes():
    assert phase3.TREATMENTS["h0"] == ["current_failure"]
    assert phase3.TREATMENTS["h1"] == ["current_failure", "regression"]
    assert phase3.TREATMENTS["h2"][-1] == "recovery"
    assert phase3.TREATMENTS["h3"][-2:] == [
        "persistent_failure",
        "stable_correct",
    ]
