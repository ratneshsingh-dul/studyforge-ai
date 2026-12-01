

import pytest
from fastapi import HTTPException

from app.chat import reserve_call, release_call
from app.config import get_settings
from app.database import Base

from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def test_free_demo_and_private_history(client, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path))
    assert client.get("/").status_code == 200
    client.post("/api/auth/register", json={"email":"owner@example.org","password":"first-session"})
    sample = client.get("/assets/retrieval-notes.pdf")
    uploaded = client.post("/api/documents", files={"file":("notes.pdf", sample.content, "application/pdf")})
    assert uploaded.status_code == 201
    book = "/api/documents/" + str(uploaded.json()["id"])
    session_id = client.post(book+"/sessions").json()["id"]
    messages = f"/api/sessions/{session_id}/messages"
    result = client.post(messages,json={"question":"What does recall measure?"}).json()
    assert result["citations"][0]["page_number"] == 2
    assert client.get(book+"/source").content == sample.content
    assert client.get(messages).json()[-1]["content"] == result["content"]
    unsupported = client.post(messages,json={"question":"Where is Atlantis?"}).json()
    assert unsupported["citations"] == []
    card = client.get(book+"/revision").json()["cards"][0]
    assert client.post(book+"/practice",json={"card_id":card["id"],"answer":"incorrect"}).json()["correct"] is False
    assert client.get(book+"/revision").json()["review_pages"] == [card["page"]]
    client.post("/api/auth/logout")
    client.post("/api/auth/register", json={"email":"other@example.org","password":"other-session"})
    for url in [messages, book+"/revision", book+"/source", book+"/sessions"]:
        assert client.get(url).status_code == 404
    client.post("/api/auth/login", json={"email":"owner@example.org","password":"first-session"})
    assert client.delete(book).status_code == 204
    assert client.get(messages).status_code == 404
    assert client.get(book+"/source").status_code == 404


def test_gemini_allowance_is_per_user_and_failed_calls_are_refunded(monkeypatch):
    monkeypatch.setattr(get_settings(), "gemini_daily_limit", 2)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        first = reserve_call(db, user_id=1)
        release_call(db, first)
        assert reserve_call(db, user_id=1) == first
        reserve_call(db, user_id=1)
        assert reserve_call(db, user_id=2)
    with Session(engine) as db, pytest.raises(HTTPException) as failure:
        reserve_call(db, user_id=1)
    assert failure.value.status_code == 429
    assert "2 Gemini requests" in failure.value.detail
    engine.dispose()
