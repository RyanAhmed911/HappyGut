"""Model router: routes per task, fallbacks on failure, escalation on weak answers, quota memory, and the trace."""

from __future__ import annotations

import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from conftest import FIXTURE_SEEDS, SUPABASE_URL, FakeExplainer, auth, events
from happygut_api.agents import DishExplanation, Explanation, RoutedPerceiver
from happygut_api.auth import SupabaseVerifier
from happygut_api.flow import MealCheckFlow
from happygut_api.main import Services, create_app, perception_check
from happygut_api.model_catalog import Catalog, choose_routes
from happygut_api.pii import Scrubber
from happygut_api.prompts import load_prompt
from happygut_api.router import (EXPLAIN, PHOTO, TEXT_BN, TEXT_EN, Health, Route, RouteFailed, Router, error_kind,
                                 text_task)
from happygut_api.screen import PromptGuard, Screen
from happygut_api.settings import Settings


class Clock:
    def __init__(self, t: float):
        self.t = t

    def __call__(self) -> float:
        return self.t


def http_error(status: int, message: str = "error") -> ModelHTTPError:
    return ModelHTTPError(status_code=status, model_name="m", body={"error": {"message": message}})


def caller(behaviour: dict):
    """A call that looks up each model's behaviour: an exception to raise or a value to return."""
    async def call(model):
        result = behaviour[model]
        if isinstance(result, BaseException):
            raise result
        return result
    return call


def router(routes: dict[str, Route], names: list[str], clock: Clock | None = None) -> Router:
    return Router(routes, {n: n for n in names}, Health(clock or Clock(1_000_000.0)))


def run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------- routing

def test_first_model_answers():
    r = router({TEXT_EN: Route("fast", ("backup",), ("strong",))}, ["fast", "backup", "strong"])
    out = run(r.run(TEXT_EN, caller({"fast": "ok"})))
    assert out.model == "fast" and out.output == "ok" and out.weak is None
    assert [(a.model, a.role, a.outcome) for a in out.attempts] == [("fast", "first", "ok")]


def test_failure_goes_to_the_fallback_and_the_model_cools_down():
    clock = Clock(1_000_000.0)
    r = router({TEXT_EN: Route("fast", ("backup",), ("strong",))}, ["fast", "backup", "strong"], clock)
    behaviour = {"fast": http_error(503, "high demand"), "backup": "from backup"}
    out = run(r.run(TEXT_EN, caller(behaviour)))
    assert out.model == "backup"
    assert [(a.model, a.outcome, a.reason) for a in out.attempts] == [("fast", "error", "overloaded"), ("backup", "ok", "")]
    # The next request skips the overloaded model instead of waiting on it again ...
    again = run(r.run(TEXT_EN, caller(behaviour)))
    assert [(a.model, a.outcome) for a in again.attempts] == [("fast", "skipped"), ("backup", "ok")]
    # ... until its 30 seconds are up.
    clock.t += 31
    behaviour["fast"] = "recovered"
    assert run(r.run(TEXT_EN, caller(behaviour))).model == "fast"


def test_weak_answer_goes_to_the_stronger_model_not_the_fallback():
    r = router({TEXT_EN: Route("fast", ("backup",), ("strong",))}, ["fast", "backup", "strong"])
    called = []

    async def call(model):
        called.append(model)
        return {"fast": "unknown dish", "strong": "kacchi", "backup": "x"}[model]

    out = run(r.run(TEXT_EN, call, quality=lambda o: "unknown_dish" if o == "unknown dish" else None))
    assert out.model == "strong" and out.output == "kacchi"
    assert called == ["fast", "strong"]
    assert [(a.role, a.outcome) for a in out.attempts] == [("first", "weak"), ("escalation", "ok")]


