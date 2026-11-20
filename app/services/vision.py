import mimetypes
from pathlib import Path
from typing import get_args

from google import genai
from google.genai import types

from app.config import GEMINI_API_KEY, GEMINI_VISION_MODEL
from app.schemas import Category, ImageAnalysis, SubjectKey

import time
from dataclasses import dataclass, field

from google.genai import errors
from pydantic import ValidationError

MAX_ATTEMPTS = 5          # total API calls per image
MAX_BAD_OUTPUTS = 2       # schema failures allowed before giving up
BACKOFF_SECONDS = 2       # 2, 4, 8, ... for rate limits and server errors

@dataclass
class CallRecord:
    ok: bool
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None


@dataclass
class VisionResult:
    analysis: ImageAnalysis | None
    calls: list[CallRecord] = field(default_factory=list)
    error: str | None = None

PROMPT = f"""You are tagging photos for a content library. Look at the image and answer in JSON.

- subject: the main subject in plain words, for example "red fox".
- subject_key: exactly one of {list(get_args(SubjectKey))}. Use "other" if the subject is not in the list. Take care to tell look-alike canines apart.
- category: exactly one of {list(get_args(Category))}.
- attributes: 3 to 8 short visual tags (colors, setting, pose, weather, age).
- caption: one factual sentence describing only what is visible.
- confidence: a number from 0.0 to 1.0 for how sure you are of subject_key.
  Use confidence below 0.5 when the image is blurry, has no clear subject, or you cannot tell the species.
"""

_client = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        if not GEMINI_API_KEY or not GEMINI_VISION_MODEL:
            raise RuntimeError("GEMINI_API_KEY and GEMINI_VISION_MODEL must be set")
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def call_model(path: Path) -> tuple[str, int, int]:
    """One API call. Returns (raw_text, input_tokens, output_tokens)."""
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    image = types.Part.from_bytes(data=path.read_bytes(), mime_type=mime)

    response = _get_client().models.generate_content(
        model=GEMINI_VISION_MODEL,
        contents=[image, PROMPT],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ImageAnalysis.model_json_schema(),
            temperature=0,
        ),
    )
    usage = response.usage_metadata
    return (
        response.text or "",
        (usage.prompt_token_count or 0) if usage else 0,
        (usage.candidates_token_count or 0) if usage else 0,
    )


def describe_image(path: Path) -> VisionResult:
    """Tag one image. Never raises: failures come back in the result."""
    calls: list[CallRecord] = []
    bad_outputs = 0

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            text, in_tok, out_tok = call_model(path)
        except errors.APIError as error:
            calls.append(CallRecord(ok=False, error=f"api error {error.code}"))
            if error.code == 429 or (error.code or 0) >= 500:
                time.sleep(BACKOFF_SECONDS * 2 ** (attempt - 1))
                continue
            return VisionResult(None, calls, f"api error {error.code}")
        except Exception as error:  # network problems, missing file, bad config
            calls.append(CallRecord(ok=False, error=type(error).__name__))
            return VisionResult(None, calls, type(error).__name__)

        try:
            analysis = ImageAnalysis.model_validate_json(text)
        except ValidationError:
            calls.append(CallRecord(False, in_tok, out_tok, "schema validation failed"))
            bad_outputs += 1
            if bad_outputs >= MAX_BAD_OUTPUTS:
                return VisionResult(None, calls, "schema validation failed")
            continue

        calls.append(CallRecord(True, in_tok, out_tok))
        return VisionResult(analysis, calls)

    return VisionResult(None, calls, "gave up after retries")