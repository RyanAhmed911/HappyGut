"""The pre-demo live check, run against the app in-process (no network)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from conftest import FIXTURE_SEEDS
from happygut_api.agents import Unavailable
from happygut_api.demo import DemoVerifier, TestAccounts
from happygut_api.flow import MealCheckFlow
from happygut_api.knowledge import MemoryKnowledge
from happygut_api.live_check import Checker, csp_allows_connect, sse_events
from happygut_api.main import Services, create_app
from happygut_api.pii import Scrubber
from happygut_api.settings import Settings
from happygut_api.store import MemoryStore

PASSWORDS = {"nusrat": "live-check-n", "rafi": "live-check-r"}


@pytest.fixture(scope="module")
def checker():
    knowledge = MemoryKnowledge.from_seeds(FIXTURE_SEEDS)
    store, verifier = MemoryStore(), DemoVerifier()
    flow = MealCheckFlow(knowledge, Unavailable(), Unavailable(), Scrubber(), store)
    settings = Settings(seeds_dir=FIXTURE_SEEDS, demo_mode=True, cors_origins=["https://web.test"])
    services = Services(settings, knowledge, store, verifier, flow, demo=verifier,
                        accounts=TestAccounts(dict(PASSWORDS)), models={"perception": False, "explanation": False})
    local = Settings(test_password_nusrat=PASSWORDS["nusrat"], test_password_rafi="wrong", test_password_ayesha="")
    with TestClient(create_app(services)) as client:
        yield Checker("http://testserver", "https://web.test", local, client)


def test_sse_events_parses_a_stream():
    body = 'event: verdict\ndata: {"verdict": "caution"}\n\nevent: done\ndata: {"meal_check_id": "m1"}\n\n'
    assert sse_events(body) == [("verdict", {"verdict": "caution"}), ("done", {"meal_check_id": "m1"})]


def test_health_flags_missing_keys(checker):
    r = checker.health()
    assert not r.ok and "models off" in r.detail and "GEMINI_API_KEY" in r.detail


def test_sign_in_results_say_what_to_fix(checker):
    assert checker.login("nusrat@happygut.test", "test_password_nusrat").ok
    wrong = checker.login("rafi@happygut.test", "test_password_rafi")
    assert not wrong.ok and "differs from Render" in wrong.fix
    missing = checker.login("ayesha@happygut.test", "test_password_ayesha")
    assert not missing.ok and "not set locally" in missing.detail


def test_meal_check_runs_and_reports_the_template(checker):
    checker.login("nusrat@happygut.test", "test_password_nusrat")
    r = checker.meal_check()
    assert "verdict" in r.detail
    assert not r.ok and "template" in r.fix  # no model here, so the fixed template answered


def test_docs_and_cors(checker):
    docs = checker.docs()
    assert "open" in docs.detail and not docs.ok  # models are off, so some features aren't live
    assert checker.cors().ok


def test_the_web_security_policy_must_allow_the_api():
    policy = "default-src 'self'; connect-src 'self' https://happygut-api.onrender.com; frame-ancestors 'none'"
    assert csp_allows_connect(policy, "https://happygut-api.onrender.com")
    assert csp_allows_connect(policy, "https://happygut-api.onrender.com/v1/health")
    assert not csp_allows_connect(policy, "https://other-api.example.com")
    assert not csp_allows_connect("default-src 'self'", "https://happygut-api.onrender.com")
    assert csp_allows_connect("img-src 'self'", "https://happygut-api.onrender.com")  # no connect or default rule