def test_all_weak_returns_the_first_answer_marked_weak():
    r = router({TEXT_EN: Route("fast", (), ("strong",))}, ["fast", "strong"])
    out = run(r.run(TEXT_EN, caller({"fast": "a", "strong": "b"}), quality=lambda o: "unknown_dish"))
    assert out.output == "a" and out.model == "fast" and out.weak == "unknown_dish"


def test_escalate_starts_with_the_stronger_model():
    r = router({EXPLAIN: Route("lite", ("gemma",), ("big",))}, ["lite", "gemma", "big"])
    out = run(r.run(EXPLAIN, caller({"lite": "l", "big": "b", "gemma": "g"}), escalate=True))
    assert out.model == "big" and [a.role for a in out.attempts] == ["escalation"]
    # With the stronger model down, an escalated call still gets an answer from the normal route.
    r2 = router({EXPLAIN: Route("lite", ("gemma",), ("big",))}, ["lite", "gemma", "big"])
    out2 = run(r2.run(EXPLAIN, caller({"lite": "l", "big": http_error(429), "gemma": "g"}), escalate=True))
    assert out2.model == "lite"


def test_retry_avoids_the_model_whose_answer_was_rejected():
    r = router({EXPLAIN: Route("lite", ("big",), ("big", "flash"))}, ["lite", "big", "flash"])
    out = run(r.run(EXPLAIN, caller({"lite": "l", "big": "b", "flash": "f"}), escalate=True, avoid=("big",)))
    assert out.model == "flash"


def test_every_model_failing_raises_with_the_attempts():
    r = router({PHOTO: Route("a", ("b",), ())}, ["a", "b"])
    with pytest.raises(RouteFailed) as info:
        run(r.run(PHOTO, caller({"a": http_error(429), "b": TimeoutError("timed out")})))
    assert [(a.model, a.reason) for a in info.value.attempts] == [("a", "quota"), ("b", "timeout")]


def test_models_without_a_key_are_left_out():
    r = Router({TEXT_EN: Route("fast", ("groq",), ())}, {"groq": "groq"})
    out = run(r.run(TEXT_EN, caller({"groq": "ok"})))
    assert out.model == "groq" and [a.model for a in out.attempts] == ["groq"]
    assert r.describe()[TEXT_EN] == {"first": None, "fallbacks": ["groq"], "escalation": []}


# ---------------------------------------------------------------- quota memory

def test_daily_quota_cools_until_midnight_pacific():
    pacific = ZoneInfo("America/Los_Angeles")
    noon = datetime(2026, 12, 15, 12, 0, tzinfo=pacific).timestamp()
    health = Health(Clock(noon))
    kind = health.failed("flash", http_error(429, "Quota exceeded for GenerateRequestsPerDayPerProjectPerModel-FreeTier"))
    assert kind == "quota"
    midnight = datetime(2026, 12, 16, 0, 0, tzinfo=pacific).timestamp()
    assert health.cool_until["flash"] == midnight
    assert health.status()["flash"]["cooling"] == "quota"


def test_per_minute_quota_cools_for_a_minute():
    health = Health(Clock(100.0))
    health.failed("groq", http_error(429, "Rate limit reached on requests per minute (RPM)"))
    assert health.cool_until["groq"] == 160.0


def test_bad_output_does_not_cool_the_model():
    health = Health(Clock(100.0))

    class UnexpectedModelBehavior(Exception):
        pass

    assert health.failed("m", UnexpectedModelBehavior("Exceeded maximum retries for output validation")) == "output"
    assert health.available("m")


@pytest.mark.parametrize("exc,kind", [
    (http_error(429), "quota"), (http_error(503), "overloaded"), (http_error(504), "overloaded"),
    (TimeoutError("timed out"), "timeout"), (ValueError("something else"), "other"),
])
def test_error_kinds(exc, kind):
    assert error_kind(exc) == kind


def test_text_task_by_script_not_by_ui_language():
    assert text_task("দুপুরে ডাল ভাত আর আলু ভর্তা") == TEXT_BN
    assert text_task("kacchi biryani and borhani") == TEXT_EN
    assert text_task("kacchi বিরিয়ানি") == TEXT_BN  # mostly Bangla script
    assert text_task(None) == TEXT_EN


