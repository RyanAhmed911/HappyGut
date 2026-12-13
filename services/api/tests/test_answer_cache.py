"""Token caching: prompts split into fixed rules and per-request data, cached tokens counted, and answers reused."""

from __future__ import annotations

import asyncio
import re

from fastapi.testclient import TestClient

from happygut_api.agents import DishExplanation, Explanation
from happygut_api.answer_cache import AnswerCache, cache_key
from happygut_api.assistant import AskAnswer, AskPlan, Assistant
from happygut_api.auth import SupabaseVerifier
from happygut_api.explain_cache import ExplanationCache
from happygut_api.flow import MealCheckFlow
from happygut_api.main import Services, create_app
from happygut_api.pii import Scrubber
from happygut_api.prompts import load_prompt
from happygut_api.router import EXPLAIN, Route, Router, note_usage
from happygut_api.settings import Settings

from conftest import FIXTURE_SEEDS, SUPABASE_URL, FakeExplainer, FakePerceiver, auth, events, perception

PROMPTS = Settings(_env_file=None).prompts_dir


# ---------------------------------------------------------------- prompts: fixed rules first, data last

def test_runtime_prompts_keep_per_request_data_out_of_the_instructions():
    """The provider prompt cache reuses the start of a request. These prompts put nothing that changes per request
    (packet, facts, question, date) in the instructions, so the instructions repeat exactly."""
    for pid, per_request in (("meal-explanation", {"packet"}), ("ask-answer", {"facts", "question"}),
                             ("ask-plan", {"today", "weekday", "question"})):
        p = load_prompt(PROMPTS, pid)
        fixed, request = p.split()
        assert request is not None, pid
        assert not per_request & set(re.findall(r"\{([a-z_]+)\}", fixed)), pid
        assert per_request <= set(re.findall(r"\{([a-z_]+)\}", request)), pid


def test_explanation_instructions_are_identical_for_different_meals():
    from happygut_api.agents import explanation_parts

    p = load_prompt(PROMPTS, "meal-explanation")
    a_instr, a_msg = explanation_parts(p, {"dishes": [{"dish_id": "dish.a"}]}, "en", "CD")
    b_instr, b_msg = explanation_parts(p, {"dishes": [{"dish_id": "dish.b"}]}, "en", "CD")
    assert a_instr == b_instr and a_msg != b_msg
    assert "dish.a" in a_msg and "dish.a" not in a_instr
    # The old version still works: everything in the instructions, a fixed message.
    old_instr, old_msg = explanation_parts(load_prompt(PROMPTS, "meal-explanation", 2), {"dishes": []}, "en", "CD")
    assert '"dishes"' in old_instr and old_msg == "Write the explanation."


def test_render_still_gives_the_whole_prompt():
    p = load_prompt(PROMPTS, "ask-answer")
    whole = p.render(diagnosis_text="Crohn's disease", language_name="English", facts="{}", question="why?")
    assert "Rules:" in whole and "<question>\nwhy?\n</question>" in whole and "=== per request" not in whole


# ---------------------------------------------------------------- the provider's cached tokens are recorded

class _Usage:
    def __init__(self, i: int, o: int, cached: int):
        self.input_tokens, self.output_tokens, self.cache_read_tokens = i, o, cached


class _Result:
    def __init__(self, u):
        self.usage = u  # a property in Pydantic-AI 2.66


def test_router_records_cached_input_tokens():
    async def call(model):
        note_usage(_Result(_Usage(1200, 300, 1024)))
        return "ok"

    routed = asyncio.run(Router({EXPLAIN: Route("a")}, {"a": 1}).run(EXPLAIN, call))
    trace = routed.trace()
    assert (trace["tokens_in"], trace["tokens_out"], trace["tokens_cached"]) == (1200, 300, 1024)
    assert trace["attempts"][0]["tokens_cached"] == 1024


# ---------------------------------------------------------------- the answer cache itself

def test_cache_expires_and_drops_the_least_recently_used():
    now = [0.0]
    c = AnswerCache(max_items=2, ttl_s=10, clock=lambda: now[0])
    c.put("a", 1)
    c.put("b", 2)
    assert c.get("x", "a") == 1  # a is now the most recent
    c.put("c", 3)  # b goes
    assert c.get("x", "b") is None and c.get("x", "c") == 3
    now[0] = 11
    assert c.get("x", "a") is None  # expired
    assert c.stats()["hits"] == {"x": 2} and c.stats()["misses"] == {"x": 2}
    assert cache_key("explain", {"b": 1, "a": 2}) == cache_key("explain", {"a": 2, "b": 1})
    assert cache_key(b"photo-1") != cache_key(b"photo-2")
    off = AnswerCache(max_items=0)
    off.put("a", 1)
    assert off.get("x", "a") is None


# ---------------------------------------------------------------- the meal check reuses checked answers
# Both caches, as on the server: explain_cache for explanations, the answer cache for reading the meal.

def _client(knowledge, store, issuer, perceiver, explainer, cache):
    flow = MealCheckFlow(knowledge, perceiver, explainer, Scrubber(), store, cache=ExplanationCache(), answers=cache)
    settings = Settings(_env_file=None, supabase_url=SUPABASE_URL, seeds_dir=FIXTURE_SEEDS)
    return TestClient(create_app(Services(settings, knowledge, store,
                                          SupabaseVerifier(SUPABASE_URL, jwks_client=issuer.jwks_client()), flow)))


