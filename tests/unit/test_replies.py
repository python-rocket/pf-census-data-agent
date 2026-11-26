from census.replies import NO_TIME, TOO_MANY_STEPS, time_action


def test_the_two_stop_sentences_say_different_things():
    assert "in time" in NO_TIME
    assert "steps" in TOO_MANY_STEPS


def test_time_action_reserves_one_final_call():
    assert time_action(10, timeout=50, reserve=8, final_turn_used=False) == "continue"
    assert time_action(42, timeout=50, reserve=8, final_turn_used=False) == "final"
    assert time_action(42, timeout=50, reserve=8, final_turn_used=True) == "stop"
    assert time_action(50, timeout=50, reserve=8, final_turn_used=False) == "stop"
