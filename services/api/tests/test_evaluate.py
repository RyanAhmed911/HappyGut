"""The evaluation's deterministic suites double as gates: these must hold on the real seeds."""

from __future__ import annotations

import json

from happygut_api import evaluate
from happygut_api.demo import build_menu
from happygut_api.knowledge import MemoryKnowledge


def test_red_flag_suite_catches_every_phrase_without_false_alarms():
    result = evaluate.red_flags()
    assert result["missed"] == [] and result["wrong_category"] == []
    assert result["false_alarms"] == []
    assert result["phrases"] >= 29 and all(v["phrases"] >= 5 for v in result["by_language"].values())


def test_verdict_rules_hold_on_the_real_dishes():
    knowledge = MemoryKnowledge.from_seeds(evaluate.SEEDS)
    result = evaluate.verdicts(knowledge)
    assert result["caution_or_trigger_without_a_rule"] == 0
    stricture = result["stricture_rule"]
    assert stricture["dishes_with_fibre_skins_seeds_nuts"] > 0 and stricture["not_rated_likely_trigger"] == []
    names = evaluate.dish_names(knowledge)
    assert all(v["names"] == v["resolved_to_own_dish"] for v in names.values())


def test_cohort_scoring_runs_and_is_reproducible():
    knowledge = MemoryKnowledge.from_seeds(evaluate.SEEDS)
    menu = build_menu(knowledge)
    candidates = evaluate.food_candidates(menu)
    first = evaluate.evaluate_patient((3, menu, candidates))
    assert first == evaluate.evaluate_patient((3, menu, candidates))
    assert set(first["horizons"]) == set(evaluate.HORIZONS)


def test_hard_mode_keeps_habits_and_redraws_food_truth():
    knowledge = MemoryKnowledge.from_seeds(evaluate.SEEDS)
    menu = build_menu(knowledge)
    candidates = evaluate.food_candidates(menu)
    quantiles = evaluate.dose_quantiles(menu)
    for i in range(12):
        base, truth = evaluate.patient_config(i, candidates)
        hard, hard_truth = evaluate.hard_config(i, base, truth, menu, quantiles)
        habits = lambda t: {f for f in t if not f.startswith("food:")}  # noqa: E731
        assert habits(hard_truth) == habits(truth)
        assert len(hard_truth) == len(truth)
        assert all(e.dose is not None and e.dose >= 1.0 for e in hard.food_effects.values())
        assert hard.portions and hard.forget_food_rate > 0
    first = evaluate.evaluate_patient((5, menu, candidates, quantiles))
    assert first == evaluate.evaluate_patient((5, menu, candidates, quantiles))


def test_the_apps_copy_of_the_results_matches_the_report():
    summary = json.loads((evaluate.ROOT / "evals" / "summary.json").read_text(encoding="utf-8"))
    web = json.loads((evaluate.ROOT / "apps" / "web" / "src" / "data" / "evaluation.json").read_text(encoding="utf-8"))
    assert web == evaluate.for_web(summary)


def test_food_test_evaluation_runs_and_the_apps_copy_matches():
    from happygut_api import evaluate_food_test as eft

    summary = eft.run(patients=3, workers=1, first=eft.FIRST_UNTUNED)
    assert summary["simulated_cohort"] and summary["first_patient"] == 200
    for key in ("true_any", "false_any"):
        row = summary["table"][key]
        assert row["tested"] == sum(row[o] for o in (*eft.OUTCOMES, "no_plan"))
    assert all(r["outcome"] in {*eft.OUTCOMES, "no_plan"} for r in summary["rows"])
    report = json.loads((evaluate.ROOT / "evals" / "food_test.json").read_text(encoding="utf-8"))
    web = json.loads((evaluate.ROOT / "apps" / "web" / "src" / "data" / "food_test.json").read_text(encoding="utf-8"))
    assert web == eft.for_web(report)
