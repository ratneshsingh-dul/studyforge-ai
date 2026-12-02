from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth import DbSession
from app.config import get_settings
from app.dependencies import CurrentUser
from app.models import Conversation, Document, Message, ProviderAttempt
from app.services.gemini import generate_grounded_answer
from app.services.retrieval import retrieve_chunks, retrieve_document_overview

router = APIRouter(prefix="/api", tags=["study"])


def owned_document(db, user, doc_id):
    doc = db.scalar(select(Document).where(Document.id == doc_id, Document.owner_id == user.id))
    if doc is None:
        raise HTTPException(404, "Document not found")
    return doc


def reserve_call(db, user_id: int) -> str:
    day = datetime.now(timezone.utc).date().isoformat()
    limit = get_settings().gemini_daily_limit
    for slot in range(limit):
        reservation_id = f"{day}/{user_id}/{slot}"
        db.add(ProviderAttempt(id=reservation_id))
        try:
            db.commit()
            return reservation_id
        except IntegrityError:
            db.rollback()
    raise HTTPException(429, f"Your {limit} Gemini requests for today are used. Find evidence still works.")


def release_call(db, reservation_id: str) -> None:
    reservation = db.get(ProviderAttempt, reservation_id)
    if reservation is not None:
        db.delete(reservation)
        db.commit()


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    mode: Literal["local", "gemini"] = "local"


@router.get("/documents/{doc_id}/sessions")
def sessions(doc_id: int, user: CurrentUser, db: DbSession):
    owned_document(db, user, doc_id)
    rows = db.scalars(select(Conversation).where(Conversation.owner_id == user.id,
                      Conversation.document_id == doc_id).order_by(Conversation.id.desc()))
    return [{"id": c.id, "title": c.title} for c in rows]


@router.post("/documents/{doc_id}/sessions")
def new_session(doc_id: int, user: CurrentUser, db: DbSession):
    owned_document(db, user, doc_id)
    chat = Conversation(owner_id=user.id, document_id=doc_id, title="New study session")
    db.add(chat)
    db.commit()
    return {"id": chat.id}


def owned_session(db, user, session_id):
    chat = db.scalar(select(Conversation).where(Conversation.owner_id == user.id, Conversation.id == session_id))
    if chat is None or chat.document_id is None:
        raise HTTPException(404, "Study session not found")
    owned_document(db, user, chat.document_id)
    return chat


@router.get("/sessions/{session_id}/messages")
def history(session_id: int, user: CurrentUser, db: DbSession):
    chat = owned_session(db, user, session_id)
    return [{"role": m.role, "content": m.content, "citations": m.citations} for m in chat.messages]


@router.post("/sessions/{session_id}/messages")
def ask(session_id: int, request: Question, user: CurrentUser, db: DbSession):
    chat = owned_session(db, user, session_id)
    question = request.question.strip()
    if not question:
        raise HTTPException(422, "Write a question first")
    previous = db.scalar(select(Message).where(Message.conversation_id == chat.id,
                         Message.role == "user").order_by(Message.id.desc()).limit(1))
    query = question
    if previous and set(question.lower().split()) & {"it", "that", "this", "its", "those", "they"}:
        query = previous.content + "\nFollow-up: " + question
    broad_request = any(word in question.lower() for word in (
        "summarize", "summarise", "summary", "overview", "quiz", "test me", "practice questions",
        "key points", "main topics", "what is this about", "explain this pdf"
    ))
    chunks = (
        retrieve_document_overview(db, owner_id=user.id, document_id=chat.document_id)
        if broad_request else
        retrieve_chunks(db, owner_id=user.id, document_id=chat.document_id, question=query, limit=3)
    )
    if not chunks and request.mode == "gemini":
        chunks = retrieve_document_overview(db, owner_id=user.id, document_id=chat.document_id)
    citations = []
    if not chunks:
        answer = "I couldn't find supporting information in this PDF."
    elif request.mode == "gemini":
        if not get_settings().gemini_api_key:
            raise HTTPException(503, "Gemini needs a local API key. Use Find evidence to continue.")
        reservation_id = reserve_call(db, user.id)
        try:
            result = generate_grounded_answer(query, chunks)
        except Exception as exc:
            release_call(db, reservation_id)
            raise HTTPException(503, "Gemini could not provide a cited answer. This did not use a StudyForge daily request. Try again or use Find evidence.") from exc
        if not result.citations:
            release_call(db, reservation_id)
            raise HTTPException(503, "Gemini did not cite a source page. This did not use a StudyForge daily request. Try again or use Find evidence.")
        answer = "Gemini · " + result.text
        citations = result.citations
        for cite in citations:
            cite["excerpt"] = next(c.content for c in chunks if c.chunk_id == cite["chunk_id"])
    else:
        top = chunks[0]
        answer = ("Hybrid match · " if top.retrieval_mode == "hybrid" else "Closest passage · ") + top.content + " [S1]"
        citations = [dict(source_label="S1", filename=top.filename, page_number=top.page_number,
                          document_id=top.document_id, chunk_id=top.chunk_id, excerpt=top.content)]
    if previous is None:
        chat.title = question[:80]
    db.add_all([Message(conversation_id=chat.id, role="user", content=question),
                Message(conversation_id=chat.id, role="assistant", content=answer, citations=citations)])
    db.commit()
    return {"content": answer, "citations": citations}
