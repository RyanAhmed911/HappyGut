"""Exact-match cache for meal explanations: the same evidence in the same language never pays for a second call.

The key is a SHA-256 of what the explanation model would receive: the prompt version, the language, the diagnosis
and the evidence packet (dishes, component levels, Rule Cards, the paper quote, and the person's pattern counts and
probabilities). The packet holds no name, no typed text and no identifier (``evidence.packet``), and an
explanation is written only from it, so two requests with the same key get the same kind of answer whoever sends
them. When anything in the evidence changes (a new diary entry moves a pattern's count, a different disease state,
a new prompt version), the key changes and the model is asked again.

Only explanations that passed the output guard are stored, and a cached one goes through the guard again before it
is shown. Entries live in this process's memory only (nothing is written to disk), expire after ``ttl_s`` and are
dropped oldest-first beyond ``capacity``. Measured on a replay of simulated patients in ``evals/CACHE.md``.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

from .agents import Explanation


@dataclass(frozen=True)
class Cached:
    explanation: Explanation
    model: str
    prompt: str
    tokens: int  # input + output tokens the original call used: what each hit saves
    stored_at: float


def cache_key(prompt: str, lang: str, diagnosis: str, packet: dict) -> str:
    body = json.dumps({"prompt": prompt, "lang": lang, "diagnosis": diagnosis, "packet": packet},
                      ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


class ExplanationCache:
    def __init__(self, capacity: int = 1000, ttl_s: float = 7 * 86400, clock: Callable[[], float] = time.time):
        self.capacity, self.ttl_s, self.clock = capacity, ttl_s, clock
        self._items: OrderedDict[str, Cached] = OrderedDict()
        self.hits = self.misses = self.tokens_saved = 0

    def get(self, key: str) -> Cached | None:
        item = self._items.get(key)
        if item is not None and self.clock() - item.stored_at > self.ttl_s:
            del self._items[key]
            item = None
        if item is None:
            self.misses += 1
            return None
        self._items.move_to_end(key)
        self.hits += 1
        self.tokens_saved += item.tokens
        return item

    def put(self, key: str, explanation: Explanation, model: str, prompt: str, tokens: int) -> None:
        self._items[key] = Cached(explanation, model, prompt, tokens, self.clock())
        self._items.move_to_end(key)
        while len(self._items) > self.capacity:
            self._items.popitem(last=False)

    def stats(self) -> dict:
        asked = self.hits + self.misses
        return {"entries": len(self._items), "capacity": self.capacity, "ttl_hours": round(self.ttl_s / 3600),
                "hits": self.hits, "misses": self.misses, "hit_rate": round(self.hits / asked, 3) if asked else None,
                "tokens_saved": self.tokens_saved}