def test_the_same_meal_again_uses_no_model(knowledge, store, issuer):
    perceiver, explainer, cache = FakePerceiver(perception(("kacchi biryani", 0.9))), FakeExplainer([None, None]), AnswerCache()
    with _client(knowledge, store, issuer, perceiver, explainer, cache) as c:
        first = dict(events(c.post("/v1/meal-checks", data={"text": "we had kacchi biryani"}, headers=auth(issuer)).text))
        second = dict(events(c.post("/v1/meal-checks", data={"text": "we had kacchi biryani"}, headers=auth(issuer)).text))
        health = c.get("/v1/health").json()
    assert len(perceiver.calls) == 1 and len(explainer.packets) == 1  # the second check called no model
    assert second["verdict"]["verdict"] == first["verdict"]["verdict"]  # the verdict is still the engine's, every time
    assert second["explanation"]["dishes"][0]["text"] == first["explanation"]["dishes"][0]["text"]
    trace = second["explanation"]["trace"]
    assert trace["perception"]["route"]["cached"] and trace["perception"]["method"] == "model"
    assert trace["explanation"]["routes"][0]["cached"] and trace["explanation"]["routes"][0]["tokens_in"] == 0
    assert trace["explanation"]["source"] == "model" and trace["explanation"]["model"] == "fake-writer"
    assert health["answer_cache"]["hits"] == {"perceive": 1} and health["explanation_cache"]["hits"] == 1


def test_a_different_person_or_wording_is_not_reused(knowledge, store, issuer):
    perceiver, explainer, cache = FakePerceiver(perception(("kacchi biryani", 0.9))), FakeExplainer([None] * 4), AnswerCache()
    with _client(knowledge, store, issuer, perceiver, explainer, cache) as c:
        c.post("/v1/meal-checks", data={"text": "we had kacchi biryani"}, headers=auth(issuer, "user-flare"))
        c.post("/v1/meal-checks", data={"text": "we had kacchi biryani"}, headers=auth(issuer, "user-calm"))
        c.post("/v1/meal-checks", data={"text": "we ate kacchi biryani"}, headers=auth(issuer, "user-flare"))
    # The reading of the same words is reused for the second person, but their packet (diagnosis, state) differs,
    # so the explanation is written again; new wording is read again.
    assert len(perceiver.calls) == 2
    assert len(explainer.packets) == 2  # flare person, calm person; the re-worded meal reuses the first explanation


def test_an_explanation_the_guard_rejected_is_never_stored(knowledge, store, issuer):
    def bad(packet_dish="dish.kacchi_biryani"):
        return Explanation(dishes=[DishExplanation(dish_id=packet_dish, text="Made up.", cited_ids=["RC-NOT-REAL"])],
                           summary="Here is why.")

    perceiver, explainer, cache = FakePerceiver(perception(("kacchi biryani", 0.9))), FakeExplainer([bad(), bad(), None]), AnswerCache()
    with _client(knowledge, store, issuer, perceiver, explainer, cache) as c:
        first = dict(events(c.post("/v1/meal-checks", data={"text": "we had kacchi biryani"}, headers=auth(issuer)).text))
        second = dict(events(c.post("/v1/meal-checks", data={"text": "we had kacchi biryani"}, headers=auth(issuer)).text))
    assert first["explanation"]["source"] == "template"  # both drafts failed the guard
    assert len(explainer.packets) == 3  # so the next check asked the model again
    assert second["explanation"]["source"] == "model"


# ---------------------------------------------------------------- Ask HappyGut reuses checked plans and answers

class FakeAsk:
    def __init__(self):
        self.plans = self.answers = 0

    async def plan(self, question, lang, diagnosis, today):
        self.plans += 1
        return AskPlan(intent="food", dish="kacchi biryani"), {"task": "ask_plan", "model": "fake-planner", "weak": None,
                                                              "attempts": []}

    async def answer(self, question, facts, lang, diagnosis, escalate=False, avoid=()):
        self.answers += 1
        return AskAnswer(answer="HappyGut's verdict is shown above, with its reasons."), {
            "task": "ask_answer", "model": "fake-writer", "weak": None, "attempts": []}


def test_ask_reuses_a_checked_answer_for_the_same_person_only(knowledge, store, issuer):
    flow = MealCheckFlow(knowledge, FakePerceiver(perception(("kacchi biryani", 0.9))), FakeExplainer(), Scrubber(), store)
    settings = Settings(_env_file=None, supabase_url=SUPABASE_URL, seeds_dir=FIXTURE_SEEDS)
    services = Services(settings, knowledge, store, SupabaseVerifier(SUPABASE_URL, jwks_client=issuer.jwks_client()), flow)
    ask = FakeAsk()
    services.assistant = Assistant(services.insights, flow, knowledge, ask, answers=AnswerCache())  # type: ignore[arg-type]
    q = {"question": "Can I have kacchi biryani today?", "lang": "en"}
    with TestClient(create_app(services)) as c:
        a = c.post("/v1/ask", json=q, headers=auth(issuer, "user-flare")).json()
        b = c.post("/v1/ask", json=q, headers=auth(issuer, "user-flare")).json()
        other = c.post("/v1/ask", json=q, headers=auth(issuer, "user-calm")).json()
        med = c.post("/v1/ask", json={"question": "Can I stop my mesalazine?"}, headers=auth(issuer, "user-flare")).json()
    assert a["source"] == b["source"] == "model" and a["answer"] == b["answer"]
    steps = {s["step"]: s for s in b["trace"]["steps"]}
    assert steps["plan"]["route"]["cached"] and steps["answer"]["routes"][0]["cached"]
    assert ask.answers == 2  # once for user-flare, once for user-calm: answers are never shared between people
    assert ask.plans == 2  # the plan of the same question is shared only for the same diagnosis and day
    assert other["source"] == "model"
    assert med["intent"] == "medicine" and not any(s["ai"] for s in med["trace"]["steps"])  # rules run before any cache
