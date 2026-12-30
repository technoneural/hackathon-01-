import json
import logging
from typing import Optional, Type, TypeVar

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from app.core.config import get_gemini_api_key, get_model_candidates

logger = logging.getLogger("kaamnexa.gemini")

T = TypeVar("T", bound=BaseModel)


class GeminiServiceError(Exception):
    """Base exception for Gemini integration failures."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


class GeminiNotConfiguredError(GeminiServiceError):
    def __init__(self) -> None:
        super().__init__(
            "GEMINI_API_KEY is not configured in environment variables.",
            status_code=503,
        )


class GeminiRateLimitError(GeminiServiceError):
    def __init__(self, detail: str = "Gemini API rate limit exceeded. Please retry shortly.") -> None:
        super().__init__(detail, status_code=429)


class GeminiModelUnavailableError(GeminiServiceError):
    def __init__(self, detail: str = "No configured Gemini model is currently available.") -> None:
        super().__init__(detail, status_code=503)


class GeminiAuthError(GeminiServiceError):
    def __init__(self, detail: str = "Gemini API authentication failed. Check GEMINI_API_KEY.") -> None:
        super().__init__(detail, status_code=502)


class GeminiInvalidOutputError(GeminiServiceError):
    def __init__(self, detail: str = "Gemini returned output that failed schema validation.") -> None:
        super().__init__(detail, status_code=502)


def _sanitize_error(raw: str, api_key: str) -> str:
    if api_key and api_key in raw:
        return raw.replace(api_key, "[REDACTED]")
    return raw


class GeminiService:
    """Centralized, secure backend-only client for the official Google Gen AI SDK."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        self._explicit_api_key = api_key
        self._active_model: Optional[str] = None

    def _get_api_key(self) -> str:
        key = self._explicit_api_key if self._explicit_api_key is not None else get_gemini_api_key()
        if not key:
            raise GeminiNotConfiguredError()
        return key

    def is_configured(self) -> bool:
        key = self._explicit_api_key if self._explicit_api_key is not None else get_gemini_api_key()
        return bool(key)

    def _create_client(self) -> genai.Client:
        api_key = self._get_api_key()
        return genai.Client(api_key=api_key)

    def list_available_models(self) -> list[str]:
        client = self._create_client()
        api_key = self._get_api_key()
        try:
            models = []
            for m in client.models.list():
                name = getattr(m, "name", "") or ""
                if "gemini" in name.lower():
                    models.append(name.removeprefix("models/"))
            return models
        except errors.APIError as exc:
            self._handle_api_error(exc, api_key)
            return []

    def check_connection(self) -> tuple[bool, Optional[str], str]:
        if not self.is_configured():
            return False, None, "GEMINI_API_KEY is missing."

        last_err = "Unknown error"
        for model_name in get_model_candidates():
            try:
                client = self._create_client()
                resp = client.models.generate_content(
                    model=model_name,
                    contents="Reply with OK",
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                    ),
                )
                if getattr(resp, "text", None):
                    self._active_model = model_name
                    return True, model_name, "Live Gemini API connection verified."
            except errors.APIError as exc:
                code = getattr(exc, "code", None)
                last_err = _sanitize_error(str(exc), self._get_api_key())
                if code in (401, 403):
                    return False, None, f"Authentication error ({code}): {last_err}"
                if code == 429:
                    return False, model_name, "Rate limit reached (429) while probing Gemini API."
                # For 404 / 503 / model unavailable, try next candidate
                continue
            except Exception as exc:
                last_err = _sanitize_error(str(exc), self._get_api_key())
                continue
        return False, None, f"Could not connect to Gemini API: {last_err}"

    def _handle_api_error(self, exc: errors.APIError, api_key: str) -> None:
        code = getattr(exc, "code", None)
        msg = _sanitize_error(str(exc), api_key)
        logger.warning("Gemini APIError code=%s msg=%s", code, msg)
        if code == 429:
            raise GeminiRateLimitError(
                "Gemini API rate limit reached (429). Please wait a moment and try again."
            ) from exc
        if code in (401, 403):
            raise GeminiAuthError(
                "Gemini API key was rejected or lacks permission."
            ) from exc
        if code == 404:
            raise GeminiModelUnavailableError(
                f"Requested Gemini model is unavailable: {msg}"
            ) from exc
        raise GeminiServiceError(f"Gemini API error ({code}): {msg}", status_code=502) from exc

    def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
    ) -> tuple[T, str]:
        """Generate and validate structured JSON output against a Pydantic schema."""
        api_key = self._get_api_key()
        client = self._create_client()
        candidates = get_model_candidates()
        if self._active_model and self._active_model in candidates:
            candidates = [self._active_model] + [m for m in candidates if m != self._active_model]

        last_unavailable_error: Optional[Exception] = None
        for model_name in candidates:
            try:
                config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=temperature,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                )
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                )
                raw_text = (getattr(response, "text", None) or "").strip()
                if not raw_text:
                    raise GeminiInvalidOutputError("Gemini returned an empty structured response.")

                try:
                    parsed = response_schema.model_validate_json(raw_text)
                except ValidationError:
                    # Handle markdown code-fenced JSON if a model wraps it
                    cleaned = raw_text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
                    data = json.loads(cleaned)
                    parsed = response_schema.model_validate(data)

                self._active_model = model_name
                return parsed, model_name
            except errors.APIError as exc:
                code = getattr(exc, "code", None)
                if code in (404, 503):
                    last_unavailable_error = exc
                    logger.info("Model %s unavailable (%s), trying fallback.", model_name, code)
                    continue
                self._handle_api_error(exc, api_key)
            except (ValidationError, json.JSONDecodeError) as exc:
                raise GeminiInvalidOutputError(
                    f"Structured AI output failed validation: {exc}"
                ) from exc

        raise GeminiModelUnavailableError(
            f"All candidate Gemini models were unavailable: {last_unavailable_error}"
        )


geminiService = GeminiService()
