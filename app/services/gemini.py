import re
from dataclasses import dataclass

from google import genai
from google.genai import types

from app.config import get_settings
from app.services.retrieval import RetrievedChunk

SOURCE_MARKER = re.compile(r"\[S(\d+)\]")


class GeminiNotConfiguredError(RuntimeError):
    """Raised when a request needs Gemini but no API key is configured."""


class InvalidCitationError(RuntimeError):
    """Raised if the model invents a source label not supplied by retrieval."""


@dataclass(frozen=True)
class GroundedAnswer:
    text: str
    citations: list[dict[str, int | str]]


def generate_grounded_answer(question: str, chunks: list[RetrievedChunk]) -> GroundedAnswer:
    if not chunks:
        return GroundedAnswer(
            text="I couldn't find supporting information in your uploaded materials. Try another question or upload a relevant PDF.",
            citations=[],
        )

    settings = get_settings()
    if not settings.gemini_api_key:
        raise GeminiNotConfiguredError("Gemini is not configured. Add GEMINI_API_KEY to your local .env file.")

    labeled_sources = [
        f"[S{index}] Source: {chunk.filename}, page {chunk.page_number}\n{chunk.content}"
        for index, chunk in enumerate(chunks, start=1)
    ]
    system_instruction = (
        "You are StudyForge, a careful study assistant. Answer using only the supplied source excerpts. "
        "If they do not support an answer, say that the uploaded material does not contain enough information. "
        "Do not rely on outside knowledge. Cite each factual statement with one or more exact labels such as [S1]. "
        "Never invent a source label, filename, or page number. Keep the explanation clear and useful for a student. "
        "For a summary, cover the main themes across the supplied pages and put source labels after each claim. "
        "Follow a requested word limit as closely as possible. Return no uncited factual summary."
    )
    prompt = "SOURCE EXCERPTS\n\n" + "\n\n".join(labeled_sources) + f"\n\nQUESTION\n{question}"

    client = genai.Client(api_key=settings.gemini_api_key, http_options=types.HttpOptions(timeout=25000, retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.2,
                max_output_tokens=400,
            ),
        )
        answer_text = (response.text or "").strip()
    finally:
        client.close()

    if not answer_text:
        raise RuntimeError("Gemini returned an empty answer")

    supplied_labels = {str(index) for index in range(1, len(chunks) + 1)}
    invented_labels = {label for label in SOURCE_MARKER.findall(answer_text) if label not in supplied_labels}
    if invented_labels:
        raise InvalidCitationError("The answer included a source label that was not retrieved")

    used_labels = set(SOURCE_MARKER.findall(answer_text))
    if not used_labels:
        return GroundedAnswer("The excerpts do not provide a cited answer to this question.", [])
    citations = [
        {
            "source_label": f"S{index}",
            "document_id": chunk.document_id,
            "filename": chunk.filename,
            "page_number": chunk.page_number,
            "chunk_id": chunk.chunk_id,
        }
        for index, chunk in enumerate(chunks, start=1)
        if str(index) in used_labels
    ]
    return GroundedAnswer(text=answer_text, citations=citations)


