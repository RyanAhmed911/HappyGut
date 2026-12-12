"""The diary-mistakes evaluation: each condition switches on only its own mistake; reports and charts render."""

from __future__ import annotations

from dataclasses import fields

from happygut_engine.simulate import SimConfig

from happygut_api.charts import curve_svg, mistakes_svg
from happygut_api.evaluate import HARD_BEHAVIOUR
from happygut_api.evaluate_mistakes import CONDITIONS, OFF, WEEKS, condition_config, interval, markdown

HARD = SimConfig(portions=True, belief_foods=frozenset({"dish.dudh_cha"}), belief_mark_rate=0.5, **{
    k: v for k, v in HARD_BEHAVIOUR.items() if k != "portions"})
REALISM = set(OFF) | {"belief_mark_rate"}


def changed(config: SimConfig) -> set[str]:
    clean = condition_config(HARD, {})
    return {f.name for f in fields(SimConfig) if f.name in REALISM and getattr(config, f.name) != getattr(clean, f.name)}


def test_clean_diary_has_portions_and_no_mistakes():
    clean = condition_config(HARD, {})
    assert clean.portions is True
    assert all(getattr(clean, k) == 0.0 for k in OFF if k != "portions")
    assert clean.belief_foods == frozenset() and clean.belief_mark_rate == 0.0


def test_each_condition_switches_on_only_its_own_mistake():
    singles = [c for c in CONDITIONS if c[0] not in ("clean", "all")]
    for key, _en, _bn, settings in singles:
        assert len(changed(condition_config(HARD, settings))) == 1, key


def test_all_of_them_is_hard_mode():
    settings = next(c[3] for c in CONDITIONS if c[0] == "all")
    config = condition_config(HARD, settings)
    for k, v in HARD_BEHAVIOUR.items():
        assert getattr(config, k) == v
    assert config.belief_foods == HARD.belief_foods and config.portion_misreport_rate == 0.0


def test_interval_contains_the_estimate():
    rows = [(1, 1), (0, 1), (1, 2), (0, 0), (2, 2)] * 8
    lo, hi = interval(rows)
    assert lo <= sum(f for f, _ in rows) / sum(o for _, o in rows) <= hi


def summary() -> dict:
    version = {"food_found": 5, "food_of": 10, "food_recall": 0.5, "food_recall_interval": (0.3, 0.7),
               "false_food_reports": 1, "patients_with_false_food_report": 1, "all_found": 9, "all_of": 20}
    conditions = [{"key": k, "label": en, "label_bn": bn, "v0.1": dict(version, food_found=3, food_recall=0.3),
                   "v0.2": version} for k, en, bn, _ in CONDITIONS]
    curve = [{"weeks": w, "days": 7 * w, "food_found": w // 4, "food_of": 10, "food_recall": w / 40,
              "food_recall_interval": (0.0, w / 30), "all_found": w, "all_of": 20, "all_recall": w / 20,
              "all_recall_interval": (w / 30, w / 16), "patients_with_a_food_trigger": 8,
              "patients_with_one_found": w // 4, "false_food_reports": 0} for w in WEEKS]
    return {"date": "2026-12-11", "patients": 4, "first_patient": 0, "days": 120, "food_triggers": 10,
            "contributors": 20, "conditions": conditions, "curve": curve}


def test_report_and_charts_say_simulated_in_both_languages():
    s = summary()
    assert "Simulated data only" in markdown(s)
    for lang, word in (("en", "Simulated data"), ("bn", "সিমুলেটেড")):
        for svg in (mistakes_svg(s, lang), curve_svg(s, lang)):
            assert svg.startswith("<svg") and word in svg and "<title>" in svg
