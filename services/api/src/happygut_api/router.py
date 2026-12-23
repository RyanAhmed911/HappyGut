"""Model router: each AI task goes to the model that suits it, and every choice is recorded with a reason.

A route has three parts (docs/research/ai-additions-plan.md §2):

- **first**: the model picked for the task (fast and cheap where the task allows it);
- **fallbacks**: tried in order when a model *fails* (quota, overload, timeout, unusable output);
- **escalation**: tried when a model *answers but the answer is weak* (no dish recognised, citations
  that fail the guard), because a stronger model is worth its scarcer quota only then.

The router also remembers which models are out of quota or overloaded and skips them until they
recover, so a demo with many people doesn't spend seconds on a model that is known to be down.
Verdicts, red flags and stricture rules never go through here: the engine decides them.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Generic, TypeVar
from zoneinfo import ZoneInfo

log = logging.getLogger("happygut.router")

T = TypeVar("T")

# Task ids. Each has a short reason code the app turns into words (Bangla and English) on the verdict card.
PHOTO = "perceive_photo"
TEXT_EN = "perceive_text_en"
TEXT_BN = "perceive_text_bn"
EXPLAIN = "explain"
ASK_PLAN = "ask_plan"  # Ask HappyGut: which tool answers the question (assistant.py)
ASK_ANSWER = "ask_answer"  # Ask HappyGut: the answer, worded from the tool's facts
INGREDIENTS = "dish_ingredients"  # what a dish we have no recipe for is usually made of (estimates.py)
TASKS = (PHOTO, TEXT_EN, TEXT_BN, EXPLAIN, ASK_PLAN, ASK_ANSWER, INGREDIENTS)

PACIFIC = ZoneInfo("America/Los_Angeles")  # Google's daily quotas reset at midnight Pacific time
_BANGLA = re.compile(r"[ঀ-৿]")
_LATIN = re.compile(r"[A-Za-z]")


# Tokens used by the model call that is running now: [input, output, input read from the provider's prompt cache].
# A call reports its run's usage with note_usage(), and the router copies it onto that attempt, so every trace says
# how many tokens each model call took and how many of its input tokens the provider served from its cache.
_tokens: ContextVar[list[int] | None] = ContextVar("happygut_tokens", default=None)


def note_usage(result: object) -> None:
    """Record a Pydantic-AI run's token usage (input, output, cached input) for the attempt in progress. Safe outside
    the router. Cached input tokens are part of the input count (Pydantic-AI's convention), billed at a lower price."""
    box = _tokens.get()
    if box is None:
        return
    try:
        u = result.usage  # type: ignore[attr-defined]  # a property in Pydantic-AI 2.66+, a method before
        u = u if hasattr(u, "input_tokens") else u()  # the property's value can also be called (deprecated)
    except Exception:  # an output without usage (a test fake) counts as unmeasured
        return
    box[0] += int(getattr(u, "input_tokens", 0) or 0)
    box[1] += int(getattr(u, "output_tokens", 0) or 0)
    box[2] += int(getattr(u, "cache_read_tokens", 0) or 0)


@dataclass(frozen=True)
class Route:
    first: str
    fallbacks: tuple[str, ...] = ()
    escalation: tuple[str, ...] = ()

    def models(self) -> list[str]:
        return list(dict.fromkeys(m for m in (self.first, *self.fallbacks, *self.escalation) if m))


@dataclass(frozen=True)
class Attempt:
    model: str
    role: str  # first | fallback | escalation
    outcome: str  # ok | weak | error | skipped
    reason: str = ""  # weak: why; error: kind (quota, overloaded, timeout, output, other); skipped: cooling
    ms: int = 0
    tokens_in: int = 0  # 0 when the provider reported no usage (or the call failed before answering)
    tokens_out: int = 0
    tokens_cached: int = 0  # input tokens the provider read from its prompt cache (included in tokens_in)

    def as_dict(self) -> dict:
        return {"model": self.model, "role": self.role, "outcome": self.outcome, "reason": self.reason, "ms": self.ms,
                "tokens_in": self.tokens_in, "tokens_out": self.tokens_out, "tokens_cached": self.tokens_cached}


@dataclass
class Routed(Generic[T]):
    output: T
    model: str
    task: str
    attempts: list[Attempt]
    weak: str | None = None  # set when every model's answer was weak and the best one is returned anyway

    def tokens(self) -> tuple[int, int]:
        """Input and output tokens over every attempt, including weak answers and failed calls that reported usage."""
        return sum(a.tokens_in for a in self.attempts), sum(a.tokens_out for a in self.attempts)

    def trace(self) -> dict:
        tin, tout = self.tokens()
        return {"task": self.task, "model": self.model, "weak": self.weak, "tokens_in": tin, "tokens_out": tout,
                "tokens_cached": sum(a.tokens_cached for a in self.attempts),
                "attempts": [a.as_dict() for a in self.attempts]}


class RouteFailed(Exception):
    """Every model on the route failed. Carries the attempts for the trace."""

    def __init__(self, task: str, attempts: list[Attempt], errors: list[BaseException]):
        self.task, self.attempts, self.errors = task, attempts, errors
        super().__init__(f"{task}: no model answered ({', '.join(f'{a.model}={a.reason}' for a in attempts) or 'none configured'})")


def text_task(text: str | None) -> str:
    """Typed Bangla goes to the Bangla route, anything else to the English one. Judged by script, not the UI language."""
    if not text:
        return TEXT_EN
    bangla, latin = len(_BANGLA.findall(text)), len(_LATIN.findall(text))
    return TEXT_BN if bangla > latin else TEXT_EN


def error_kind(exc: BaseException) -> str:
    """quota | overloaded | timeout | output | other, from a provider or Pydantic-AI error."""
    subs = getattr(exc, "exceptions", None)
    if subs:
        return error_kind(subs[-1])
    name = type(exc).__name__
    status = getattr(exc, "status_code", None)
    text = f"{exc} {getattr(exc, 'body', '')}".lower()
    if status == 429 or "resource_exhausted" in text or "rate limit" in text or "quota" in text:
        return "quota"
    if status in (500, 502, 503, 504) or "unavailable" in text or "overloaded" in text or "high demand" in text:
        return "overloaded"
    if "timeout" in name.lower() or "timed out" in text or "deadline" in text:
        return "timeout"
    if "UnexpectedModelBehavior" in name or "ValidationError" in name or "output" in text and "valid" in text:
        return "output"
    return "other"


def _daily(exc: BaseException) -> bool:
    text = f"{exc} {getattr(exc, 'body', '')}".lower()
    return "perday" in text.replace(" ", "").replace("_", "") or "per day" in text or "(rpd)" in text or "daily" in text


class Health:
    """Which models to skip for now. A daily quota cools until Google's reset (midnight Pacific); a per-minute
    quota for a minute; an overloaded or slow model for 30 seconds."""

    def __init__(self, clock: Callable[[], float] = time.time):
        self.clock = clock
        self.cool_until: dict[str, float] = {}
        self.why: dict[str, str] = {}
        self.counts: dict[str, dict[str, int]] = {}

    def available(self, model: str) -> bool:
        return self.clock() >= self.cool_until.get(model, 0.0)

    def record(self, model: str, outcome: str) -> None:
        c = self.counts.setdefault(model, {})
        c[outcome] = c.get(outcome, 0) + 1

    def failed(self, model: str, exc: BaseException) -> str:
        kind = error_kind(exc)
        now = self.clock()
        if kind == "quota":
            if _daily(exc):
                reset = datetime.fromtimestamp(now, PACIFIC).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
                until = reset.timestamp()
            else:
                until = now + 60
        elif kind in ("overloaded", "timeout"):
            until = now + 30
        else:
            until = 0.0
        if until > now:
            self.cool_until[model] = max(self.cool_until.get(model, 0.0), until)
            self.why[model] = kind
        self.record(model, kind)
        return kind

    def status(self) -> dict[str, dict]:
        now = self.clock()
        names = set(self.counts) | set(self.cool_until)
        return {m: {"available": self.available(m), "cooling": self.why.get(m) if not self.available(m) else None,
                    "seconds_left": max(0, round(self.cool_until.get(m, 0) - now)), "counts": dict(self.counts.get(m, {}))}
                for m in sorted(names)}


@dataclass
class Router:
    """Runs a call along a task's route. ``models`` maps a model name to whatever the caller needs to call it."""

    routes: dict[str, Route]
    models: dict[str, object]
    health: Health = field(default_factory=Health)

    def route(self, task: str) -> Route | None:
        return self.routes.get(task)

    def describe(self) -> dict:
        """The routing table for /v1/health and the transparency page: models usable now, per task."""
        out = {}
        for task, r in self.routes.items():
            out[task] = {
                "first": r.first if r.first in self.models else None,
                "fallbacks": [m for m in r.fallbacks if m in self.models],
                "escalation": [m for m in r.escalation if m in self.models],
            }
        return out

    async def run(self, task: str, call: Callable[[object], Awaitable[T]],
                  quality: Callable[[T], str | None] | None = None, escalate: bool = False,
                  avoid: tuple[str, ...] = ()) -> Routed[T]:
        """``quality`` returns a reason when an answer is weak (None = good). ``escalate=True`` starts with the
        escalation models, for a second attempt after the caller found the first answer unusable; ``avoid`` names
        the model that wrote that answer, so the second attempt goes to a different one."""
        r = self.routes.get(task)
        if r is None:
            raise RouteFailed(task, [], [])
        attempts: list[Attempt] = []
        errors: list[BaseException] = []
        tried: set[str] = set(avoid)
        best: tuple[T, str, str] | None = None  # (output, model, weak reason)

        async def attempt(name: str, role: str) -> tuple[T, str | None] | None:
            tried.add(name)
            if name not in self.models:
                return None
            if not self.health.available(name):
                attempts.append(Attempt(name, role, "skipped", "cooling"))
                return None
            started = time.perf_counter()
            box = [0, 0, 0]
            token = _tokens.set(box)
            try:
                out = await call(self.models[name])
            except Exception as exc:  # any failure moves on to the next model
                kind = self.health.failed(name, exc)
                attempts.append(Attempt(name, role, "error", kind, round((time.perf_counter() - started) * 1000), *box))
                errors.append(exc)
                log.info("route %s: %s failed (%s)", task, name, kind)
                return None
            finally:
                _tokens.reset(token)
            ms = round((time.perf_counter() - started) * 1000)
            weak = quality(out) if quality else None
            self.health.record(name, "weak" if weak else "ok")
            attempts.append(Attempt(name, role, "weak" if weak else "ok", weak or "", ms, *box))
            return out, weak

        primary = [] if escalate else [(r.first, "first"), *((m, "fallback") for m in r.fallbacks)]
        for name, role in primary:
            if not name or name in tried:
                continue
            got = await attempt(name, role)
            if got is None:
                continue
            out, weak = got
            if weak is None:
                return Routed(out, name, task, attempts)
            best = (out, name, weak)
            break  # a weak answer goes to a stronger model, not to the next fallback

        for name in r.escalation:
            if not name or name in tried:
                continue
            got = await attempt(name, "escalation")
            if got is None:
                continue
            out, weak = got
            if weak is None:
                return Routed(out, name, task, attempts)
            best = best or (out, name, weak)

        if escalate:  # nothing stronger answered well: fall back to the normal route rather than fail
            for name, role in [(r.first, "first"), *((m, "fallback") for m in r.fallbacks)]:
                if not name or name in tried:
                    continue
                got = await attempt(name, role)
                if got is None:
                    continue
                out, weak = got
                if weak is None:
                    return Routed(out, name, task, attempts)
                best = best or (out, name, weak)

        if best is not None:
            out, name, weak = best
            return Routed(out, name, task, attempts, weak=weak)
        raise RouteFailed(task, attempts, errors)
