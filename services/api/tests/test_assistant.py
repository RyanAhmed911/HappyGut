"""Ask HappyGut (R4): rules, the answer check, and the endpoint without any model."""

from datetime import date

from happygut_api.assistant import AskAnswer, check_answer, resolve_date, rule_plan

from conftest import auth

TODAY = date(2026, 12, 12)  # a Saturday


def test_dates_in_bangla_and_english():
    assert resolve_date("why was yesterday bad", TODAY) == date(2026, 12, 11)
    assert resolve_date("গতকাল কেমন ছিলাম", TODAY) == date(2026, 12, 11)
    assert resolve_date("how was Tuesday", TODAY) == date(2026, 12, 8)
    assert resolve_date("মঙ্গলবার কেমন ছিল", TODAY) == date(2026, 12, 8)
    assert resolve_date("how was I on 8 Dec", TODAY) == date(2026, 12, 8)
    assert resolve_date("৮ ডিসেম্বর", TODAY) == date(2026, 12, 8)
    assert resolve_date("on 20 Dec", TODAY) == date(2025, 12, 20)  # a date still to come means last year's
    assert resolve_date("what foods are linked", TODAY) is None


def test_rule_plan_without_a_model():
    assert rule_plan("Can I stop my mesalazine?", TODAY).intent == "medicine"
    assert rule_plan("ওষুধের ডোজ কি কমাতে পারি?", TODAY).intent == "medicine"
    assert rule_plan("what does research say about onion", TODAY).intent == "papers"
    assert rule_plan("can I have biryani today?", TODAY).intent == "food"
    assert rule_plan("গতকাল কেন খারাপ ছিল?", TODAY).intent == "day"
    assert rule_plan("what is linked to my bad days?", TODAY).intent == "patterns"
    assert rule_plan("tell me a joke", TODAY).intent == "other"


def test_the_answer_check():
    facts = {"tool": "day", "score": 6, "usual_score": 2.0, "sources": [{"id": "day:2026-12-11"}]}
    good = AskAnswer(answer="Your score was 6, against a usual 2.0.", cited=["day:2026-12-11"])
    assert check_answer(good, facts, "why", "en") == []
    assert "number_not_in_facts" in check_answer(AskAnswer(answer="Your score was 9."), facts, "why", "en")
    assert "uncited_source" in check_answer(AskAnswer(answer="Score 6.", cited=["paper:X#1"]), facts, "why", "en")
    assert "banned" in check_answer(AskAnswer(answer="Rice is safe for you."), facts, "why", "en")
    assert "language" in check_answer(AskAnswer(answer="Your score was 6."), facts, "why", "bn")
    assert check_answer(AskAnswer(answer="আপনার স্কোর ছিল ৬।"), facts, "why", "bn") == []  # Bangla digits count
    papers = {"tool": "papers", "studies": [{"id": "p1", "study_found": "People with IBD often avoid spicy food."}],
              "sources": [{"id": "p1"}]}
    assert any(p.startswith("narrowed_subject") for p in
               check_answer(AskAnswer(answer="People with Crohn's avoid spicy food.", cited=["p1"]), papers, "spicy", "en"))
    assert "claims_absence" in check_answer(AskAnswer(answer="The study did not mention garlic.", cited=["p1"]), papers, "x", "en")
    # stating HappyGut's verdict is the food tool's job
    verdict = AskAnswer(answer="HappyGut's verdict: Likely trigger for you.")
    assert check_answer(verdict, {"tool": "food", "sources": []}, "biryani", "en") == []


def test_endpoint_answers_without_any_model(make_client, issuer):
    with make_client() as c:
        r = c.post("/v1/ask", json={"question": "Can I have kacchi biryani today?", "lang": "en"}, headers=auth(issuer, "user-flare"))
        body = r.json()
        assert r.status_code == 200 and body["intent"] == "food" and body["source"] == "template"
        assert body["verdict"]["code"] in ("caution", "likely_trigger") and "Kacchi" in body["answer"]
        steps = {s["step"]: s for s in body["trace"]["steps"]}
        assert steps["plan"]["method"] == "rules" and not steps["answer"]["ai"]

        med = c.post("/v1/ask", json={"question": "Can I stop my mesalazine?"}, headers=auth(issuer, "user-flare")).json()
        assert med["intent"] == "medicine" and "doctor" in med["answer"]
        assert not any(s["ai"] for s in med["trace"]["steps"])

        red = c.post("/v1/ask", json={"question": "there is a lot of blood in my stool"}, headers=auth(issuer, "user-flare")).json()
        assert red["intent"] == "red_flag" and red["red_flag"]["categories"] and red["red_flag"]["title"]

        early = c.post("/v1/ask", json={"question": "what is linked to my bad days?", "lang": "en"},
                       headers=auth(issuer, "user-flare")).json()
        assert early["intent"] == "patterns" and early["answer"]


def test_endpoint_needs_sign_in_and_a_question(make_client, issuer):
    with make_client() as c:
        assert c.post("/v1/ask", json={"question": "hello"}).status_code == 401
        assert c.post("/v1/ask", json={"question": ""}, headers=auth(issuer)).status_code == 422
