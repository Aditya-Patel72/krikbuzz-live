"""Google Gemini SDK wrapper with timeout and safe fallback."""
import logging
import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="gemini-ai")


def _get_api_key_and_model() -> tuple[str, str, float]:
    try:
        from flask import current_app
        api_key = current_app.config.get("GEMINI_API_KEY", "")
        model = current_app.config.get("GEMINI_MODEL", "gemini-2.0-flash")
        timeout = float(current_app.config.get("AI_TIMEOUT_SECONDS", 4.0))
        return api_key, model, timeout
    except RuntimeError:
        return (
            os.getenv("GEMINI_API_KEY", ""),
            os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
            float(os.getenv("AI_TIMEOUT_SECONDS", "4.0")),
        )


def is_ai_configured() -> bool:
    api_key, _, _ = _get_api_key_and_model()
    return bool(api_key and api_key != "your-gemini-api-key-here")


def generate_text(prompt: str, system_instruction: str | None = None, timeout: float | None = None) -> str | None:
    """Call Google Gemini with a strict timeout. Returns None on outage or missing key."""
    api_key, model_name, default_timeout = _get_api_key_and_model()
    if not api_key or api_key == "your-gemini-api-key-here":
        return None

    effective_timeout = timeout if timeout is not None else default_timeout

    def _call() -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        config = types.GenerateContentConfig(
            temperature=0.3,
            max_output_tokens=200,
        )
        if system_instruction:
            config.system_instruction = system_instruction
        resp = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=config,
        )
        return (resp.text or "").strip()

    future = _executor.submit(_call)
    try:
        text = future.result(timeout=effective_timeout)
        return text if text else None
    except FuturesTimeoutError:
        logger.warning("Gemini API call timed out after %.1fs", effective_timeout)
        return None
    except Exception as exc:
        logger.warning("Gemini API error: %s", exc)
        return None
