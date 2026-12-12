"""Prompt-injection screen for typed text: a small classifier model (Llama Prompt Guard 2 on Groq).

It is a second opinion, not a gate. Prompt Guard 2 doesn't list Bangla among its languages, and our
own defences already hold (the text sits inside <user_text> tags, the output must match a schema and
the verdict comes from the engine). So a high score is logged and shown in "How this answer was
made"; it never blocks a meal check, and a failed call is simply skipped.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

import httpx

log = logging.getLogger("happygut.screen")

GROQ_CHAT = "https://api.groq.com/openai/v1/chat/completions"
MAX_CHARS = 2000  # the classifier reads 512 tokens; a meal description is far shorter


@dataclass(frozen=True)
class Screen:
    model: str
    score: float  # probability that the text is a prompt attack
    flagged: bool
    ms: int = 0

    def as_dict(self) -> dict:
        return {"model": self.model, "score": round(self.score, 4), "flagged": self.flagged, "ms": self.ms}


class Screener(Protocol):
    async def screen(self, text: str) -> Screen | None: ...


class PromptGuard:
    def __init__(self, api_key: str, model: str = "meta-llama/llama-prompt-guard-2-86m", threshold: float = 0.9,
                 timeout_s: float = 4.0, url: str = GROQ_CHAT):
        self.api_key, self.model, self.threshold, self.timeout_s, self.url = api_key, model, threshold, timeout_s, url

    async def screen(self, text: str) -> Screen | None:
        import time

        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.timeout_s) as client:
                r = await client.post(self.url, headers={"Authorization": f"Bearer {self.api_key}"},
                                      json={"model": self.model, "messages": [{"role": "user", "content": text[:MAX_CHARS]}]})
                r.raise_for_status()
                score = float(r.json()["choices"][0]["message"]["content"].strip())
        except Exception as exc:  # the screen is optional: skip it on any failure
            log.info("injection screen skipped: %s", type(exc).__name__)
            return None
        ms = round((time.perf_counter() - started) * 1000)
        return Screen(self.model, score, score >= self.threshold, ms)