# ---------------------------------------------------------------- route table

def test_routes_are_checked_against_what_the_keys_can_use():
    settings = Settings(_env_file=None, gemini_api_key="g", groq_api_key="q", backup_model="gemma-9-99b-it")
    cat = Catalog(gemini=["gemini-flash-lite-latest", "gemini-flash-latest", "gemma-4-26b-a4b-it", "gemma-4-31b-it"],
                  groq=["openai/gpt-oss-120b", "openai/gpt-oss-20b"])
    choice = choose_routes(settings, cat)
    assert choice.routes[PHOTO] == Route("gemini-flash-lite-latest", ("gemini-flash-latest", "gemma-4-31b-it"),
                                         ("gemini-flash-latest",))
    assert choice.routes[TEXT_BN].fallbacks == ("openai/gpt-oss-20b", "gemma-4-31b-it")
    assert choice.routes[EXPLAIN].escalation == ("openai/gpt-oss-120b", "gemini-flash-latest")
    assert choice.injection_model == ""  # Prompt Guard isn't on this key: no screen, and no chat model in its place
    assert any("gemma-9-99b-it" in n for n in choice.notes)


def test_perception_check(knowledge):
    from conftest import perception

    check = perception_check(knowledge)
    assert check(perception(("kacchi biryani", 0.9)), False) is None
    assert check(perception(("moon cake", 0.9)), False) == "unknown_dish"
    assert check(perception(is_food=True), False) == "no_items"
    assert check(perception(("kacchi biryani", 0.3)), True) == "low_confidence"
    assert check(perception(is_food=False), True) is None  # "not food" is an answer, not a weak one


# ---------------------------------------------------------------- the meal check, end to end

def quota_model(name: str) -> FunctionModel:
    def fail(messages, info: AgentInfo):
        raise ModelHTTPError(status_code=429, model_name=name, body={"error": {"message": "RESOURCE_EXHAUSTED per day"}})
    return FunctionModel(fail, model_name=name)


class EscalationExplainer(FakeExplainer):
    """First answer cites something that isn't in the evidence packet; the escalated one is valid."""

    def __init__(self):
        super().__init__()
        self.escalations: list[bool] = []
        self.avoided: list[tuple] = []

    async def explain(self, *, packet, lang, diagnosis, escalate=False, avoid=()):
        self.escalations.append(escalate)
        self.avoided.append(avoid)
        if not escalate:
            from happygut_api.agents import AgentRun
            bad = Explanation(dishes=[DishExplanation(dish_id=d["dish_id"], text="Made up.", cited_ids=["RC-NOT-REAL"])
                                      for d in packet["dishes"]], summary="Here is why.")
            return AgentRun(bad, "lite", "meal-explanation@v1", {"task": EXPLAIN, "model": "lite", "weak": None,
                                                                   "attempts": [{"model": "lite", "role": "first",
                                                                                 "outcome": "ok", "reason": "", "ms": 5}]})
        run_ = await super().explain(packet=packet, lang=lang, diagnosis=diagnosis)
        from happygut_api.agents import AgentRun
        return AgentRun(run_.output, "big", run_.prompt, {"task": EXPLAIN, "model": "big", "weak": None, "attempts": [
            {"model": "big", "role": "escalation", "outcome": "ok", "reason": "", "ms": 9}]})


class FixedScreener:
    async def screen(self, text):
        return Screen("prompt-guard", 0.0004, False, 12)


