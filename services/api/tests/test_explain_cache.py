"""Explanation cache: same evidence -> no second model call; different evidence, a guard failure or expiry -> ask again."""

from fastapi.testclient import TestClient

from happygut_api.agents import DishExplanation, Explanation
from happygut_api.auth import SupabaseVerifier
from happygut_api.explain_cache import ExplanationCache, cache_key
from happygut_api.flow import MealCheckFlow
from happygut_api.main import Services, create_app
from happygut_api.pii import Scrubber
from happygut_api.settings import Settings

from conftest import FIXTURE_SEEDS, SUPABASE_URL, FakeExplainer, FakePerceiver, auth, events, perception


def client(knowledge, store, issuer, explainer, cache, dish="kacchi biryani"):
    flow = MealCheckFlow(knowledge, FakePerceiver(perception((dish, 0.9))), explainer, Scrubber(), store, cache=cache)
    settings = Settings(supabase_url=SUPABASE_URL, seeds_dir=FIXTURE_SEEDS, cors_origins=["http://localhost:5173"])
    services = Services(settings, knowledge, store, SupabaseVerifier(SUPABASE_URL, jwks_client=issuer.jwks_client()), flow)
    return TestClient(create_app(services))


def _explanation(body: str) -> dict:
    return next(d for e, d in events(body) if e == "explanation")


def _check(c, issuer, user="user-flare", text="kacchi") -> dict:
    return _explanation(c.post("/v1/meal-checks", data={"text": text}, headers=auth(issuer, user)).text)


def test_same_evidence_reuses_the_checked_explanation(knowledge, store, issuer):
    explainer, cache = FakeExplainer([None, None]), ExplanationCache()
    with client(knowledge, store, issuer, explainer, cache) as c:
        first, second = _check(c, issuer), _check(c, issuer)
    assert len(explainer.packets) == 1  # the second check made no model call
    assert first["source"] == second["source"] == "model" and first["dishes"][0]["text"] == second["dishes"][0]["text"]
    assert not first["trace"]["explanation"]["cached"] and second["trace"]["explanation"]["cached"]
    assert second["trace"]["explanation"]["routes"][0]["attempts"] == []
    assert cache.stats()["hits"] == 1 and cache.stats()["misses"] == 1


def test_different_evidence_or_language_asks_again(knowledge, store, issuer):
    explainer, cache = FakeExplainer([None, None, None]), ExplanationCache()
    with client(knowledge, store, issuer, explainer, cache) as c:
        _check(c, issuer, "user-flare")  # Crohn's disease, flare, English
        _check(c, issuer, "user-strict")  # Crohn's with a stricture, Bangla: different rules and language
        _check(c, issuer, "user-calm")  # ulcerative colitis in remission
    assert len(explainer.packets) == 3 and cache.stats()["hits"] == 0


def test_rejected_explanation_is_never_cached(knowledge, store, issuer):
    unsafe = Explanation(dishes=[DishExplanation(dish_id="dish.kacchi_biryani", text="This dish is safe for you.",
                                                 cited_ids=["dish:dish.kacchi_biryani"])], summary="Safe.")
    explainer, cache = FakeExplainer([unsafe, unsafe, unsafe, unsafe]), ExplanationCache()
    with client(knowledge, store, issuer, explainer, cache) as c:
        first, second = _check(c, issuer), _check(c, issuer)
    assert first["source"] == second["source"] == "template"
    assert cache.stats()["entries"] == 0 and len(explainer.packets) == 4  # two attempts each time, nothing reused


def test_expiry_capacity_and_key() -> None:
    now = [0.0]
    cache = ExplanationCache(capacity=2, ttl_s=100, clock=lambda: now[0])
    e = Explanation(dishes=[], summary="x")
    for k in ("a", "b", "c"):
        cache.put(k, e, "m", "p@v1", 1000)
    assert cache.get("a") is None and cache.get("c") is not None  # oldest dropped beyond capacity
    now[0] = 101
    assert cache.get("c") is None  # expired
    assert cache.stats() == {"entries": 1, "capacity": 2, "ttl_hours": 0, "hits": 1, "misses": 2, "hit_rate": 0.333,
                             "tokens_saved": 1000}
    packet = {"dishes": [{"dish_id": "d", "evidence": [{"id": "x", "exposures": 3}]}]}
    assert cache_key("p@v1", "en", "CD", packet) == cache_key("p@v1", "en", "CD", {"dishes": [{"evidence": [{"exposures": 3, "id": "x"}], "dish_id": "d"}]})
    for changed in (("p@v2", "en", "CD", packet), ("p@v1", "bn", "CD", packet), ("p@v1", "en", "UC", packet),
                    ("p@v1", "en", "CD", {"dishes": [{"dish_id": "d", "evidence": [{"id": "x", "exposures": 4}]}]})):
        assert cache_key(*changed) != cache_key("p@v1", "en", "CD", packet)


def test_replay_counts_shared_and_own_reuse() -> None:
    from happygut_api.evaluate_cache import _run

    day = 86400.0
    rows = [(0.0, "k1", "a", False, "lunch"), (1.0, "k1", "b", False, "lunch"),  # b reuses a's only in a shared cache
            (2.0, "k2", "a", True, "dinner"), (3.0, "k2", "a", True, "dinner"),  # a reuses its own
            (8 * day, "k2", "a", True, "dinner")]  # expired after 7 days
    assert _run(rows, shared=True, tokens=100) == {"hit_rate": 0.4, "hits": 2, "calls": 3, "tokens_saved": 200}
    assert _run(rows, shared=False, tokens=100)["hits"] == 1
    assert _run(rows, shared=True, tokens=100, only_personal=True)["hit_rate"] == round(1 / 3, 3)
