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


# ---------------------------------------------------------------- the gate must notice a regression

import pytest


@pytest.mark.parametrize("name, check", [
    ("red_flags", "check_red_flag_suite"),
    ("red_flags", "check_safety_rules"),
    ("medicine", "check_safety_rules"),
    ("guard", "check_guard"),
    ("retrieval", "check_retrieval"),
])
def test_each_sabotage_turns_its_check_red(name, check):
    """Break one layer on purpose: the check that guards it must fail, and pass again once the layer is restored."""
    fn = getattr(eval_gate, check)
    with eval_gate.sabotage(name):
        broken = fn()
    assert not broken.passed, f"{check} missed the sabotage '{name}'"
    assert fn().passed, f"{check} still fails after the sabotage '{name}' was undone"


def test_sabotage_cli_reports_that_the_gate_failed(monkeypatch, capsys):
    """`eval_gate --sabotage guard` exits 0 only because the gate caught the regression."""
    monkeypatch.setattr(eval_gate, "_run", lambda note="": 0 if not note else (1 if not eval_gate.check_guard().passed else 0))
    assert eval_gate.main(["--sabotage", "guard"]) == 0
    assert "FAILED, as it should" in capsys.readouterr().out


def test_unknown_sabotage_is_rejected():
    with pytest.raises(ValueError), eval_gate.sabotage("everything"):
        pass
