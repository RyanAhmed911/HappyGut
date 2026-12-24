"""The ingredient table and telling look-alike dish names apart."""

import json

import pytest

from happygut_engine import Component as C, Level as L
from happygut_pipelines import ingredients as ing
from happygut_pipelines.seeds import DEFAULT_SEEDS, load_dishes, validate

SET = json.loads((DEFAULT_SEEDS.parents[1] / "evals" / "sets" / "dish_lookalikes.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def table():
    return ing.IngredientTable.from_seeds()


@pytest.fixture(scope="module")
def dishes():
    return load_dishes()


def test_real_table_is_valid_and_bilingual(table):
    assert not validate()
    assert len(table.ingredients) > 90
    for i in table.ingredients.values():
        assert i.name_en and any("\u0980" <= ch <= "\u09ff" for ch in i.name_bn), i.id


@pytest.mark.parametrize("name, expected", [
    ("grilled ribeye steak", "beef"), ("coconut milk rice", "rice"), ("গরুর মাংস", "beef"), ("moon rock", None)])
def test_find(table, name, expected):
    hit = table.find(name)
    assert (hit.id if hit else None) == expected


def test_a_main_amount_is_never_below_a_small_one(table):
    for i in table.ingredients.values():
        for c, level in i.ingredient.levels(False).items():
            assert i.ingredient.levels(True).get(c, L.NONE) >= level, (i.id, c)


def test_nuts_stay_marked_even_in_small_amounts(table):
    for i in table.ingredients.values():
        if i.kind == "nut":
            assert i.ingredient.levels(False).get(C.SKINS_SEEDS_NUTS, L.NONE) >= L.LOW, i.id


def test_a_dish_name_is_always_itself(table, dishes):
    for d in dishes.values():
        has = table.of_dish(d)
        for name in (d.name_en, d.name_bn, *d.aliases):
            assert table.same_dish(name, name, d, has), (d.id, name)


@pytest.mark.parametrize("query, name, dish_id", [
    ("chickpea curry", "chicken curry", "dish.murgir_jhol"),
    ("mutton biryani", "chicken biryani", "dish.chicken_biryani")])
def test_another_food_is_another_dish(table, dishes, query, name, dish_id):
    d = dishes[dish_id]
    assert not table.same_dish(query, name, d, table.of_dish(d))


def test_missing_table_changes_nothing(tmp_path, dishes):
    empty = ing.IngredientTable.from_seeds(tmp_path)
    assert not empty.ingredients
    assert empty.same_dish("a", "b", next(iter(dishes.values())), set())


def test_the_set_names_real_dishes(dishes):
    for row in SET["spellings"]:
        assert row["is"] in dishes