def test_meal_check_records_the_route(knowledge, store, issuer):
    good = TestModel(custom_output_args={"is_food": True, "items": [{"name_en": "kacchi biryani", "confidence": 0.9}]})
    routes = {TEXT_EN: Route("lite", ("gpt-oss-20b",), ("gpt-oss-120b",))}
    r = Router(routes, {"lite": quota_model("lite"), "gpt-oss-20b": good, "gpt-oss-120b": good})
    perceiver = RoutedPerceiver(r, load_prompt(Settings(_env_file=None).prompts_dir, "meal-perception"), 5.0,
                                perception_check(knowledge))
    explainer = EscalationExplainer()
    flow = MealCheckFlow(knowledge, perceiver, explainer, Scrubber(), store, screener=FixedScreener())
    settings = Settings(_env_file=None, supabase_url=SUPABASE_URL, seeds_dir=FIXTURE_SEEDS)
    services = Services(settings, knowledge, store, SupabaseVerifier(SUPABASE_URL, jwks_client=issuer.jwks_client()), flow,
                        router=r)
    with TestClient(create_app(services)) as c:
        body = c.post("/v1/meal-checks", data={"text": "we had kacchi biryani"}, headers=auth(issuer)).text
        health = c.get("/v1/health").json()
    evts = dict(events(body))
    trace = evts["explanation"]["trace"]
    route = trace["perception"]["route"]
    assert route["task"] == TEXT_EN and route["model"] == "gpt-oss-20b"
    assert [(a["model"], a["outcome"], a["reason"]) for a in route["attempts"]] == [
        ("lite", "error", "quota"), ("gpt-oss-20b", "ok", "")]
    assert trace["verdict"]["method"] == "engine"  # the verdict never comes from a model
    assert trace["screen"] == {"model": "prompt-guard", "score": 0.0004, "flagged": False, "ms": 12}
    # The guard rejected the first explanation, so the second attempt went to the stronger model.
    assert explainer.escalations == [False, True]
    assert explainer.avoided == [(), ("lite",)]  # the retry is told which model's draft was rejected
    assert trace["explanation"]["guard_problems"]
    assert trace["explanation"]["model"] == "big" and trace["explanation"]["guard_retries"] >= 1
    assert [x["model"] for x in trace["explanation"]["routes"]] == ["lite", "big"]
    assert evts["explanation"]["source"] == "model"
    # The quota failure is remembered and visible on /v1/health.
    assert health["route_health"]["lite"]["cooling"] == "quota"
    assert health["routes"][TEXT_EN]["first"] == "lite"


def test_prompt_guard_failure_is_skipped():
    guard = PromptGuard("key", url="http://127.0.0.1:9/never", timeout_s=0.5)
    assert run(guard.screen("two singara and tea")) is None


# ---------------------------------------------------------------- token counting


class _Usage:
    def __init__(self, i: int, o: int):
        self.input_tokens, self.output_tokens = i, o


class _Result:
    def __init__(self, i: int, o: int):
        self._u = _Usage(i, o)

    def usage(self):
        return self._u


def test_router_records_tokens_per_attempt_and_in_total():
    from happygut_api.router import note_usage

    async def call(model):
        note_usage(_Result(*model))
        return model

    r = Router({EXPLAIN: Route("a", (), ("b",))}, {"a": (100, 20), "b": (300, 50)})
    routed = asyncio.run(r.run(EXPLAIN, call, quality=lambda out: "weak" if out == (100, 20) else None))
    trace = routed.trace()
    assert [(a["model"], a["tokens_in"], a["tokens_out"]) for a in trace["attempts"]] == [("a", 100, 20), ("b", 300, 50)]
    assert (trace["tokens_in"], trace["tokens_out"]) == (400, 70)  # the weak first answer still cost tokens


def test_note_usage_outside_a_route_or_without_usage_is_harmless():
    from happygut_api.router import note_usage

    note_usage(_Result(5, 5))  # no attempt in progress

    async def call(model):
        note_usage(object())  # a fake without usage(): counted as 0
        return "ok"

    routed = asyncio.run(Router({EXPLAIN: Route("a")}, {"a": 1}).run(EXPLAIN, call))
    assert routed.trace()["tokens_in"] == 0
