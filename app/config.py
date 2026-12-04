"""Application configuration loaded from environment variables.

python-dotenv loads .env without overriding already-set shell variables
(override=False). Docker / CI environment values always take priority.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

_env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_env_path, override=False)


class _Settings:
    # HRIS
    hris_base_url: str = os.getenv("HRIS_BASE_URL", "http://localhost:8080")
    hris_api_key: str = os.getenv("HRIS_API_KEY", "")

    # LLM — primary endpoint
    llm_provider: str = os.getenv("LLM_PROVIDER", "anthropic")
    llm_model: str = os.getenv("LLM_MODEL", "claude-sonnet-5-5")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.anthropic.com")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")

    # LLM — Central India endpoint (data-residency for IN employees)
    llm_cin_base_url: str = os.getenv("LLM_CIN_BASE_URL", "")
    llm_cin_api_key: str = os.getenv("LLM_CIN_API_KEY", "")

    # Embeddings (reserved for future use)
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    embedding_base_url: str = os.getenv("EMBEDDING_BASE_URL", "https://api.openai.com/v1")
    embedding_api_key: str = os.getenv("EMBEDDING_API_KEY", "")

    @property
    def llm_cin_enabled(self) -> bool:
        return bool(self.llm_cin_base_url and self.llm_cin_api_key)


settings = _Settings()
