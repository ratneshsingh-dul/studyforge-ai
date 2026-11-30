from types import SimpleNamespace

import pytest

from app.services import gemini
from app.services.gemini import GeminiNotConfiguredError, InvalidCitationError
from app.services.retrieval import RetrievedChunk


def sample_chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=9,
        document_id=4,
        filename="biology.pdf",
        page_number=3,
        content="Mitochondria release energy from nutrients during cellular respiration.",
        score=1.3,
    )


def test_gemini_answer_maps_only_real_sources(monkeypatch) -> None:
    class FakeModels:
        def generate_content(self, **kwargs):
            assert "[S1] Source: biology.pdf, page 3" in kwargs["contents"]
            assert "outside knowledge" in kwargs["config"].system_instruction
            return SimpleNamespace(text="Mitochondria release energy during respiration [S1].")

    class FakeClient:
        models = FakeModels()

        def __init__(self, api_key, **kwargs):
            assert api_key == "test-key"

        def close(self):
            pass

    monkeypatch.setattr(gemini.genai, "Client", FakeClient)
    monkeypatch.setattr(gemini, "get_settings", lambda: SimpleNamespace(gemini_api_key="test-key", gemini_model="test-model"))

    answer = gemini.generate_grounded_answer("What does it do?", [sample_chunk()])

    assert answer.text.endswith("[S1].")
    assert answer.citations[0]["page_number"] == 3
    assert answer.citations[0]["filename"] == "biology.pdf"


def test_gemini_abstains_without_evidence_or_key(monkeypatch) -> None:
    monkeypatch.setattr(gemini, "get_settings", lambda: SimpleNamespace(gemini_api_key="", gemini_model="test-model"))
    abstention = gemini.generate_grounded_answer("What is photosynthesis?", [])
    assert abstention.citations == []
    assert "couldn't find supporting information" in abstention.text

    with pytest.raises(GeminiNotConfiguredError):
        gemini.generate_grounded_answer("What does it do?", [sample_chunk()])


def test_gemini_rejects_an_invented_source_label(monkeypatch) -> None:
    class FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace(text="It makes energy [S7].")

    class FakeClient:
        models = FakeModels()

        def __init__(self, api_key, **kwargs):
            pass

        def close(self):
            pass

    monkeypatch.setattr(gemini.genai, "Client", FakeClient)
    monkeypatch.setattr(gemini, "get_settings", lambda: SimpleNamespace(gemini_api_key="test-key", gemini_model="test-model"))
    with pytest.raises(InvalidCitationError):
        gemini.generate_grounded_answer("What does it do?", [sample_chunk()])

