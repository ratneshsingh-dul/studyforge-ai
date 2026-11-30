"""Extractive revision notes and deterministic fill-in-the-blank practice."""
import re
from collections import Counter

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.auth import DbSession
from app.chat import owned_document
from app.dependencies import CurrentUser
from app.models import DocumentChunk, Practice

router = APIRouter(prefix="/api/documents", tags=["revision"])
WORDS = re.compile(r"[A-Za-z][A-Za-z-]{3,}")
COMMON = set("these those with from that this where when what which than their then they there using into through each also such have been will your between".split())


def study_items(db, doc):
    chunks = db.scalars(select(DocumentChunk).where(DocumentChunk.document_id == doc.id)
                       .order_by(DocumentChunk.page_number, DocumentChunk.chunk_index)).all()
    frequency = Counter(w.lower() for chunk in chunks for w in WORDS.findall(chunk.content))
    passage_counts = Counter(term for c in chunks for term in set(w.lower() for w in WORDS.findall(c.content)))
    items = []
    pages = set()
    for chunk in chunks:
        if chunk.page_number in pages:
            continue
        sentences = re.split(r"(?<=[.!?])\s+", chunk.content)
        line = next((s for s in sentences if len(s.split()) >= 5), chunk.content)[:440]
        terms = [w for w in WORDS.findall(line) if w.lower() not in COMMON]
        if not terms:
            continue
        term = max(terms, key=lambda w: (-passage_counts[w.lower()], frequency[w.lower()], len(w)))
        blank = re.sub(r"\b" + re.escape(term) + r"\b", "____", line, flags=re.I)
        items.append(dict(id=chunk.id, page=chunk.page_number, note=line, prompt=blank, answer=term))
        pages.add(chunk.page_number)
        if len(items) == 20:
            break
    return items


@router.get("/{doc_id}/revision")
def revision(doc_id: int, user: CurrentUser, db: DbSession):
    doc = owned_document(db, user, doc_id)
    attempts = list(db.scalars(select(Practice).where(Practice.document_id == doc.id, Practice.owner_id == user.id)))
    misses = Counter(a.page for a in attempts if not a.correct)
    return {"cards": study_items(db, doc), "attempts": len(attempts),
            "correct": sum(a.correct for a in attempts),
            "review_pages": [page for page, _ in misses.most_common(3)]}


class Guess(BaseModel):
    card_id: int
    answer: str = Field(min_length=1, max_length=100)


@router.post("/{doc_id}/practice")
def grade(doc_id: int, guess: Guess, user: CurrentUser, db: DbSession):
    doc = owned_document(db, user, doc_id)
    card = next((c for c in study_items(db, doc) if c["id"] == guess.card_id), None)
    if card is None:
        raise HTTPException(404, "Card not found")
    correct = guess.answer.strip().casefold() == card["answer"].casefold()
    db.add(Practice(document_id=doc.id, owner_id=user.id, page=card["page"], correct=correct))
    db.commit()
    return {"correct": correct, "answer": card["answer"], "page": card["page"]}

