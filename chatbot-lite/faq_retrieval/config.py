"""Runtime configuration: the single typed source of truth for every environment-driven setting.

`get_settings()` reads the environment on each call (it is deliberately not cached, so a test or a shell that
changes an env var sees the change immediately). Values are validated by pydantic, so a malformed one (say
`FAQ_CANDIDATES=abc`) raises a `ValidationError` that names the field. Defaults live here and nowhere else.
"""

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict

DEFAULT_SOURCE_DIR = Path(__file__).resolve().parent.parent / "hotel_source"

# Settings field -> the environment variable it is read from.
_ENV_VARS = {
    "ollama_model": "OLLAMA_MODEL",
    "ollama_host_url": "OLLAMA_HOST_URL",
    "faq_candidates": "FAQ_CANDIDATES",
    "faq_db_path": "FAQ_DB_PATH",
    "faq_source_dir": "FAQ_SOURCE_DIR",
    "faq_model_dir": "FAQ_MODEL_DIR",
}


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    # --- Local LLM (Ollama) ---
    ollama_model: str = "qwen2.5:7b"
    ollama_host_url: str = "http://localhost:11434"
    # Number of retrieved FAQs shown to the LLM judge.
    faq_candidates: int = 3

    # --- Data ---
    faq_db_path: str = "faq.db"
    # One `id_<hotel_id>.jsonl` file per hotel.
    faq_source_dir: Path = DEFAULT_SOURCE_DIR
    # Where the embedding model is downloaded to / loaded from.
    faq_model_dir: str = "models"


def get_settings() -> Settings:
    """Settings from the current environment; unset variables take the defaults above."""
    return Settings(**{field: os.environ[var] for field, var in _ENV_VARS.items() if var in os.environ})
