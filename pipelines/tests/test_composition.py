"""FODMAP grams per serving from recipe amounts, and the review flags against dish levels."""

from __future__ import annotations

from happygut_pipelines.composition import SEEDS, estimate, flags, reference_food, run

FOODS = {
    "onion": {"fructans_g_per_100g": 2.0, "matches": ["onion"]},
    "shallot": {"fructans_g_per_100g": 9.0, "matches": ["shallot"]},
    "garlic": {"fructans_g_per_100g": 17.0, "matches": ["garlic"]},
    "wheat_flour": {"fructans_g_per_100g": 0.75, "matches": ["atta"]},
    "rice_cooked": {"fructans_g_per_100g": 0.0, "matches": ["rice"]},
    "lentil": {"gos_g_per_100g": [0.5, 4.0], "matches": ["masoor"]},
    "chickpea": {"gos_g_per_100g": [1.5, 7.0], "matches": ["chana"]},
    "milk": {"lactose_g_per_100g": 5.0, "matches": ["milk"]},
    "yogurt": {"lactose_g_per_100g_upper": 4.7, "matches": ["curd"]},
}


def test_most_specific_food_wins_and_some_names_match_nothing():
    assert reference_food("Small onion/shallot", FOODS) == "shallot"
    assert reference_food("Onion", FOODS) == "onion"
    assert reference_food("Coconut milk", FOODS) is None
    assert reference_food("Spring onion", FOODS) is None


def test_grams_add_up_and_spoon_amounts_make_a_lower_bound():
    row = {"dish": "dish.x", "serving": "1 bowl", "match": "close", "per_serving": [
        {"ingredient": "Onion", "g": 50}, {"ingredient": "Garlic", "amount": "1 tsp"},
        {"ingredient": "Masoor", "g": 30}, {"ingredient": "Milk", "ml": 100}, {"ingredient": "Spring onion", "g": 10}]}
    e = estimate(row, FOODS)
    assert e.fructans == 1.0
    assert e.gos == (0.15, 1.2)
    assert e.lactose == 5.0
    assert len(e.unmeasured) == 2


def test_flags_compare_the_estimate_with_the_cut_off():
    row = {"dish": "dish.x", "serving": "1 bowl", "match": "close", "per_serving": [{"ingredient": "Onion", "g": 100}]}
    e = estimate(row, FOODS)
    assert flags(e, {"fructans": "low"}, 0.3)  # 2 g listed low
    assert not flags(e, {"fructans": "high"}, 0.3)
    plain = estimate({**row, "per_serving": [{"ingredient": "Rice", "g": 100}]}, FOODS)
    assert flags(plain, {"fructans": "medium"}, 0.3)
    assert not flags(plain, {"fructans": "none"}, 0.3)


def test_real_seed_files_load_and_every_dish_exists():
    estimates, found, meta = run(SEEDS)
    assert len(estimates) >= 25
    assert meta["cutoff"] == 0.3
    assert set(found) == {e.dish for e in estimates}


def test_portion_units_name_real_dishes_and_the_web_copy_is_current():
    import json

    from happygut_pipelines.composition import WEB_UNITS, portion_units

    units = portion_units(SEEDS)
    assert units["dish.plain_rice"] == {"en": "plate", "bn": "প্লেট"}
    assert units["dish.masoor_dal"]["bn"] == "বাটি"
    assert json.loads(WEB_UNITS.read_text(encoding="utf-8")) == units, "run: uv run python -m happygut_pipelines.composition"
