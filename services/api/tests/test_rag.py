"""R2: paper passages join the evidence packet, are cited, and show in the answer trace."""

from fastapi.testclient import TestClient

from happygut_api.agents import DishExplanation, Explanation
from happygut_api.auth import SupabaseVerifier
from happygut_api.evaluate_rag import kappa, metrics
from happygut_api.flow import MealCheckFlow
from happygut_api.main import Services, create_app
from happygut_api.pii import Scrubber
from happygut_api.settings import Settings
from happygut_pipelines.corpus import CORPUS
from happygut_pipelines.passages import Passages

from conftest import FIXTURE_SEEDS, SUPABASE_URL, FakeExplainer, FakePerceiver, auth, events, perception

PASSAGES = Passages(CORPUS)


def client(knowledge, store, issuer, explainer, passages=PASSAGES, dish="kacchi biryani"):
    flow = MealCheckFlow(knowledge, FakePerceiver(perception((dish, 0.9))), explainer, Scrubber(), store, passages=passages)
    settings = Settings(supabase_url=SUPABASE_URL, seeds_dir=FIXTURE_SEEDS, cors_origins=["http://localhost:5173"])
    services = Services(settings, knowledge, store, SupabaseVerifier(SUPABASE_URL, jwks_client=issuer.jwks_client()), flow)
    return TestClient(create_app(services))


def _explanation(body: str) -> dict:
    return next(d for e, d in events(body) if e == "explanation")


def test_a_paper_sentence_joins_the_packet_for_a_flagged_dish(knowledge, store, issuer):
    explainer = FakeExplainer()
    with client(knowledge, store, issuer, explainer) as c:
        r = c.post("/v1/meal-checks", data={"text": "kacchi"}, headers=auth(issuer, "user-flare"))
    papers = [e for d in explainer.packets[0]["dishes"] for e in d["evidence"] if e["type"] == "paper"]
    assert len(papers) == 1
    p = papers[0]
    assert p["id"].startswith("paper:PMC") and p["quote"] and p["licence"].startswith("CC BY") and p["url"]
    assert p["component"] in ("fat", "red_processed_meat")
    trace = _explanation(r.text)["trace"]
    assert trace["retrieval"]["found"] == 1 and trace["retrieval"]["passages"] == [p["id"]]


def test_the_explanation_may_cite_the_paper_and_the_guard_accepts_it(knowledge, store, issuer):
    probe = FakeExplainer()
    with client(knowledge, store, issuer, probe) as c:
        c.post("/v1/meal-checks", data={"text": "kacchi"}, headers=auth(issuer, "user-flare"))
    dish = probe.packets[0]["dishes"][0]
    paper = next(e["id"] for e in dish["evidence"] if e["type"] == "paper")
    answer = Explanation(dishes=[DishExplanation(dish_id=dish["dish_id"], text="A review of people with IBD found fatty food is often avoided.",
                                                 cited_ids=[f"dish:{dish['dish_id']}", paper])], summary="Here is why.")
    with client(knowledge, store, issuer, FakeExplainer([answer])) as c:
        exp = _explanation(c.post("/v1/meal-checks", data={"text": "kacchi"}, headers=auth(issuer, "user-flare")).text)
    assert exp["source"] == "model"
    cites = exp["dishes"][0]["citations"]
    assert any(x["type"] == "paper" and x["quote"] for x in cites)
    assert exp["trace"]["retrieval"]["cited"] == 1


def test_the_template_also_shows_the_paper(knowledge, store, issuer):
    with client(knowledge, store, issuer, FakeExplainer(error=RuntimeError("down"))) as c:
        exp = _explanation(c.post("/v1/meal-checks", data={"text": "kacchi"}, headers=auth(issuer, "user-flare")).text)
    assert exp["source"] == "template"
    assert any(x["type"] == "paper" for x in exp["dishes"][0]["citations"])


def test_no_paper_without_the_index_or_for_a_dish_without_concerns(knowledge, store, issuer):
    explainer = FakeExplainer()
    with client(knowledge, store, issuer, explainer, passages=None) as c:
        r = c.post("/v1/meal-checks", data={"text": "kacchi"}, headers=auth(issuer, "user-flare"))
    assert not [e for d in explainer.packets[0]["dishes"] for e in d["evidence"] if e["type"] == "paper"]
    assert _explanation(r.text)["trace"]["retrieval"]["found"] == 0
    explainer = FakeExplainer()
    with client(knowledge, store, issuer, explainer, dish="plain rice") as c:
        c.post("/v1/meal-checks", data={"text": "rice"}, headers=auth(issuer, "user-calm"))
    assert explainer.packets and not [e for d in explainer.packets[0]["dishes"] for e in d["evidence"] if e["type"] == "paper"]


def test_metrics_and_agreement():
    grades = {"a": 2, "b": 1, "c": 0, "d": 2}
    m = metrics(["c", "a", "b"], grades)
    assert m["success"] == 1 and m["mrr"] == 0.5 and 0 < m["ndcg"] < 1 and m["precision"] == 0.2
    assert metrics(["c"], grades)["success"] == 0
    assert kappa([2, 1, 0, 2], [2, 1, 0, 2]) == 1.0


def test_guard_rejects_reassurance_the_evidence_never_gives():
    from happygut_api import guard

    for text, lang in (("The dish is simple and free of known triggers.", "en"), ("So it is considered low risk.", "en"),
                       ("Levels are not high enough to trigger symptoms.", "en"),
                       ("এটি সাধারণত ক্রোন্স রোগে সমস্যা সৃষ্টি করে না।", "bn")):
        assert any(p.startswith("banned:") for p in guard.check_text(text, lang)), text
    assert not guard.check_text("Red lentil dal has medium levels of fructans and GOS.", "en")
