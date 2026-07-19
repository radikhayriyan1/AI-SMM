"""Загрузка конфигурации из окружения (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    # Режим работы LLM: "mock" | "yandex"
    llm_mode: str = os.getenv("LLM_MODE", "mock").strip().lower()

    # YandexGPT
    yandex_folder_id: str = os.getenv("YANDEX_FOLDER_ID", "")
    yandex_api_key: str = os.getenv("YANDEX_API_KEY", "")
    yandex_model: str = os.getenv("YANDEX_MODEL", "yandexgpt/latest")

    # Langfuse
    langfuse_public_key: str = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    langfuse_secret_key: str = os.getenv("LANGFUSE_SECRET_KEY", "")
    langfuse_host: str = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    # Лимит циклов доработки Copywriter <-> Editor
    max_revisions: int = int(os.getenv("MAX_REVISIONS", "3"))

    @property
    def langfuse_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @property
    def yandex_model_uri(self) -> str:
        """URI модели в формате gpt://<folder_id>/<model>."""
        return f"gpt://{self.yandex_folder_id}/{self.yandex_model}"


settings = Settings()
