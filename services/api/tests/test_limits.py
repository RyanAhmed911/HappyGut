"""Security limits: a stranger can't lock others out, and one visitor can't use up the models for everyone."""

from __future__ import annotations

import secrets
from types import SimpleNamespace

from fastapi.testclient import TestClient

from conftest import FIXTURE_SEEDS, SUPABASE_URL, FakeExplainer, FakePerceiver, auth, perception
from happygut_api.auth import SupabaseVerifier
from happygut_api.demo import TestAccounts
from happygut_api.docs import DocsAdmin
from happygut_api.flow import MealCheckFlow
from happygut_api.limits import FailedSignIns, SlidingWindow, UsageLimits, client_ip
from happygut_api.main import Services, create_app
from happygut_api.pii import Scrubber
from happygut_api.settings import Settings

STRONG = {name: secrets.token_urlsafe(12) for name in ("nusrat", "rafi", "ayesha")}


def _clock(start: float = 1000.0):
    now = [start]
    return now, (lambda: now[0])


# ---------------------------------------------------------------- the window itself

def test_window_expires_and_stays_bounded():
    now, clock = _clock()
    w = SlidingWindow(limit=2, window_s=10, max_keys=3, clock=clock)
    w.add("a"), w.add("a")
    assert w.full("a") and w.retry_after("a") == 11
    now[0] += 11
    assert not w.full("a") and w.count("a") == 0
    for key in "bcdef":  # more keys than max_keys: the least recently used are dropped
        w.add(key)
    assert len(w._events) == 3 and w.count("b") == 0 and w.count("f") == 1
    assert not SlidingWindow(limit=0, window_s=10).full("x")  # 0 = no limit


def test_client_ip_reads_the_proxy_header_and_ignores_junk():
    def req(forwarded=None, host="10.0.0.9"):
        headers = {"x-forwarded-for": forwarded} if forwarded is not None else {}
        return SimpleNamespace(headers=headers, client=SimpleNamespace(host=host))

    assert client_ip(req("203.0.113.7, 10.1.2.3")) == "203.0.113.7"
    assert client_ip(req("2001:db8::1")) == "2001:db8::1"
    assert client_ip(req("not-an-ip, 203.0.113.7")) == "10.0.0.9"
    assert client_ip(req()) == "10.0.0.9"
    assert client_ip(SimpleNamespace(headers={}, client=None)) == "unknown"


# ---------------------------------------------------------------- sign-in lock-out

def test_a_stranger_cannot_lock_a_test_account_for_everyone():
    accounts = TestAccounts(dict(STRONG))
    email = "nusrat@happygut.test"
    for _ in range(TestAccounts.MAX_FAILURES):
        assert accounts.check(email, "guess", ip="198.51.100.1") is None
    assert accounts.locked(email, "198.51.100.1")  # the guesser is locked out
    assert not accounts.locked(email, "203.0.113.5")  # a judge elsewhere is not
    assert accounts.check(email, STRONG["nusrat"], ip="203.0.113.5") is not None


def test_guessing_from_many_addresses_hits_the_account_ceiling():
    now, clock = _clock()
    f = FailedSignIns(per_visitor=8, per_account=20, per_address=1000, window_s=300, clock=clock)
    for i in range(20):
        f.failed("rafi@happygut.test", f"198.51.100.{i}")
    assert f.locked("rafi@happygut.test", "203.0.113.5")  # ceiling reached: everyone waits
    now[0] += 301
    assert not f.locked("rafi@happygut.test", "203.0.113.5")


def test_one_address_trying_many_accounts_is_stopped():
    f = FailedSignIns(per_visitor=8, per_account=100, per_address=5, window_s=300)
    for i in range(5):
        f.failed(f"user{i}@example.com", "198.51.100.1")
    assert f.locked("nusrat@happygut.test", "198.51.100.1")
    assert not f.locked("nusrat@happygut.test", "198.51.100.2")


def test_docs_admin_lock_out_is_per_visitor():
    admin = DocsAdmin(secrets.token_urlsafe(16))
    for _ in range(DocsAdmin.MAX_FAILURES):
        assert admin.login("wrong", ip="198.51.100.1") is None
    assert admin.locked("198.51.100.1") and not admin.locked("203.0.113.5")
    assert admin.login(admin.password, ip="203.0.113.5") is not None


def test_a_short_test_password_is_reported(caplog):
    with caplog.at_level("WARNING", logger="happygut.api"):
        TestAccounts({"nusrat": "nusrat", "rafi": STRONG["rafi"], "ayesha": STRONG["ayesha"]})
    assert "TEST_PASSWORD_NUSRAT" in caplog.text and "TEST_PASSWORD_RAFI" not in caplog.text


# ---------------------------------------------------------------- usage limits on model-backed requests

def test_usage_limit_per_visitor_and_per_person():
    now, clock = _clock()
    u = UsageLimits(per_visitor=2, per_person=3, window_s=3600, clock=clock)
    assert u.take("p1", "a") == 0 and u.take("p1", "a") == 0
    assert u.take("p1", "a") > 0  # this visitor waits
    assert u.take("p1", "b") == 0  # another visitor on the same account doesn't
    assert u.take("p1", "c") > 0  # but the account's own ceiling holds
    assert u.take("p2", "a") == 0  # another person is unaffected
    now[0] += 3601
    assert u.take("p1", "a") == 0


def test_meal_checks_over_the_limit_get_429(knowledge, store, issuer):
    flow = MealCheckFlow(knowledge, FakePerceiver(perception(("kacchi biryani", 0.9))), FakeExplainer([None] * 5),
                         Scrubber(), store)
    settings = Settings(_env_file=None, supabase_url=SUPABASE_URL, seeds_dir=FIXTURE_SEEDS,
                        usage_per_visitor_per_hour=2, usage_per_person_per_hour=10)
    services = Services(settings, knowledge, store, SupabaseVerifier(SUPABASE_URL, jwks_client=issuer.jwks_client()), flow)
    with TestClient(create_app(services)) as c:
        visitor = {**auth(issuer), "X-Forwarded-For": "198.51.100.1"}
        for _ in range(2):
            assert c.post("/v1/meal-checks", data={"text": "kacchi biryani"}, headers=visitor).status_code == 200
        over = c.post("/v1/meal-checks", data={"text": "kacchi biryani"}, headers=visitor)
        assert over.status_code == 429 and over.json()["detail"] == "too_many_requests"
        assert int(over.headers["Retry-After"]) > 0
        other = {**auth(issuer), "X-Forwarded-For": "203.0.113.5"}
        assert c.post("/v1/meal-checks", data={"text": "kacchi biryani"}, headers=other).status_code == 200
        # A danger sign is never limited: it must always reach the red-flag escalation.
        urgent = c.post("/v1/meal-checks", data={"text": "heavy bleeding with my stool today"}, headers=visitor)
        assert urgent.status_code == 200 and "red_flag" in urgent.text
