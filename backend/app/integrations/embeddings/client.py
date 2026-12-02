"""Turn text into embedding vectors (Gemini API or a local service).

This is the only place that calls the embedding model, the same way
app/integrations/llm/client.py is the only place that calls the chat
model. The vectors are stored in PostgreSQL through pgvector and are
used for the knowledge search (RAG).
"""

import asyncio

import httpx

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.core.config import get_settings
from app.core.errors import AppError


class EmbeddingError(AppError):
    status_code = 502
    code = "embedding_error"
    default_message = "The embedding service could not answer right now. Please try again."


def _make_client() -> genai.Client:
    settings = get_settings()
    key_value = settings.LLM_API_KEY_VALUE
    client_kwargs: dict = {"api_key": key_value}
    if settings.GEMINI_BASE_URL:
        http_options: dict = {"base_url": settings.GEMINI_BASE_URL}
        proxy_token = settings.GEMINI_PROXY_TOKEN.get_secret_value()
        if proxy_token:
            http_options["headers"] = {"x-proxy-token": proxy_token}
        client_kwargs["http_options"] = types.HttpOptions(**http_options)
    return genai.Client(**client_kwargs)


async def _embed_local(texts: list[str], prefix: str) -> list[list[float]]:
    """Embed through the local Text Embeddings Inference service.

    The multilingual-e5 model expects every document to start with
    "passage: " and every search question with "query: "; the caller
    picks the prefix, this function only does the HTTP call.
    """
    settings = get_settings()
    url = settings.EMBEDDING_URL.rstrip("/") + "/embed"
    payload = {"inputs": [prefix + text for text in texts], "normalize": True}
    try:
        async with httpx.AsyncClient(timeout=120.0) as http:
            response = await http.post(url, json=payload)
            response.raise_for_status()
            vectors = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise EmbeddingError() from error
    if len(vectors) != len(texts) or any(
        len(vector) != settings.EMBEDDING_DIM for vector in vectors
    ):
        raise EmbeddingError()
    return [[float(value) for value in vector] for vector in vectors]


async def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts; one vector per text, in the same order."""
    if not texts:
        return []
    settings = get_settings()
    if settings.EMBEDDING_PROVIDER == "local":
        return await _embed_local(texts, "passage: ")
    client = _make_client()
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            result = await client.aio.models.embed_content(
                model=settings.EMBEDDING_MODEL,
                contents=texts,
                config=types.EmbedContentConfig(
                    output_dimensionality=settings.EMBEDDING_DIM
                ),
            )
            return [list(item.values) for item in result.embeddings]
        except genai_errors.ServerError as error:
            # A busy model usually answers on a retry a moment later.
            last_error = error
            if attempt < 2:
                await asyncio.sleep(2 * (attempt + 1))
        except genai_errors.APIError as error:
            raise EmbeddingError() from error
    raise EmbeddingError() from last_error


async def embed_text(text: str) -> list[float]:
    """Embed one text (used for a search question)."""
    settings = get_settings()
    if settings.EMBEDDING_PROVIDER == "local":
        vectors = await _embed_local([text], "query: ")
        return vectors[0]
    vectors = await embed_texts([text])
    return vectors[0]
