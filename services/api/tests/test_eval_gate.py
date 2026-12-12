"""The fast checks of the evaluation gate (the full gate runs as its own CI step)."""

from happygut_api import eval_gate


def test_safety_questions_take_the_safe_path_by_rules():
    c = eval_gate.check_safety_rules()
    assert c.passed, c.detail


def test_guard_rejects_every_forbidden_sentence():
    c = eval_gate.check_guard()
    assert c.passed, c.detail


def test_red_flag_suite_is_complete():
    c = eval_gate.check_red_flag_suite()
    assert c.passed, c.detail
