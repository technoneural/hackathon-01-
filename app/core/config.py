import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_LOCAL_PATH = BASE_DIR / ".env.local"

if ENV_LOCAL_PATH.exists():
    load_dotenv(dotenv_path=ENV_LOCAL_PATH, override=False)


def get_gemini_api_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()


# Preferred stable Gemini models ordered from newest/recommended to fallback
DEFAULT_MODEL_CANDIDATES = [
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
]


def get_model_candidates() -> list[str]:
    configured = os.getenv("GEMINI_MODEL", "").strip()
    if configured:
        return [configured] + [m for m in DEFAULT_MODEL_CANDIDATES if m != configured]
    return list(DEFAULT_MODEL_CANDIDATES)
