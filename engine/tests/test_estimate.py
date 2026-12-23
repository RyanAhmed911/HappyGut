"""Dishes we have no recipe for, judged from confirmed ingredients (specs/004-unknown-dishes)."""

from happygut_engine import (
    Component as C,
    DiseaseState as S,
    Diagnosis as D,
    Ingredient,
    Level as L,
    Portion,
    Preparation,
    Profile,
    RuleCard,
    Verdict as V,
    assess_dish,
    assess_meal,
    estimate_dish,
)

CALM = Profile(D.CD, S.REMISSION)
STRICTURE = Profile(D.CD, S.REMISSION, frozenset({"stricturing"}))
RULES = (
    RuleCard("RC-FAT", C.FAT, L.HIGH, severity=3),
    RuleCard("RC-STRICT-FIBRE", C.INSOLUBLE_FIBRE, L.MEDIUM, severity=3, phenotypes=frozenset({"stricturing"}), hard=True),
    RuleCard("RC-STRICT-SKINS", C.SKINS_SEEDS_NUTS, L.LOW, severity=3, phenotypes=frozenset({"stricturing"}), hard=True),
)
BEEF = Ingredient("beef", {C.FAT: L.MEDIUM}, {C.FAT: L.LOW}, ("dish.murgir_patla_jhol",))
BUTTER = Ingredient("butter", {C.FAT: L.HIGH}, {C.FAT: L.MEDIUM})
RICE = Ingredient("rice", {C.FAT: L.NONE})
NUTS = Ingredient("nuts", {C.SKINS_SEEDS_NUTS: L.HIGH}, {C.SKINS_SEEDS_NUTS: L.LOW})
BOILED, FRIED = Preparation("boiled"), Preparation("deep_fried", {C.FAT: L.HIGH})
OTHER = Preparation("other", unknown=True)


def test_highest_ingredient_wins_and_amount_matters():
    assert estimate_dish("e", [Portion(BEEF), Portion(RICE)], BOILED).components[C.FAT] == L.MEDIUM
    assert estimate_dish("e", [Portion(BEEF, False), Portion(RICE)], BOILED).components[C.FAT] == L.LOW


def test_two_medium_fat_sources_add_up():
    assert estimate_dish("e", [Portion(BEEF), Portion(BUTTER, False)], BOILED).components[C.FAT] == L.HIGH


def test_cooking_method_sets_a_floor():
    assert estimate_dish("e", [Portion(RICE)], FRIED).components[C.FAT] == L.HIGH


def test_unknown_ingredient_or_method_is_never_likely_ok():
    for portions, prep in (([Portion(RICE), Portion(None)], BOILED), ([Portion(RICE)], OTHER), ([Portion(RICE)], None),
                           ([], BOILED), ([Portion(None)], BOILED)):
        e = estimate_dish("e", portions, prep)
        assert e.incomplete
        assert assess_dish(e, CALM, RULES).verdict == V.NOT_SURE


def test_unknown_ingredient_can_still_warn():
    v = assess_dish(estimate_dish("e", [Portion(BUTTER), Portion(None)], BOILED), CALM, RULES)
    assert v.verdict in (V.CAUTION, V.LIKELY_TRIGGER)


def test_medium_estimate_near_a_trigger_is_caution():
    v = assess_dish(estimate_dish("e", [Portion(BEEF)], BOILED), CALM, RULES)
    assert (v.verdict, v.reason, v.margin) == (V.CAUTION, "margin", (C.FAT,))


def test_plain_known_estimate_can_be_likely_ok():
    assert assess_dish(estimate_dish("e", [Portion(RICE)], BOILED), CALM, RULES).verdict == V.LIKELY_OK


def test_mixed_dish_keeps_a_margin_for_unlisted_nuts_and_seeds_with_a_stricture():
    mixed = estimate_dish("e", [Portion(RICE), Portion(Ingredient("carrot"))], BOILED)
    assert assess_dish(mixed, STRICTURE, RULES).verdict == V.CAUTION
    assert assess_dish(mixed, CALM, RULES).verdict == V.LIKELY_OK
    assert assess_dish(estimate_dish("e", [Portion(RICE)], BOILED), STRICTURE, RULES).verdict == V.LIKELY_OK


def test_hard_rule_applies_to_an_estimate():
    v = assess_dish(estimate_dish("e", [Portion(RICE), Portion(NUTS, False)], BOILED), STRICTURE, RULES)
    assert (v.verdict, v.reason) == (V.LIKELY_TRIGGER, "hard_rule")


def test_incomplete_dish_does_not_hide_a_warning_in_the_meal():
    ok = estimate_dish("e:0", [Portion(None)], BOILED)
    bad = estimate_dish("e:1", [Portion(BUTTER)], FRIED)
    assert assess_meal([ok, bad], CALM, RULES).verdict in (V.CAUTION, V.LIKELY_TRIGGER)
