"""Dishes we have no recipe for: propose, confirm, estimate (specs/004-unknown-dishes). Uses the real seeds."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conftest import SUPABASE_URL, FakeExplainer, FakePerceiver, auth, events, perception
from happygut_api.auth import SupabaseVerifier
from happygut_api.estimates import Breakdown, DishBreakdown, ProposedIngredient
from happygut_api.flow import MealCheckFlow
from happygut_api.knowledge import MemoryKnowledge
from happygut_api.main import Services, create_app
from happygut_api.pii import Scrubber
from happygut_api.settings import Settings

REPO = Path(__file__).resolve().parents[3]
SEEDS = REPO / "data" / "seeds"
SET = json.loads((REPO / "evals" / "sets" / "dish_lookalikes.json").read_text(encoding="utf-8"))
STEAK = DishBreakdown(number=1, preparation="grilled", ingredients=[
    ProposedIngredient(name="beef"), ProposedIngredient(name="butter", amount="small"),
    ProposedIngredient(name="Beef", amount="small"), ProposedIngredient(name="unicorn dust", amount="small")])


class FakeBreaker:
    def __init__(self, *dishes: DishBreakdown, error: Exception | None = None):
        self.dishes, self.error, self.calls = dishes, error, []

    async def breakdown(self, dishes):
        self.calls.append(dishes)
        if self.error:
            raise self.error
        return Breakdown(dishes=list(self.dishes)), "fake-list", "dish-ingredients@v1", None


@pytest.fixture(scope="module")
def real() -> MemoryKnowledge:
    return MemoryKnowledge.from_seeds(SEEDS)


@pytest.fixture
def client(real, store, issuer):
    def make(*names, breaker=None, estimate=True, explainer=None):
        flow = MealCheckFlow(real, FakePerceiver(perception(*((n, 0.9) for n in names))), explainer or FakeExplainer(),
                             Scrubber(), store, breaker=breaker, estimate=estimate)
        settings = Settings(supabase_url=SUPABASE_URL, seeds_dir=SEEDS, jobs_token="t" * 32,
                            langfuse_public_key="", langfuse_secret_key="")
        return TestClient(create_app(Services(
            settings, real, store, SupabaseVerifier(SUPABASE_URL, jwks_client=issuer.jwks_client()), flow)))
    return make


def check(c, issuer, user="user-calm", text="what I ate today at a friend's house"):
    evts = dict(events(c.post("/v1/meal-checks", data={"text": text}, headers=auth(issuer, user)).text))
    return evts["done"]["meal_check_id"], evts


def confirm(c, issuer, mid, *ingredients, index=0, preparation="grilled", user="user-calm", lang="en"):
    body = {"dishes": [{"index": index, "ingredients": list(ingredients), "preparation": preparation}], "lang": lang}
    return c.post(f"/v1/meal-checks/{mid}/ingredients", json=body, headers=auth(issuer, user))


def test_an_unknown_dish_gets_a_proposal_but_no_verdict(client, issuer):
    with client("steak", breaker=FakeBreaker(STEAK)) as c:
        _, evts = check(c, issuer)
    dish = evts["verdict"]["dishes"][0]
    assert dish["verdict"] == "not_sure" and dish["dish_id"] is None
    assert dish["estimate"] == {"confirmed": False, "preparation": "grilled", "ingredients": [
        {"id": "beef", "name": "Beef", "main": True}, {"id": "butter", "name": "Butter or margarine", "main": False},
        {"id": None, "name": "unicorn dust", "main": False}]}
    assert evts["explanation"]["trace"]["ingredients"]["model"] == "fake-list"


def test_confirming_updates_the_same_check(client, issuer, store):
    explainer = FakeExplainer()
    with client("steak", breaker=FakeBreaker(STEAK), explainer=explainer) as c:
        mid, _ = check(c, issuer, "user-flare")
        written = len(explainer.packets)
        r = confirm(c, issuer, mid, {"id": "beef", "main": True}, {"id": "butter", "main": False}, user="user-flare")
        saved = c.get(f"/v1/meal-checks/{mid}", headers=auth(issuer, "user-flare")).json()
    assert r.status_code == 200
    body = r.json()
    dish = body["verdict"]["dishes"][0]
    assert dish["verdict"] in ("caution", "likely_trigger") and dish["dish_id"] is None and dish["estimate"]["confirmed"]
    assert body["meal_check_id"] == mid and len(store.meal_checks) == 1
    assert saved["verdict"] == body["verdict"]["verdict"] and saved["dishes"][0]["estimate"]["confirmed"]
    told = body["explanation"]["dishes"][0]
    assert "estimate" in told["text"]
    assert "Beef" in str([x for x in told["citations"] if x.get("estimated")])
    assert len(explainer.packets) == written  # an estimate is explained by our own template, not a model


def test_an_unknown_ingredient_is_never_likely_ok(client, issuer):
    with client("space stew", breaker=FakeBreaker()) as c:
        mid, evts = check(c, issuer)
        assert evts["verdict"]["dishes"][0]["estimate"]["ingredients"] == []
        rice = {"id": "rice", "main": True}
        ok = confirm(c, issuer, mid, rice, preparation="boiled").json()["verdict"]
        unsure = confirm(c, issuer, mid, rice, {"id": None, "name": "moon rock"}, preparation="boiled").json()["verdict"]
        made_up = confirm(c, issuer, mid, rice, {"id": "not_real", "name": "x"}, preparation="boiled").json()["verdict"]
    assert ok["verdict"] == "likely_ok"
    assert unsure["verdict"] == made_up["verdict"] == "not_sure"


def test_stricture_rule_applies_in_bangla(client, issuer):
    with client("steak", breaker=FakeBreaker(STEAK)) as c:
        mid, _ = check(c, issuer, "user-strict")
        r = confirm(c, issuer, mid, {"id": "beef"}, {"id": "peanuts", "main": False}, user="user-strict", lang="bn").json()
    assert r["verdict"]["verdict"] == "likely_trigger"
    assert r["verdict"]["dishes"][0]["reason"] == "hard_rule"
    assert any("\u0980" <= ch <= "\u09ff" for ch in r["explanation"]["dishes"][0]["text"])


def test_known_dishes_in_the_meal_keep_their_verdict(client, issuer):
    with client("kacchi biryani", "steak", breaker=FakeBreaker(STEAK)) as c:
        mid, evts = check(c, issuer)
        before = evts["verdict"]["dishes"][0]
        assert "estimate" not in before
        after = confirm(c, issuer, mid, {"id": "beef"}, index=1).json()["verdict"]["dishes"]
        assert confirm(c, issuer, mid, {"id": "beef"}, index=0).status_code == 422
        assert confirm(c, issuer, mid, {"id": "beef"}, index=7).status_code == 422
    assert (after[0]["dish_id"], after[0]["verdict"]) == (before["dish_id"], before["verdict"])


@pytest.mark.parametrize("breaker", [None, FakeBreaker(error=RuntimeError("down"))])
def test_without_a_model_the_person_picks_the_ingredients(client, issuer, breaker):
    with client("steak", breaker=breaker) as c:
        mid, evts = check(c, issuer)
        assert evts["verdict"]["dishes"][0]["estimate"] == {"confirmed": False, "ingredients": [], "preparation": "other"}
        assert confirm(c, issuer, mid, {"id": "beef"}).status_code == 200


def test_a_slow_model_does_not_hold_up_the_verdict(client, issuer, monkeypatch):
    class Slow(FakeBreaker):
        async def breakdown(self, dishes):
            await asyncio.sleep(30)

    monkeypatch.setattr("happygut_api.estimates.PROPOSAL_TIMEOUT_S", 0.05)
    with client("steak", breaker=Slow()) as c:
        _, evts = check(c, issuer)
    assert evts["verdict"]["dishes"][0]["estimate"]["ingredients"] == []


def test_switched_off_it_behaves_as_before(client, issuer):
    with client("steak", breaker=FakeBreaker(STEAK), estimate=False) as c:
        mid, evts = check(c, issuer)
        assert "estimate" not in evts["verdict"]["dishes"][0] and evts["verdict"]["verdict"] == "not_sure"
        assert confirm(c, issuer, mid, {"id": "beef"}).status_code == 422
        assert c.get("/v1/ingredients", headers=auth(issuer)).json() == {"ingredients": [], "preparations": []}


def test_only_the_owner_can_confirm(client, issuer):
    with client("steak", breaker=FakeBreaker(STEAK)) as c:
        mid, _ = check(c, issuer)
        assert confirm(c, issuer, mid, {"id": "beef"}, user="user-flare").status_code == 404
        assert confirm(c, issuer, mid).status_code == 422  # an empty list
        assert c.post(f"/v1/meal-checks/{mid}/ingredients", json={}).status_code == 401
        assert c.get("/v1/ingredients").status_code == 401


def test_typed_details_are_scrubbed(client, issuer, store):
    with client("steak", breaker=FakeBreaker(STEAK)) as c:
        mid, _ = check(c, issuer)
        confirm(c, issuer, mid, {"id": "beef"}, {"id": None, "name": "call 01712345678"})
    assert "01712345678" not in json.dumps(store.meal_checks[mid].dishes)


def test_unknown_dishes_are_listed_for_review(client, issuer):
    with client("steak", breaker=FakeBreaker(STEAK)) as c:
        mid, _ = check(c, issuer)
        check(c, issuer)
        confirm(c, issuer, mid, {"id": "beef"})
        assert c.get("/v1/jobs/unknown-dishes").status_code == 401
        r = c.get("/v1/jobs/unknown-dishes", headers={"Authorization": "Bearer " + "t" * 32})
    assert r.json() == {"dishes": [{"name": "steak", "checks": 2, "confirmed": 1, "ingredients": {"Beef": 1}}]}


def test_lookalike_names_do_not_resolve_to_the_wrong_dish(real):
    for row in SET["lookalikes"]:
        hit = real.resolve(row["name"], "")
        if "not" in row:
            assert hit is None or hit.dish_id not in row["not"], row["name"]
        else:
            assert hit is None, (row["name"], hit)
    for row in SET["spellings"]:
        hit = real.resolve(row["name"], "")
        assert hit is not None and hit.dish_id == row["is"], row["name"]
