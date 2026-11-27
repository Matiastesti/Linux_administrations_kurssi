import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as v5_app


def test_health_returns_commit_sha(monkeypatch):
    monkeypatch.setenv("GIT_SHA", "test-sha-123")
    client = v5_app.app.test_client()
    res = client.get("/viikko5/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "ok"
    assert data["commit"] == "test-sha-123"


def test_chat_rejects_empty_message(monkeypatch):
    monkeypatch.setattr(v5_app, "save_message", lambda *args, **kwargs: None)
    client = v5_app.app.test_client()
    res = client.post("/viikko5/api/chat", json={"message": "   "})
    assert res.status_code == 400


def test_chat_saves_and_replies(monkeypatch):
    saved = []
    monkeypatch.setattr(
        v5_app, "save_message", lambda sid, role, content: saved.append((role, content))
    )
    monkeypatch.setattr(v5_app, "ask_ollama", lambda prompt: "Moikka testistä!")

    client = v5_app.app.test_client()
    res = client.post("/viikko5/api/chat", json={"message": "Moi"})
    assert res.status_code == 200
    assert res.get_json()["reply"] == "Moikka testistä!"
    assert saved == [("user", "Moi"), ("assistant", "Moikka testistä!")]
