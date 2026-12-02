"""Gemini embeddings with a small output dimension and batched document requests."""
from google import genai
from google.genai import types

from app.config import get_settings

MODEL = "gemini-embedding-001"
DIMENSIONS = 768

def embed_texts(texts: list[str], *, task_type: str) -> list[list[float]]:
    if not texts:
        return []
    key = get_settings().gemini_api_key
    if not key:
        raise RuntimeError("Gemini embedding key is not configured")
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=30000, retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        vectors = []
        for start in range(0, len(texts), 32):
            batch = texts[start:start + 32]
            response = client.models.embed_content(
                model=MODEL, contents=batch,
                config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=DIMENSIONS),
            )
            if len(response.embeddings or []) != len(batch):
                raise RuntimeError("Embedding response did not match the request")
            vectors.extend([list(item.values) for item in response.embeddings])
        return vectors
    finally:
        client.close()
