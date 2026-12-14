"""Sliding-window limits: failed sign-ins and model-backed requests, kept in this process's memory.

Two problems they solve (docs/02-architecture.md AR24):

- **Lock-out by a stranger.** Counting wrong passwords per account alone let anyone lock a test account (or the docs
  admin) for everyone by typing a wrong password a few times. Failures are now counted per account *and visitor*, so a
  visitor mostly locks themselves out. A higher per-account ceiling still slows guessing from many addresses, and a
  per-visitor ceiling stops one address trying many accounts.
- **Spent quotas.** Meal checks and Ask HappyGut call free-tier models. A per-person, per-visitor limit keeps one
  visitor from using up the day's quota for everyone else on a shared test account.

The visitor is the client address (``client_ip``). Behind a proxy it comes from ``X-Forwarded-For``, which a client
can fake, so it narrows who is affected rather than proving identity; the per-account ceilings hold regardless.
Long random passwords are what actually stop guessing (see ``demo.TestAccounts``).
"""

from __future__ import annotations

import ipaddress
import time
from collections import OrderedDict, deque
from collections.abc import Callable, Hashable
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SlidingWindow:
    """At most ``limit`` events per key within ``window_s`` seconds. Memory is bounded by ``max_keys``."""

    limit: int
    window_s: float
    max_keys: int = 10_000
    clock: Callable[[], float] = time.monotonic
    _events: OrderedDict[Hashable, deque[float]] = field(default_factory=OrderedDict)

    def _recent(self, key: Hashable) -> deque[float]:
        events = self._events.get(key)
        if events is None:
            return deque()
        cutoff = self.clock() - self.window_s
        while events and events[0] <= cutoff:
            events.popleft()
        if not events:
            del self._events[key]
        return events

    def count(self, key: Hashable) -> int:
        return len(self._recent(key))

    def full(self, key: Hashable) -> bool:
        """True when the key has used its limit (a limit of 0 or less means no limit)."""
        return self.limit > 0 and self.count(key) >= self.limit

    def add(self, key: Hashable) -> None:
        if self.limit <= 0:
            return
        events = self._recent(key)
        if key not in self._events:
            self._events[key] = events
        events.append(self.clock())
        self._events.move_to_end(key)
        while len(self._events) > self.max_keys:  # drop the key used least recently
            self._events.popitem(last=False)

    def retry_after(self, key: Hashable) -> int:
        """Seconds until the oldest event in the window expires (at least 1)."""
        events = self._recent(key)
        if not events:
            return 1
        return max(1, int(events[0] + self.window_s - self.clock()) + 1)

    def clear(self, key: Hashable) -> None:
        self._events.pop(key, None)

    def reset(self) -> None:
        self._events.clear()


def client_ip(request: Any) -> str:
    """The visitor's address: the first X-Forwarded-For entry when it is a valid IP (set by the proxy in front of the
    server), else the socket's peer address. Fakeable behind some proxies; use it to narrow, never to authorise."""
    forwarded = request.headers.get("x-forwarded-for", "") if request is not None else ""
    first = forwarded.split(",")[0].strip()
    if first:
        try:
            return str(ipaddress.ip_address(first))
        except ValueError:
            pass
    client = getattr(request, "client", None)
    return getattr(client, "host", None) or "unknown"


@dataclass
class FailedSignIns:
    """Wrong passwords: per account and visitor (the lock most people see), per account overall (a ceiling against
    guessing from many addresses) and per visitor overall (one address trying many accounts)."""

    per_visitor: int = 8
    per_account: int = 100
    per_address: int = 30
    window_s: float = 300
    clock: Callable[[], float] = time.monotonic

    def __post_init__(self) -> None:
        self._pair = SlidingWindow(self.per_visitor, self.window_s, clock=self.clock)
        self._account = SlidingWindow(self.per_account, self.window_s, clock=self.clock)
        self._address = SlidingWindow(self.per_address, self.window_s, clock=self.clock)

    def locked(self, account: str, ip: str) -> bool:
        return self._pair.full((account, ip)) or self._account.full(account) or self._address.full(ip)

    def failed(self, account: str, ip: str) -> None:
        self._pair.add((account, ip))
        self._account.add(account)
        self._address.add(ip)

    def succeeded(self, account: str, ip: str) -> None:
        self._pair.clear((account, ip))

    def reset(self) -> None:
        for w in (self._pair, self._account, self._address):
            w.reset()


@dataclass
class UsageLimits:
    """Model-backed requests (meal checks, Ask HappyGut) per hour: per person and visitor, and per person overall
    (several judges can share one test account). 0 turns a limit off."""

    per_visitor: int = 60
    per_person: int = 300
    window_s: float = 3600
    clock: Callable[[], float] = time.monotonic

    def __post_init__(self) -> None:
        self._pair = SlidingWindow(self.per_visitor, self.window_s, clock=self.clock)
        self._person = SlidingWindow(self.per_person, self.window_s, clock=self.clock)

    def take(self, person: str, ip: str) -> int:
        """Count one request; return 0 if allowed, else the seconds to wait (nothing is counted then)."""
        for window, key in ((self._pair, (person, ip)), (self._person, person)):
            if window.full(key):
                return window.retry_after(key)
        self._pair.add((person, ip))
        self._person.add(person)
        return 0

    def reset(self) -> None:
        self._pair.reset()
        self._person.reset()
