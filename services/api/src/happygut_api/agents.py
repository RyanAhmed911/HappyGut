"""Perception and explanation agents (Pydantic-AI). They perceive and explain; they never decide.

Each agent runs on a primary model with a fallback (FallbackModel), so a free-tier quota
running out doesn't stop the flow (spec 002 FR-012).
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, Literal, Protocol, TypeVar

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")

from pydantic import BaseModel, Field  # noqa: E402
from pydantic_ai import Agent, BinaryContent  # noqa: E402
from pydantic_ai.models import Model  # noqa: E402
from pydantic_ai.models.fallback import FallbackModel  # noqa: E402

from . import router  # noqa: E402
from .images import CleanImage  # noqa: E402
from .prompts import Prompt  # noqa: E402
from .router import Router  # noqa: E402

T = TypeVar("T")

LANGUAGE_NAMES = {"bn": "Bangla (Bengali script)", "en": "English"}
DIAGNOSIS_TEXT = {"CD": "Crohn's disease", "UC": "ulcerative colitis"}


# ---------------------------------------------------------------- outputs

class PerceivedItem(BaseModel):
    name_en: str = Field(min_length=1, max_length=80)
    name_bn: str | None = Field(default=None, max_length=80)
    confidence: float = Field(ge=0.0, le=1.0)
    preparation: str | None = Field(default=None, max_length=60)
    portion: Literal["small", "medium", "large"] | None = None


class Perception(BaseModel):
    is_food: bool
    items: list[PerceivedItem] = Field(default_factory=list, max_length=12)
    label_text: str | None = Field(default=None, max_length=2000)
    clarifying_question: str | None = Field(default=None, max_length=200)


class DishExplanation(BaseModel):
    dish_id: str
    text: str = Field(min_length=1, max_length=600)
    cited_ids: list[str] = Field(default_factory=list)


class Explanation(BaseModel):
    dishes: list[DishExplanation]
    summary: str = Field(min_length=1, max_length=300)


@dataclass(frozen=True)
class AgentRun(Generic[T]):
    output: T
    model: str
    prompt: str  # "<id>@v<N>"
    route: dict | None = None  # the router's trace: task, models tried, why (router.Routed.trace)


class Perceiver(Protocol):
    async def perceive(self, *, text: str | None, image: CleanImage | None, lang: str) -> AgentRun[Perception]: ...


class Explainer(Protocol):
    # escalate=True: the previous explanation failed the guard, so start with the stronger model.
    async def explain(self, *, packet: dict, lang: str, diagnosis: str, escalate: bool = False,
                      avoid: tuple[str, ...] = ()) -> AgentRun[Explanation]: ...


# ---------------------------------------------------------------- errors

def describe_error(exc: BaseException) -> str:
    """One readable line per failed model, with the provider's own message (no keys in it)."""
    subs = getattr(exc, "exceptions", None)
    if subs:
        return " | ".join(describe_error(e) for e in subs)
    parts = [type(exc).__name__]
    if model := getattr(exc, "model_name", None):
        parts.append(f"[{model}]")
    if status := getattr(exc, "status_code", None):
        parts.append(f"HTTP {status}")
    body = getattr(exc, "body", None)
    message = ""
    if isinstance(body, dict):
        err = body.get("error", body)
        message = str(err.get("message", err)) if isinstance(err, dict) else str(err)
    elif isinstance(body, str) and body:
        message = body
    message = " ".join((message or str(exc)).split())
    return f"{' '.join(parts)}: {message[:400]}"


# ---------------------------------------------------------------- models

def gemini_provider(api_key: str, base_url: str = ""):
    """Google AI Studio on the v1beta API: google-genai 3 defaults to v1, where the "-latest" aliases don't exist."""
    from google.genai import Client
    from google.genai.types import HttpOptions
    from pydantic_ai.providers.google import GoogleProvider

    from .model_catalog import GEMINI_API_VERSION

    options = HttpOptions(api_version=GEMINI_API_VERSION, **({"base_url": base_url} if base_url else {}))
    return GoogleProvider(client=Client(vertexai=False, api_key=api_key, http_options=options))


def is_google(name: str) -> bool:
    """Gemini and Gemma both run on the Google AI Studio key."""
    return name.startswith(("gemini", "gemma"))


def single_model(name: str, gemini_api_key: str, groq_api_key: str, gemini_base_url: str = "") -> Model | None:
    """One model by name: Gemini and Gemma on Google AI Studio, everything else on Groq. None without its key."""
    if not name:
        return None
    if is_google(name):
        if not gemini_api_key:
            return None
        from pydantic_ai.models.google import GoogleModel

        return GoogleModel(name, provider=gemini_provider(gemini_api_key, gemini_base_url))
    if not groq_api_key:
        return None
    from pydantic_ai.models.groq import GroqModel
    from pydantic_ai.providers.groq import GroqProvider

    return GroqModel(name, provider=GroqProvider(api_key=groq_api_key))


def build_model(names: list[str], gemini_api_key: str, groq_api_key: str, gemini_base_url: str = "") -> Model:
    """A fallback chain over ``names`` (used by the diagnose tool and when the router is off). Names without a key are skipped."""
    models = [m for name in names if (m := single_model(name, gemini_api_key, groq_api_key, gemini_base_url))]
    if not models:
        raise RuntimeError(f"no usable model among {names}: set GEMINI_API_KEY and/or GROQ_API_KEY")
    # Fall back on any failure of a model (HTTP error, quota, timeout, unusable output), not only HTTP errors.
    return models[0] if len(models) == 1 else FallbackModel(*models, fallback_on=(Exception,))


# ---------------------------------------------------------------- agents

