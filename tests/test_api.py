"""The API: every endpoint, the happy paths and the error paths."""
import pytest

from src.assistant import llm


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["offer_cap"] == 50


def test_call_list_respects_limit(client):
    rows = client.get("/api/call-list?limit=5").json()
    assert len(rows) == 5
    assert rows[0]["customer_id"] == "1400-MMYXY"
    profits = [r["expected_profit"] for r in rows]
    assert profits == sorted(profits, reverse=True)          # ranked highest first


@pytest.mark.parametrize("limit", [0, 101, -3])
def test_call_list_rejects_bad_limits(client, limit):
    assert client.get(f"/api/call-list?limit={limit}").status_code == 422


def test_customer_profile_matches_earlier_tickets(client):
    p = client.get("/api/customers/1400-MMYXY").json()
    assert p["churn_score"] == pytest.approx(0.90, abs=0.01)        # CW-4
    assert p["expected_profit"] == pytest.approx(293.19, abs=1)     # CW-5
    assert [r["reason"] for r in p["reasons"]][0] == "High monthly bill"   # CW-6
    assert [o["code"] for o in p["recommended_offers"]] == ["OF-07", "OF-03"]
    assert p["offer_total"] == 40 and p["offer_total"] <= p["offer_cap"]


def test_unknown_customer_gives_404(client):
    response = client.get("/api/customers/9999-ZZZZZ")
    assert response.status_code == 404
    assert "isn't in the records" in response.json()["detail"]


@pytest.mark.parametrize("bad_id", ["1400", "abc-defgh", "1400-MMYXY1", "1400-mmyxy"])
def test_badly_formatted_ids_give_422(client, bad_id):
    assert client.get(f"/api/customers/{bad_id}").status_code == 422


def test_call_script_passes_and_is_cached(client):
    first = client.post("/api/customers/7181-BQYBV/script?refresh=true").json()
    assert first["passed"] is True and first["cached"] is False
    second = client.post("/api/customers/7181-BQYBV/script").json()
    assert second["cached"] is True
    assert second["script"] == first["script"]


def test_policy_answer_has_checked_citations(client):
    answer = client.post("/api/policy/ask", json={"question": "What is the most I can spend per customer?"}).json()
    assert answer["covered"] is True
    assert answer["citations"]
    assert answer["unsupported_citations"] == []


@pytest.mark.parametrize("question", ["", "hi", "x" * 501])
def test_policy_question_length_is_validated(client, question):
    assert client.post("/api/policy/ask", json={"question": question}).status_code == 422


def test_ai_failure_gives_503_not_a_crash(client, monkeypatch):
    def broken(*args, **kwargs):
        raise ConnectionError("network down")
    monkeypatch.setattr(llm, "ask_claude", broken)
    response = client.post("/api/policy/ask", json={"question": "Who approves $80 of offers?"})
    assert response.status_code == 503
    assert "ConnectionError" in response.json()["detail"]


def test_web_app_is_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "ConnectWave" in page.text
    assert client.get("/static/app.js").status_code == 200
