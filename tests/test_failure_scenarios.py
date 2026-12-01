"""User-facing failure paths that must not break the reading room."""
from types import SimpleNamespace

from app.config import get_settings


def register(client, email="reader@example.org"):
    return client.post("/api/auth/register", json={"email": email, "password": "safe-password-123"})

def upload_sample(client, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path))
    data = client.get("/assets/retrieval-notes.pdf").content
    response = client.post("/api/documents", files={"file": ("notes.pdf", data, "application/pdf")})
    assert response.status_code == 201
    return response.json()["id"]

def test_sign_out_clears_session_and_returns_204(client):
    assert register(client).status_code == 201
    assert client.get("/api/auth/me").status_code == 200
    response = client.post("/api/auth/logout")
    assert response.status_code == 204
    assert response.content == b""
    assert "session_token=" in response.headers["set-cookie"]
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/documents").status_code == 401
    assert client.post("/api/auth/login", json={"email": "reader@example.org", "password": "safe-password-123"}).status_code == 200

def test_authentication_rejects_bad_and_duplicate_credentials(client):
    assert register(client).status_code == 201
    assert register(client).status_code == 409
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"email": "reader@example.org", "password": "wrong-password"}).status_code == 401
    assert client.post("/api/auth/register", json={"email": "bad-email", "password": "safe-password-123"}).status_code == 422
    assert client.post("/api/auth/register", json={"email": "new@example.org", "password": "short"}).status_code == 422

def test_upload_rejects_wrong_extension_and_broken_pdf(client, tmp_path, monkeypatch):
    register(client)
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path))
    assert client.post("/api/documents", files={"file": ("notes.txt", b"hello", "text/plain")}).status_code == 415
    assert client.post("/api/documents", files={"file": ("broken.pdf", b"not-a-pdf", "application/pdf")}).status_code == 422
    assert client.get("/api/documents").json() == []

def test_private_documents_sessions_and_practice_are_isolated(client, tmp_path, monkeypatch):
    register(client)
    doc_id = upload_sample(client, tmp_path, monkeypatch)
    session_id = client.post(f"/api/documents/{doc_id}/sessions").json()["id"]
    client.post("/api/auth/logout")
    register(client, "other@example.org")
    assert client.get("/api/documents").json() == []
    for path in (f"/api/documents/{doc_id}/source", f"/api/documents/{doc_id}/revision", f"/api/documents/{doc_id}/sessions", f"/api/sessions/{session_id}/messages"):
        assert client.get(path).status_code == 404
    assert client.delete(f"/api/documents/{doc_id}").status_code == 404

def test_uncited_gemini_response_refunds_allowance(client, tmp_path, monkeypatch):
    register(client)
    doc_id = upload_sample(client, tmp_path, monkeypatch)
    session_id = client.post(f"/api/documents/{doc_id}/sessions").json()["id"]
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    monkeypatch.setattr(get_settings(), "gemini_daily_limit", 1)
    monkeypatch.setattr("app.chat.generate_grounded_answer", lambda *_: SimpleNamespace(text="Uncited text", citations=[]))
    path = f"/api/sessions/{session_id}/messages"
    for _ in range(2):
        response = client.post(path, json={"question": "What does recall measure?", "mode": "gemini"})
        assert response.status_code == 503
        assert "did not use a StudyForge daily request" in response.json()["detail"]
    assert client.get(path).json() == []


def test_large_upload_and_empty_question_are_rejected(client, tmp_path, monkeypatch):
    register(client)
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path))
    monkeypatch.setattr("app.documents.MAX_UPLOAD_BYTES", 8)
    assert client.post("/api/documents", files={"file": ("large.pdf", b"0123456789", "application/pdf")}).status_code == 413
    monkeypatch.setattr("app.documents.MAX_UPLOAD_BYTES", 15 * 1024 * 1024)
    doc_id = upload_sample(client, tmp_path, monkeypatch)
    session_id = client.post(f"/api/documents/{doc_id}/sessions").json()["id"]
    path = f"/api/sessions/{session_id}/messages"
    assert client.post(path, json={"question": "", "mode": "local"}).status_code == 422
    assert client.post(path, json={"question": "   ", "mode": "local"}).status_code == 422
    assert client.post(path, json={"question": "What?", "mode": "unknown"}).status_code == 422
    monkeypatch.setattr(get_settings(), "gemini_api_key", "")
    assert client.post(path, json={"question": "What does recall measure?", "mode": "gemini"}).status_code == 503
    assert client.get(path).json() == []