def explanation_parts(prompt: Prompt, packet: dict, lang: str, diagnosis: str) -> tuple[str, str]:
    """(instructions, message) for the explanation. With a v3+ prompt the instructions are the same for every meal of a
    diagnosis and language (provider prompt cache) and the evidence packet is the message; older prompts keep it all in
    the instructions."""
    instructions, message = prompt.parts(
        packet=json.dumps(packet, ensure_ascii=False, indent=1),
        language_name=LANGUAGE_NAMES[lang],
        diagnosis_text=DIAGNOSIS_TEXT.get(diagnosis, "inflammatory bowel disease"),
    )
    return instructions, message or "Write the explanation."


class PydanticPerceiver:
    def __init__(self, model: Model, prompt: Prompt, timeout_s: float = 20.0):
        self.model, self.prompt, self.timeout_s = model, prompt, timeout_s
        self.agent = Agent(output_type=Perception, retries=1)

    async def perceive(self, *, text: str | None, image: CleanImage | None, lang: str) -> AgentRun[Perception]:
        content: list = []
        if text:
            content.append(f"<user_text>\n{text}\n</user_text>")
        if image is not None:
            content.append(BinaryContent(data=image.data, media_type=image.media_type))
        if not content:
            raise ValueError("perception needs text or an image")
        result = await self.agent.run(
            content,
            model=self.model,
            instructions=self.prompt.render(language=LANGUAGE_NAMES[lang]),
            # Each model attempt gets its own time limit, so a slow first model still leaves time for the fallback.
            model_settings={"temperature": self.prompt.temperature, "timeout": self.timeout_s},
            timeout=self.timeout_s * 2.5,
        )
        return AgentRun(result.output, result.response.model_name or "unknown", self.prompt.ref)


class PydanticExplainer:
    def __init__(self, model: Model, prompt: Prompt, timeout_s: float = 20.0):
        self.model, self.prompt, self.timeout_s = model, prompt, timeout_s
        self.agent = Agent(output_type=Explanation, retries=1)

    async def explain(self, *, packet: dict, lang: str, diagnosis: str, escalate: bool = False,
                      avoid: tuple[str, ...] = ()) -> AgentRun[Explanation]:
        instructions, message = explanation_parts(self.prompt, packet, lang, diagnosis)
        result = await self.agent.run(
            message,
            model=self.model,
            instructions=instructions,
            model_settings={"temperature": self.prompt.temperature, "timeout": self.timeout_s},
            timeout=self.timeout_s * 2.5,
        )
        return AgentRun(result.output, result.response.model_name or "unknown", self.prompt.ref)


# ---------------------------------------------------------------- routed agents

PerceptionCheck = Callable[[Perception, bool], "str | None"]  # (output, is_photo) -> weak reason or None


class RoutedPerceiver:
    """Perception through the router: photos and typed text (by script) take different routes, and a weak
    reading (no known dish recognised) goes to a stronger model."""

    def __init__(self, router: Router, prompt: Prompt, timeout_s: float = 20.0, check: PerceptionCheck | None = None):
        self.router, self.prompt, self.timeout_s, self.check = router, prompt, timeout_s, check
        self.agent = Agent(output_type=Perception, retries=1)

    async def perceive(self, *, text: str | None, image: CleanImage | None, lang: str) -> AgentRun[Perception]:
        content: list = []
        if text:
            content.append(f"<user_text>\n{text}\n</user_text>")
        if image is not None:
            content.append(BinaryContent(data=image.data, media_type=image.media_type))
        if not content:
            raise ValueError("perception needs text or an image")
        is_photo = image is not None
        task = router.PHOTO if is_photo else router.text_task(text)

        async def call(model: Model) -> Perception:
            result = await self.agent.run(
                content, model=model, instructions=self.prompt.render(language=LANGUAGE_NAMES[lang]),
                model_settings={"temperature": self.prompt.temperature, "timeout": self.timeout_s},
                timeout=self.timeout_s * 1.5,
            )
            router.note_usage(result)
            return result.output

        quality = (lambda p: self.check(p, is_photo)) if self.check else None
        routed = await self.router.run(task, call, quality)
        return AgentRun(routed.output, routed.model, self.prompt.ref, routed.trace())


class RoutedExplainer:
    """Explanation through the router. A second call with ``escalate=True`` (after the guard rejected the first
    answer) starts with the stronger model."""

    def __init__(self, router: Router, prompt: Prompt, timeout_s: float = 20.0):
        self.router, self.prompt, self.timeout_s = router, prompt, timeout_s
        self.agent = Agent(output_type=Explanation, retries=1)

    async def explain(self, *, packet: dict, lang: str, diagnosis: str, escalate: bool = False,
                      avoid: tuple[str, ...] = ()) -> AgentRun[Explanation]:
        instructions, message = explanation_parts(self.prompt, packet, lang, diagnosis)

        async def call(model: Model) -> Explanation:
            result = await self.agent.run(
                message, model=model, instructions=instructions,
                model_settings={"temperature": self.prompt.temperature, "timeout": self.timeout_s},
                timeout=self.timeout_s * 1.5,
            )
            router.note_usage(result)
            return result.output

        routed = await self.router.run(router.EXPLAIN, call, escalate=escalate, avoid=avoid)
        return AgentRun(routed.output, routed.model, self.prompt.ref, routed.trace())


class Unavailable:
    """Stands in when no model key is configured. Typed text still works (dish names are matched
    directly and the explanation comes from the cited template); photos report an error."""

    async def perceive(self, *, text: str | None, image: CleanImage | None, lang: str) -> AgentRun[Perception]:
        raise RuntimeError("no perception model configured")

    async def explain(self, *, packet: dict, lang: str, diagnosis: str, escalate: bool = False,
                      avoid: tuple[str, ...] = ()) -> AgentRun[Explanation]:
        raise RuntimeError("no explanation model configured")
