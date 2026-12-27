import httpx

from app.db import fetch_all

PAIR = {"question": "Favourite language?", "answer": "Python", "category": "career"}


def test_history_needs_a_token(client):
    assert client.get("/api/history").status_code == 401


def test_save_list_and_delete_a_pair(api, client):
    headers, _ = api.approved_user()
    assert client.get("/api/history", headers=headers).json() == []

    res = client.post("/api/pair", headers=headers, json=PAIR)
    assert res.status_code == 201
    pair = res.json()
    assert set(pair) == {"id", "user_id", "question", "answer", "category", "timestamp"}
    assert client.get("/api/history", headers=headers).json() == [pair]

    assert client.delete(f"/api/pair/{pair['id']}", headers=headers).json() == {"success": True}
    assert client.get("/api/history", headers=headers).json() == []


def test_clear_history_only_affects_the_caller(api, client):
    mine, _ = api.approved_user("a@test.com")
    theirs, _ = api.approved_user("b@test.com")
    client.post("/api/pair", headers=mine, json=PAIR)
    other = client.post("/api/pair", headers=theirs, json=PAIR).json()

    client.delete(f"/api/pair/{other['id']}", headers=mine)
    assert client.delete("/api/history", headers=mine).json() == {"success": True}
    assert len(fetch_all("SELECT id FROM qa_pairs")) == 1


def test_pair_requires_question_and_answer(api, client):
    headers, _ = api.approved_user()
    res = client.post("/api/pair", headers=headers, json={"question": "q"})
    assert (res.status_code, res.json()) == (400, {"error": "Question and answer are required"})


def test_transcribe(api, client, monkeypatch):
    headers, _ = api.approved_user()
    seen = {}

    def fake_post(url, **kwargs):
        seen.update(kwargs, url=url)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": " hi \n"}]}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    res = client.post("/api/transcribe", headers=headers, json={"audio": "QUJD"})
    assert (res.status_code, res.json()) == (200, {"text": "hi"})
    assert seen["headers"] == {"x-goog-api-key": "fake-gemini-key"}
    assert "fake-gemini-key" not in seen["url"]
    assert seen["json"]["contents"][0]["parts"][0]["inlineData"] == {"mimeType": "audio/mp4", "data": "QUJD"}


def test_transcribe_errors(api, client, monkeypatch):
    headers, _ = api.approved_user()
    assert client.post("/api/transcribe", headers=headers, json={}).json() == {"error": "Audio data is required"}

    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(429, json={"error": {}}))
    assert client.post("/api/transcribe", headers=headers, json={"audio": "x"}).json() == {"text": ""}

    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(502, text="<html>"))
    res = client.post("/api/transcribe", headers=headers, json={"audio": "x"})
    assert (res.status_code, res.json()) == (500, {"error": "Failed to transcribe audio"})
