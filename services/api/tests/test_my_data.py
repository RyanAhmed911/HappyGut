"""R3: a person can download everything stored about them and delete it."""

from conftest import auth


def test_export_holds_the_meal_checks_and_says_sample_data(make_client, issuer):
    with make_client() as c:
        c.post("/v1/meal-checks", data={"text": "kacchi"}, headers=auth(issuer, "user-flare"))
        r = c.get("/v1/me/export", headers=auth(issuer, "user-flare"))
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    data = r.json()
    assert data["is_synthetic"] is True and len(data["meal_checks"]) == 1
    assert {"profile", "diary", "medications", "appointments", "weights", "stress_periods"} <= data.keys()


def test_delete_removes_records_but_keeps_the_account(make_client, issuer):
    with make_client() as c:
        c.post("/v1/meal-checks", data={"text": "kacchi"}, headers=auth(issuer, "user-flare"))
        assert c.delete("/v1/me/data", headers=auth(issuer, "user-flare")).status_code == 204
        assert c.get("/v1/me", headers=auth(issuer, "user-flare")).status_code == 200
        assert c.get("/v1/me/export", headers=auth(issuer, "user-flare")).json()["meal_checks"] == []
        # other people's records are untouched
        c.post("/v1/meal-checks", data={"text": "kacchi"}, headers=auth(issuer, "user-calm"))
        assert len(c.get("/v1/me/export", headers=auth(issuer, "user-calm")).json()["meal_checks"]) == 1


def test_export_needs_sign_in(make_client):
    with make_client() as c:
        assert c.get("/v1/me/export").status_code == 401
        assert c.delete("/v1/me/data").status_code == 401
