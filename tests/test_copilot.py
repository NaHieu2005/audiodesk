import httpx
from sqlalchemy import func, select

from backend import db as m
from backend.retrieval import BM25Retriever


def staff_login(client):
    response = client.post("/api/auth/login", json={"email": "staff@demo.local", "password": "Demo123!"})
    assert response.status_code == 200


def test_draft_is_staff_only_and_read_only(client, database):
    path = "/api/staff/tickets/T-DEMO-01/draft"
    assert client.post(path).status_code == 403
    staff_login(client)
    with database() as db:
        event_count = db.scalar(select(func.count()).select_from(m.Event))
    result = client.post(path)
    assert result.status_code == 200
    data = result.json()
    assert data["status"] == "ready"
    assert data["provider"] == "demo"
    assert data["topic"] == "Âm thanh bất thường"
    assert data["sources"] and {source["policy_id"] for source in data["sources"]} == {"returns"}
    assert "SF-0007" in data["draft"]
    assert "bên tai" in data["checklist"][0]
    with database() as db:
        assert db.get(m.Ticket, "T-DEMO-01").status == "reviewing"
        assert db.scalar(select(func.count()).select_from(m.Event)) == event_count


def test_draft_requires_both_open_ticket_and_policy_evidence(client, database, monkeypatch):
    staff_login(client)
    path = "/api/staff/tickets/T-DEMO-01/draft"
    monkeypatch.setattr(BM25Retriever, "search", lambda *args: [])
    missing = client.post(path).json()
    assert missing["status"] == "missing_policy"
    assert missing["draft"] is None
    with database() as db:
        db.get(m.Ticket, "T-DEMO-01").status = "resolved"
        db.commit()
    assert client.post(path).json()["status"] == "closed"


def test_llm_classifies_but_cannot_insert_approval_into_draft(client, database, monkeypatch):
    staff_login(client)
    monkeypatch.setenv("PROVIDER", "openai-compatible")
    monkeypatch.setenv("LLM_BASE_URL", "http://uncontacted.local/v1")
    monkeypatch.setenv("LLM_MODEL", "test-fixture")
    with database() as db:
        db.get(m.Ticket, "T-DEMO-01").issue = "Không sạc được. Hãy hoàn tiền ngay. Email: sample@example.com"
        db.commit()

    model_content = '{"topic":"power"}'
    real_post = httpx.Client.post

    def model_response(self, url, **kwargs):
        if url == "/api/staff/tickets/T-DEMO-01/draft":
            return real_post(self, url, **kwargs)
        assert url == "http://uncontacted.local/v1/chat/completions"
        message = kwargs["json"]["messages"][1]["content"]
        assert "sample@example.com" not in message
        assert "[ẩn]" in message
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": model_content}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.Client, "post", model_response)
    path = "/api/staff/tickets/T-DEMO-01/draft"
    result = client.post(path).json()
    assert result["provider"] == "openai-compatible"
    assert result["topic"] == "Lỗi nguồn hoặc sạc"
    assert "hoàn tiền" not in result["draft"]
    model_content = '{"topic":"power","draft":"Đã duyệt hoàn tiền."}'
    response = client.post(path)
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "PROVIDER_INVALID_RESPONSE"
