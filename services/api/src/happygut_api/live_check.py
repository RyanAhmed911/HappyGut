"""Smoke test of the live app: run it before a demo, not in CI.

    cd services/api
    uv run python -m happygut_api.live_check                     # Render + Vercel defaults
    uv run python -m happygut_api.live_check --api http://localhost:8000 --web http://localhost:5173
    uv run python -m happygut_api.live_check --quick             # no model calls (health, sign-in, pages)

The test-account passwords come from TEST_PASSWORD_NUSRAT / _RAFI / _AYESHA in the repo's .env, the
same values as on Render; they are never printed. Without --quick it makes one typed meal check and
one Ask HappyGut question as Nusrat (a few model calls, well inside the free tiers). It changes no
records: a meal check isn't added to the diary unless "Add to diary" is pressed.

Exit code 0 when every check passes, 1 otherwise; each line says what to fix.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from urllib.parse import urlsplit
from dataclasses import dataclass

import httpx

from .settings import Settings

API = "https://happygut-api.onrender.com"
WEB = "https://happygut-web.vercel.app"
ACCOUNTS = (("nusrat@happygut.test", "test_password_nusrat"),
            ("rafi@happygut.test", "test_password_rafi"),
            ("ayesha@happygut.test", "test_password_ayesha"))
WEB_PAGES = ("/", "/docs", "/about", "/about/ai", "/care", "/ask")  # deep links must return the app, not a 404
MEAL = "kacchi biryani, borhani"
QUESTION = "Which foods are linked to my worse days?"


@dataclass
class Result:
    name: str
    ok: bool
    detail: str
    fix: str = ""


def sse_events(text: str) -> list[tuple[str, dict]]:
    """Parse a text/event-stream body into (event, data) pairs."""
    events = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        name, data = "message", ""
        for line in block.split("\n"):
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data += line[5:].strip()
        if data:
            try:
                events.append((name, json.loads(data)))
            except json.JSONDecodeError:
                events.append((name, {"raw": data}))
    return events


def csp_allows_connect(policy: str, url: str) -> bool:
    """Whether a Content-Security-Policy lets the page fetch from url (connect-src, else default-src)."""
    parts = {p.strip().split(" ")[0]: p.strip().split()[1:] for p in policy.split(";") if p.strip()}
    sources = parts.get("connect-src", parts.get("default-src"))
    if sources is None:
        return True
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(url))
    return "*" in sources or origin in sources or f"{urlsplit(url).scheme}:" in sources


class Checker:
    def __init__(self, api: str, web: str, settings: Settings, client: httpx.Client) -> None:
        self.api, self.web, self.settings, self.c = api.rstrip("/"), web.rstrip("/"), settings, client
        self.results: list[Result] = []
        self.token: str | None = None

    def check(self, name: str, fn: Callable[[], Result]) -> None:
        try:
            result = fn()
        except httpx.HTTPError as exc:
            result = Result(name, False, f"{type(exc).__name__}: {exc}", "Is the server up? Render's free plan sleeps: wait a minute and run again.")
        result.name = name
        self.results.append(result)
        mark = "PASS" if result.ok else "FAIL"
        print(f"[{mark}] {name}: {result.detail}" + (f"\n       → {result.fix}" if result.fix and not result.ok else ""), flush=True)

    # ------------------------------------------------------------------ API
    def health(self) -> Result:
        started = time.perf_counter()
        r = self.c.get(f"{self.api}/v1/health", timeout=120)
        took = time.perf_counter() - started
        if r.status_code != 200:
            return Result("", False, f"HTTP {r.status_code}", "Check the Render service logs.")
        h = r.json()
        problems = []
        if not h.get("demo_mode") or not h.get("sign_in"):
            problems.append("sign-in off (DEMO_MODE=true and the TEST_PASSWORD_* variables on Render)")
        models = h.get("models") or {}
        off = [k for k, v in models.items() if not v]
        if off:
            problems.append(f"models off: {', '.join(off)} (GEMINI_API_KEY / GROQ_API_KEY on Render)")
        if not h.get("tracing"):
            problems.append("tracing off (LANGFUSE_* on Render)")
        k = h.get("knowledge") or {}
        detail = f"version {h.get('version')}, engine {h.get('engine_version')}, {k.get('dishes', '?')} dishes, {k.get('rule_cards', '?')} Rule Cards, answered in {took:.1f} s"
        if took > 20:
            detail += " (it was asleep: keep the uptime ping on)"
        return Result("", not problems, detail if not problems else detail + "; " + "; ".join(problems), "Fix the Render environment variables listed above, then redeploy.")

    def route_health(self) -> Result:
        h = self.c.get(f"{self.api}/v1/health", timeout=60).json()
        status = h.get("route_health") or {}
        down = {model: s.get("cooling") for model, s in status.items() if isinstance(s, dict) and not s.get("available", True)}
        if not status:
            return Result("", True, "no router status reported (router off or nothing called yet)")
        if down:
            return Result("", False, f"models cooling down after errors: {', '.join(down)}", "Probably a free-tier quota; the router falls back, but check the provider dashboards.")
        return Result("", True, f"{len(status)} model routes, none cooling down")

    def login(self, email: str, field: str) -> Result:
        password = getattr(self.settings, field, "")
        if not password:
            return Result("", False, f"{field.upper()} not set locally", "Put the same value as on Render in the repo's .env.")
        r = self.c.post(f"{self.api}/v1/auth/login", json={"email": email, "password": password}, timeout=60)
        if r.status_code == 200:
            if email.startswith("nusrat"):
                self.token = r.json()["token"]
            return Result("", True, "signed in")
        fixes = {401: "The password in .env differs from Render's.", 404: "Sign-in is off: DEMO_MODE=true on Render.",
                 429: "Locked after 8 wrong tries: wait 5 minutes."}
        return Result("", False, f"HTTP {r.status_code}", fixes.get(r.status_code, "Check the Render logs."))

    def _auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def profile(self) -> Result:
        if not self.token:
            return Result("", False, "skipped: Nusrat couldn't sign in")
        r = self.c.get(f"{self.api}/v1/me", headers=self._auth(), timeout=60)
        if r.status_code != 200:
            return Result("", False, f"HTTP {r.status_code}")
        patterns = self.c.get(f"{self.api}/v1/insights/patterns", headers=self._auth(), timeout=60)
        body = patterns.json() if patterns.status_code == 200 else {}
        days, n = body.get("days_logged", 0), len(body.get("results", []))
        if days < 100 or not n:
            return Result("", False, f"profile ok, but {days} days logged and {n} pattern results", "Settings → Restore original records as Nusrat.")
        return Result("", True, f"profile ok, {days} days logged, {n} pattern results")

    def meal_check(self) -> Result:
        if not self.token:
            return Result("", False, "skipped: Nusrat couldn't sign in")
        started = time.perf_counter()
        r = self.c.post(f"{self.api}/v1/meal-checks", data={"text": MEAL, "lang": "en"}, headers=self._auth(), timeout=120)
        took = time.perf_counter() - started
        if r.status_code != 200:
            return Result("", False, f"HTTP {r.status_code}", "Check the Render logs.")
        events = dict(sse_events(r.text))
        if "error" in events:
            return Result("", False, f"error event: {events['error']}", "A model or quota problem: check route health and the provider dashboards.")
        verdict = (events.get("verdict") or {}).get("verdict")
        explanation = events.get("explanation") or {}
        source = explanation.get("source")
        trace = ((explanation.get("trace") or {}).get("explanation") or {})
        detail = f"verdict {verdict}, explanation from {source}{' (cache)' if trace.get('cached') else ''}, {took:.1f} s"
        if not verdict or "done" not in events:
            return Result("", False, detail + "; stream incomplete")
        if source != "model":
            return Result("", False, detail, "The template was used: every model route failed or is out of quota. The app still works; check keys and quotas.")
        return Result("", True, detail)

    def ask(self) -> Result:
        if not self.token:
            return Result("", False, "skipped: Nusrat couldn't sign in")
        r = self.c.post(f"{self.api}/v1/ask", json={"question": QUESTION, "lang": "en"}, headers=self._auth(), timeout=120)
        if r.status_code != 200:
            return Result("", False, f"HTTP {r.status_code}")
        body = r.json()
        source = body.get("source")
        if not body.get("answer"):
            return Result("", False, f"no answer (intent {body.get('intent')})")
        if source == "template":
            return Result("", False, "answered with the fixed template", "No assistant model answered: check GEMINI_API_KEY / GROQ_API_KEY and quotas.")
        return Result("", True, f"answered (source: {source})")

    def docs(self) -> Result:
        status = self.c.get(f"{self.api}/v1/docs/status", timeout=60).json()
        if not status.get("available"):
            return Result("", False, f"/docs closed ({status.get('reason')})", "Open /docs/admin and switch it on, or clear DOCS_ENDS_AT / DOCS_VISIBLE on Render.")
        live = self.c.get(f"{self.api}/v1/docs", timeout=60).json().get("live") or {}
        features = {f.get("id"): f.get("status") for f in live.get("features", []) if isinstance(f, dict)}
        not_live = [f for f, status in features.items() if status in ("off", "template")]
        detail = f"open; {sum(1 for v in features.values() if v == 'live')} features live"
        if not_live:
            return Result("", False, detail + f"; not live: {', '.join(not_live)}", "A key or setting is missing on Render (see /docs → feature matrix). Fix it, or untick these in the self-judgement.")
        return Result("", True, detail)

    def cors(self) -> Result:
        r = self.c.options(f"{self.api}/v1/auth/login", timeout=60, headers={
            "Origin": self.web, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
        allowed = r.headers.get("access-control-allow-origin")
        if allowed in (self.web, "*"):
            return Result("", True, f"{self.web} allowed")
        return Result("", False, f"allow-origin is {allowed!r}", f'Set CORS_ORIGINS=["{self.web}"] on Render (https, no trailing slash).')

    # ------------------------------------------------------------------ web
    def web_page(self, path: str) -> Result:
        r = self.c.get(f"{self.web}{path}", timeout=60, follow_redirects=True)
        if r.status_code != 200 or '<div id="root"' not in r.text:
            return Result("", False, f"HTTP {r.status_code}", "Vercel: check apps/web/vercel.json and the last deployment.")
        return Result("", True, "serves the app")

    def web_api_url(self) -> Result:
        """The built JavaScript must point at this API (VITE_API_URL at build time)."""
        html = self.c.get(f"{self.web}/", timeout=60).text
        scripts = [part.split('"')[0] for part in html.split('src="')[1:] if part.split('"')[0].endswith(".js")]
        for src in scripts:
            js = self.c.get(src if src.startswith("http") else f"{self.web}{src}", timeout=60).text
            if self.api in js:
                return Result("", True, f"built with {self.api}")
        return Result("", False, f"{self.api} not found in the app's JavaScript", "Set VITE_API_URL on Vercel to the Render URL, then redeploy.")

    def web_csp(self) -> Result:
        """The web app's Content-Security-Policy (apps/web/vercel.json) must allow connecting to this API."""
        policy = self.c.get(f"{self.web}/", timeout=60).headers.get("content-security-policy", "")
        if not policy:
            return Result("", True, "no Content-Security-Policy header (vercel.json headers not deployed yet)")
        if csp_allows_connect(policy, self.api):
            return Result("", True, "connect-src allows this API")
        return Result("", False, f"connect-src doesn't allow {self.api}",
                      "Add the API's origin to connect-src in apps/web/vercel.json, then redeploy the web app.")

    def run(self, quick: bool) -> int:
        print(f"Live check of {self.api} and {self.web}\n")
        self.check("API health and keys", self.health)
        self.check("Model routes", self.route_health)
        for email, field in ACCOUNTS:
            self.check(f"Sign in {email}", lambda e=email, f=field: self.login(e, f))
        self.check("Nusrat's records", self.profile)
        if not quick:
            self.check(f"Meal check ({MEAL})", self.meal_check)
            self.check("Ask HappyGut", self.ask)
        self.check("/docs open and live", self.docs)
        self.check("CORS for the web app", self.cors)
        for path in WEB_PAGES:
            self.check(f"Web {path}", lambda p=path: self.web_page(p))
        self.check("Web app points at this API", self.web_api_url)
        self.check("Web security policy allows this API", self.web_csp)
        failed = [r for r in self.results if not r.ok]
        print(f"\n{len(self.results) - len(failed)} of {len(self.results)} checks passed.")
        return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--api", default=API)
    parser.add_argument("--web", default=WEB)
    parser.add_argument("--quick", action="store_true", help="no meal check or Ask question (no model calls)")
    args = parser.parse_args(argv)
    with httpx.Client(headers={"User-Agent": "happygut-live-check"}) as client:
        return Checker(args.api, args.web, Settings(), client).run(args.quick)


if __name__ == "__main__":
    sys.exit(main())
