import logging
import time
from dataclasses import dataclass, field

from google import genai
from google.genai import errors

from app.config import GEMINI_API_KEY, GEMINI_EMBEDDING_MODEL

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 4
MAX_RATE_LIMIT_HITS = 2
RATE_LIMIT_WAIT = 30
BACKOFF_SECONDS = 2


@dataclass
class EmbedCall:
    ok: bool
    input_tokens: int = 0        # an estimate (characters / 4), the API may not report tokens
    error: str | None = None


@dataclass
class EmbedResult:
    vectors: list[list[float]] | None
    calls: list[EmbedCall] = field(default_factory=list)
    error: str | None = None
    rate_limited: bool = False


class EmbeddingCountError(Exception):
    pass


def format_query(text: str) -> str:
    """Format for the post (the thing we search with)."""
    return f"task: search result | query: {text}"


def format_document(text: str, title: str | None = None) -> str:
    """Format for the image description (the thing we search in)."""
    return f"title: {title or 'none'} | text: {text}"


_client = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        if not GEMINI_API_KEY or not GEMINI_EMBEDDING_MODEL:
            raise RuntimeError("GEMINI_API_KEY and GEMINI_EMBEDDING_MODEL must be set")
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def _call(texts: list[str]) -> list[list[float]]:
    response = _get_client().models.embed_content(
        model=GEMINI_EMBEDDING_MODEL,
        contents=texts,
    )
    vectors = [list(e.values) for e in (response.embeddings or [])]
    if len(vectors) != len(texts):
        raise EmbeddingCountError(f"sent {len(texts)} texts, got {len(vectors)} vectors")
    return vectors


def embed_texts(texts: list[str]) -> EmbedResult:
    """One logical request with retries. Never raises: failures come back in the result."""
    calls: list[EmbedCall] = []
    estimate = sum(len(t) for t in texts) // 4
    rate_hits = 0

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            vectors = _call(texts)
        except EmbeddingCountError as error:
            logger.warning("embedding count mismatch: %s", error)
            calls.append(EmbedCall(False, estimate, "wrong number of vectors"))
            return EmbedResult(None, calls, "wrong number of vectors")
        except errors.APIError as error:
            logger.warning("embedding api error %s: %s", error.code, str(error)[:300])
            calls.append(EmbedCall(False, 0, f"api error {error.code}"))
            if error.code == 429:
                rate_hits += 1
                if rate_hits >= MAX_RATE_LIMIT_HITS:
                    return EmbedResult(None, calls, "rate limited", rate_limited=True)
                time.sleep(RATE_LIMIT_WAIT)
                continue
            if (error.code or 0) >= 500:
                time.sleep(BACKOFF_SECONDS * 2 ** (attempt - 1))
                continue
            return EmbedResult(None, calls, f"api error {error.code}")
        except Exception as error:
            logger.warning("embedding failed: %s", type(error).__name__)
            calls.append(EmbedCall(False, 0, type(error).__name__))
            return EmbedResult(None, calls, type(error).__name__)

        calls.append(EmbedCall(True, estimate))
        return EmbedResult(vectors, calls)

    return EmbedResult(None, calls, "gave up after retries")

def embed_text(text: str) -> EmbedResult:
    """The normal way to embed with gemini-embedding-2: one text per request."""
    return embed_texts([text])

def image_text(row:dict) -> str:
    """row needs: subject, caption, attributes."""
    attributes = ", ".join(row["attributes"] or [])
    return format_document(f"{row['caption']} Attributes: {attributes}", title=row["subject"])

def post_text(row: dict) -> str:
    """row needs: title, body."""
    return format_query(f"{row['title']}. {row['body']}")