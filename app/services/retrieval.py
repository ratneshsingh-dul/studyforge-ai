import math
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import ChunkEmbedding, Document, DocumentChunk
from app.services.embeddings import MODEL, embed_texts

TOKEN_PATTERN = re.compile(r"[a-z0-9]+", re.IGNORECASE)


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: int
    document_id: int
    filename: str
    page_number: int
    content: str
    score: float
    retrieval_mode: str = "bm25"


def tokenize(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.lower())


def rank_bm25(query: str, documents: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Score documents with BM25, a compact lexical retrieval baseline."""
    query_terms = set(tokenize(query)) - set("what how which is are do does did of in for to a an the and why me tell it its that this follow up".split())
    tokenized = [tokenize(document) for document in documents]
    count = len(tokenized)
    if not query_terms or not count:
        return [0.0] * count

    average_length = sum(map(len, tokenized)) / count or 1.0
    document_frequency: dict[str, int] = {}
    term_frequencies: list[dict[str, int]] = []
    for terms in tokenized:
        frequencies: dict[str, int] = {}
        for term in terms:
            frequencies[term] = frequencies.get(term, 0) + 1
        term_frequencies.append(frequencies)
        for term in frequencies:
            document_frequency[term] = document_frequency.get(term, 0) + 1

    scores: list[float] = []
    for frequencies, terms in zip(term_frequencies, tokenized):
        score = 0.0
        length = len(terms)
        for term in query_terms:
            frequency = frequencies.get(term, 0)
            if frequency == 0:
                continue
            inverse_document_frequency = math.log(
                1 + (count - document_frequency[term] + 0.5) / (document_frequency[term] + 0.5)
            )
            denominator = frequency + k1 * (1 - b + b * length / average_length)
            score += inverse_document_frequency * frequency * (k1 + 1) / denominator
        scores.append(score)
    return scores


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def rank_hybrid(lexical: list[float], semantic: list[float], threshold: float = 0.62) -> list[float]:
    """Fuse eligible BM25 and dense candidates with reciprocal rank fusion."""
    if len(lexical) != len(semantic):
        raise ValueError("Ranking lists must have the same length")
    fused = [0.0] * len(lexical)
    bm25_order = sorted((i for i, score in enumerate(lexical) if score > 0),
                        key=lambda i: lexical[i], reverse=True)
    dense_order = sorted((i for i, score in enumerate(semantic) if score >= threshold),
                        key=lambda i: semantic[i], reverse=True)
    for rank, index in enumerate(bm25_order, 1):
        fused[index] += 1 / (60 + rank)
    for rank, index in enumerate(dense_order, 1):
        fused[index] += 1 / (60 + rank)
    return fused


def semantic_scores(db: Session, rows: list[tuple], question: str) -> list[float]:
    """Backfill document vectors once, then embed only the query on later searches."""
    chunk_ids = [chunk.id for chunk, _ in rows]
    cached = {item.chunk_id: item for item in db.scalars(
        select(ChunkEmbedding).where(ChunkEmbedding.chunk_id.in_(chunk_ids), ChunkEmbedding.model_name == MODEL)
    )}
    missing = [(chunk, document) for chunk, document in rows if chunk.id not in cached]
    if missing:
        vectors = embed_texts([chunk.content for chunk, _ in missing], task_type="RETRIEVAL_DOCUMENT")
        for (chunk, _), vector in zip(missing, vectors):
            item = ChunkEmbedding(chunk_id=chunk.id, model_name=MODEL, vector=vector)
            db.add(item)
            cached[chunk.id] = item
        db.commit()
    query_vector = embed_texts([question], task_type="RETRIEVAL_QUERY")[0]
    return [cosine_similarity(query_vector, cached[chunk.id].vector) for chunk, _ in rows]


def retrieve_chunks(
    db: Session,
    *,
    owner_id: int,
    question: str,
    document_id: int | None = None,
    limit: int = 4,
) -> list[RetrievedChunk]:
    """Retrieve relevant page chunks, always filtering by server-authenticated owner."""
    statement = (
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(Document.owner_id == owner_id, Document.status == "ready")
    )
    if document_id is not None:
        statement = statement.where(Document.id == document_id)

    rows = db.execute(statement).all()
    if not rows:
        return []
    lexical = rank_bm25(question, [chunk.content for chunk, _ in rows])
    mode = "bm25"
    scores = lexical
    settings = get_settings()
    if settings.hybrid_retrieval and settings.gemini_api_key:
        try:
            scores = rank_hybrid(lexical, semantic_scores(db, rows, question))
            mode = "hybrid"
        except Exception:
            # A provider outage must not break local evidence search.
            scores = lexical
    ranked = sorted(enumerate(scores), key=lambda item: item[1], reverse=True)
    results: list[RetrievedChunk] = []
    for row_index, score in ranked:
        if score <= 0:
            break
        chunk, document = rows[row_index]
        results.append(
            RetrievedChunk(
                chunk_id=chunk.id,
                document_id=document.id,
                filename=document.original_filename,
                page_number=chunk.page_number,
                content=chunk.content,
                score=score,
                retrieval_mode=mode,
            )
        )
        if len(results) >= limit:
            break
    return results



def retrieve_document_overview(
    db: Session, *, owner_id: int, document_id: int, max_chars: int = 30000
) -> list[RetrievedChunk]:
    """Return page excerpts across a document for broad summary requests."""
    rows = db.execute(
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(Document.owner_id == owner_id, Document.id == document_id, Document.status == "ready")
        .order_by(DocumentChunk.page_number, DocumentChunk.chunk_index)
    ).all()
    if not rows:
        return []
    total = sum(len(chunk.content) for chunk, _ in rows)
    if total <= max_chars:
        selected = rows
    else:
        # Sample from the entire PDF, including the beginning and end.
        target = max(2, max_chars // max(1, total // len(rows)))
        indexes = sorted({round(i * (len(rows) - 1) / (target - 1)) for i in range(target)})
        selected = [rows[i] for i in indexes]
    return [
        RetrievedChunk(chunk.id, document.id, document.original_filename,
                       chunk.page_number, chunk.content, 1.0)
        for chunk, document in selected
    ]
