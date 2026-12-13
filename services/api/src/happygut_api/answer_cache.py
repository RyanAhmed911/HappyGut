"""Answer cache: a model answer that passed its checks is reused when exactly the same request comes again.

It covers reading a meal (the same words or photo) and Ask HappyGut (the plan, and the answer for the same person,
question and facts). Meal explanations have their own cache, ``explain_cache.py``, with the same rules.

The kinds of caching that save tokens in HappyGut (evals/TOKENS.md, evals/CACHE.md):

- **Provider prompt cache.** Groq (gpt-oss) and Gemini reuse the start of a request they have just seen at a lower
  price. Our prompts put the fixed rules first and the request's data last (``Prompt.parts``) so that start repeats.
  The providers decide and report it; ``router.note_usage`` records the cached tokens.
- **Explanation cache** (``explain_cache.py``). The same evidence packet in the same language: the earlier
  explanation is reused, after the guard checks it again.
- **This cache.** The same words typed again, the same photo again, or the same Ask HappyGut question with the same
  facts: the earlier answer is reused and no model is called (0 tokens). The key is a hash of everything the model
  would have seen, including the prompt version, so a new prompt, a changed knowledge base or a different diary misses.

Only answers that passed their checks are stored (a confident meal reading, the Ask HappyGut answer check), and a
stored Ask answer is checked again before it is reused. Entries live in this process's memory only, never on disk, and
expire after ``ttl_s``. The least recently used entry is dropped when the cache is full. Keys are SHA-256 hashes,
so the cache holds no typed text as a key; values are model outputs (dish names, explanations, answers).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


def cache_key(*parts: Any) -> str:
    """A stable hash of the parts (JSON, sorted keys). Bytes (a photo) are hashed first."""
    norm = [hashlib.sha256(p).hexdigest() if isinstance(p, (bytes, bytearray)) else p for p in parts]
    raw = json.dumps(norm, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cached_route(task: str, model: str) -> dict:
    """The router trace for an answer taken from the cache: no model was called, so no attempts and no tokens."""
    return {"task": task, "model": model, "weak": None, "cached": True, "tokens_in": 0, "tokens_out": 0,
            "tokens_cached": 0, "attempts": []}


@dataclass
class AnswerCache:
    max_items: int = 512
    ttl_s: float = 24 * 3600
    clock: Callable[[], float] = time.time
    _items: OrderedDict[str, tuple[float, Any]] = field(default_factory=OrderedDict)
    hits: dict[str, int] = field(default_factory=dict)
    misses: dict[str, int] = field(default_factory=dict)

    def get(self, kind: str, key: str) -> Any | None:
        item = self._items.get(key)
        if item is not None and self.clock() - item[0] > self.ttl_s:
            del self._items[key]
            item = None
        if item is None:
            self.misses[kind] = self.misses.get(kind, 0) + 1
            return None
        self._items.move_to_end(key)
        self.hits[kind] = self.hits.get(kind, 0) + 1
        return item[1]

    def put(self, key: str, value: Any) -> None:
        if self.max_items <= 0:
            return
        self._items[key] = (self.clock(), value)
        self._items.move_to_end(key)
        while len(self._items) > self.max_items:
            self._items.popitem(last=False)

    def forget(self, key: str) -> None:
        self._items.pop(key, None)

    def stats(self) -> dict:
        return {"size": len(self._items), "max_items": self.max_items, "ttl_s": self.ttl_s,
                "hits": dict(self.hits), "misses": dict(self.misses)}
