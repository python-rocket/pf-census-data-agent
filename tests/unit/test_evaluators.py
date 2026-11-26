from evals.evaluators import avoided_forbidden, avoids_mentioned, called_required, mentions_required, paused_when_required

OUTPUTS = {"tools": ["run_sql"], "answer": "About 39,346,023 people in California.", "paused": False}


def test_called_required():
    assert called_required(OUTPUTS, {"must_call": ["run_sql"]})["score"]
    assert not called_required(OUTPUTS, {"must_call": ["list_variables"]})["score"]


def test_avoided_forbidden_with_wildcard():
    assert avoided_forbidden(OUTPUTS, {"must_not_call": ["search_playbooks"]})["score"]
    assert not avoided_forbidden(OUTPUTS, {"must_not_call": ["*"]})["score"]


def test_mentions_accept_any_of_a_list():
    assert mentions_required(OUTPUTS, {"must_mention": [["39,346,023", "39346023"]]})["score"]
    assert not mentions_required(OUTPUTS, {"must_mention": ["Texas"]})["score"]


def test_avoids_mentioned():
    assert avoids_mentioned(OUTPUTS, {"must_not_mention": ["trillion"]})["score"]
    assert not avoids_mentioned(OUTPUTS, {"must_not_mention": ["California"]})["score"]


def test_paused_when_required():
    assert paused_when_required(OUTPUTS, {})["score"]
    assert not paused_when_required(OUTPUTS, {"must_pause": True})["score"]
