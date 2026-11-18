from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openai_api_key: SecretStr
    database_url: SecretStr
    agent_model: str = "gpt-6-luna"  # chosen 2026-11-11, see evals/baselines/
    judge_model: str = (
        "gpt-5-mini"  # unused yet; pick a stronger model in phase 4 (this one retires Dec 2026)
    )
    embedding_model: str = "text-embedding-3-small"


@lru_cache
def get_settings() -> Settings:
    return Settings()
