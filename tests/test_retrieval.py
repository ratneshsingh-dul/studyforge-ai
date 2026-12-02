from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Document, DocumentChunk, User
from app.services.retrieval import rank_bm25, rank_hybrid, retrieve_chunks, retrieve_document_overview


def test_bm25_ranks_matching_text_and_ignores_unmatched_text() -> None:
    scores = rank_bm25(
        "mitochondria energy",
        ["Mitochondria produce energy in cells", "The history of ancient Rome"],
    )

    assert scores[0] > scores[1]
    assert scores[1] == 0


def test_retrieval_filters_by_owner_and_keeps_page_citations() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        first = User(email="reader1@example.com", password_hash="hash")
        second = User(email="reader2@example.com", password_hash="hash")
        first_document = Document(
            owner=first, original_filename="biology.pdf", storage_name="one.pdf", size_bytes=5, page_count=1, status="ready"
        )
        second_document = Document(
            owner=second, original_filename="other.pdf", storage_name="two.pdf", size_bytes=5, page_count=1, status="ready"
        )
        first_document.chunks.append(
            DocumentChunk(page_number=7, chunk_index=0, content="Mitochondria convert nutrients into usable cellular energy.")
        )
        second_document.chunks.append(
            DocumentChunk(page_number=2, chunk_index=0, content="Mitochondria and energy are explained here too.")
        )
        db.add_all([first, second])
        db.commit()

        results = retrieve_chunks(db, owner_id=first.id, question="How do mitochondria make energy?")
        assert len(results) == 1
        assert results[0].filename == "biology.pdf"
        assert results[0].page_number == 7
        assert retrieve_chunks(db, owner_id=first.id, question="ancient Rome") == []

    engine.dispose()


def test_document_overview_covers_all_pages_and_keeps_owner_boundary() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(email="overview@example.com", password_hash="hash")
        other = User(email="other@example.com", password_hash="hash")
        doc = Document(owner=owner, original_filename="notes.pdf", storage_name="overview.pdf",
                       size_bytes=100, page_count=4, status="ready")
        for page in range(1, 5):
            doc.chunks.append(DocumentChunk(page_number=page, chunk_index=0,
                                            content=f"Topic on page {page}."))
        db.add_all([owner, other])
        db.commit()
        chunks = retrieve_document_overview(db, owner_id=owner.id, document_id=doc.id)
        assert [chunk.page_number for chunk in chunks] == [1, 2, 3, 4]
        assert retrieve_document_overview(db, owner_id=other.id, document_id=doc.id) == []
    engine.dispose()


def test_hybrid_fusion_recovers_semantic_paraphrase():
    assert rank_hybrid([0.0, 0.0], [0.25, 0.72]) == [0.0, 1 / 61]
    assert rank_hybrid([2.0, 0.0], [0.4, 0.3]) == [1 / 61, 0.0]

def test_hybrid_retrieval_caches_vectors_and_filters_owner(monkeypatch):
    from app.config import get_settings
    from app.models import ChunkEmbedding
    from sqlalchemy import select, func
    monkeypatch.setattr(get_settings(), "hybrid_retrieval", True)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "fake-key")
    calls = []
    def fake_embed(texts, *, task_type):
        calls.append(task_type)
        if task_type == "RETRIEVAL_QUERY": return [[1.0, 0.0]]
        return [[1.0, 0.0] if "Recall" in text else [0.0, 1.0] for text in texts]
    monkeypatch.setattr("app.services.retrieval.embed_texts", fake_embed)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(email="hybrid@example.com", password_hash="hash")
        other = User(email="outsider@example.com", password_hash="hash")
        doc = Document(owner=owner, original_filename="notes.pdf", storage_name="hybrid.pdf", size_bytes=5, page_count=2, status="ready")
        doc.chunks.append(DocumentChunk(page_number=1, chunk_index=0, content="Recall measures relevant passages."))
        doc.chunks.append(DocumentChunk(page_number=2, chunk_index=1, content="BM25 matches exact words."))
        db.add_all([owner, other]); db.commit()
        first = retrieve_chunks(db, owner_id=owner.id, document_id=doc.id, question="How much evidence was found?")
        second = retrieve_chunks(db, owner_id=owner.id, document_id=doc.id, question="How much evidence was found?")
        assert first[0].page_number == 1 and first[0].retrieval_mode == "hybrid"
        assert [c.page_number for c in second] == [1]
        assert calls.count("RETRIEVAL_DOCUMENT") == 1
        assert db.scalar(select(func.count()).select_from(ChunkEmbedding)) == 2
        assert retrieve_chunks(db, owner_id=other.id, document_id=doc.id, question="evidence") == []
    engine.dispose()


def test_embedding_outage_falls_back_to_bm25(monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "hybrid_retrieval", True)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "fake-key")
    def unavailable(*args, **kwargs):
        raise RuntimeError("embedding provider unavailable")
    monkeypatch.setattr("app.services.retrieval.embed_texts", unavailable)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        user = User(email="fallback@example.com", password_hash="hash")
        document = Document(owner=user, original_filename="notes.pdf", storage_name="fallback.pdf",
                            size_bytes=1, page_count=1, status="ready")
        document.chunks.append(DocumentChunk(page_number=1, chunk_index=0, content="Recall measures relevant passages."))
        db.add(user); db.commit()
        result = retrieve_chunks(db, owner_id=user.id, document_id=document.id, question="recall")
        assert result[0].page_number == 1
        assert result[0].retrieval_mode == "bm25"
    engine.dispose()
