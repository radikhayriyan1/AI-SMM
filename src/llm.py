"""
LLM-клиент.

Поддерживает два режима:
  * "yandex" — реальные вызовы YandexGPT через OpenAI-совместимый эндпоинт
    Yandex Cloud (`https://llm.api.cloud.yandex.net/v1`) с помощью langchain-openai.
    Каждый вызов трейсится в Langfuse через CallbackHandler.
  * "mock"   — детерминированный генератор демо-контента, чтобы пайплайн можно
    было запустить и проверить логику графа без API-ключей.

В обоих режимах возвращается LLMResult с текстом и оценкой токенов, что
используется для таблиц потребления токенов в отчёте.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .config import settings


@dataclass
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    model: str

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class LLMClient:
    mode: str = field(default_factory=lambda: settings.llm_mode)

    def __post_init__(self) -> None:
        self._chat = None
        self._lf_handler = None
        if self.mode == "yandex":
            self._init_yandex()

    # ------------------------------------------------------------------ yandex
    def _init_yandex(self) -> None:
        from langchain_openai import ChatOpenAI

        self._chat = ChatOpenAI(
            base_url="https://llm.api.cloud.yandex.net/v1",
            api_key=settings.yandex_api_key,
            model=settings.yandex_model_uri,
            temperature=0.6,
            timeout=60,
        )

        if settings.langfuse_enabled:
            from langfuse.langchain import CallbackHandler

            self._lf_handler = CallbackHandler()

    # ------------------------------------------------------------------ public
    def generate(self, role: str, system_prompt: str, user_prompt: str) -> LLMResult:
        """Единая точка вызова модели для всех агентов."""
        if self.mode == "yandex":
            return self._generate_yandex(role, system_prompt, user_prompt)
        return self._generate_mock(role, system_prompt, user_prompt)

    # ------------------------------------------------------------------ impl
    def _generate_yandex(self, role: str, system_prompt: str, user_prompt: str) -> LLMResult:
        from langchain_core.messages import HumanMessage, SystemMessage

        messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        config = {"run_name": role, "metadata": {"agent": role}}
        if self._lf_handler is not None:
            config["callbacks"] = [self._lf_handler]

        start = time.perf_counter()
        response = self._chat.invoke(messages, config=config)
        latency = time.perf_counter() - start

        usage = getattr(response, "usage_metadata", None) or {}
        in_tok = usage.get("input_tokens") or estimate_tokens(system_prompt + user_prompt)
        out_tok = usage.get("output_tokens") or estimate_tokens(response.content)

        return LLMResult(
            text=response.content,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_s=latency,
            model=settings.yandex_model,
        )

    def _generate_mock(self, role: str, system_prompt: str, user_prompt: str) -> LLMResult:
        from .mock import mock_response

        start = time.perf_counter()
        text = mock_response(role, user_prompt)
        # имитируем сетевую задержку, разную для разных агентов
        time.sleep(MOCK_LATENCY.get(role, 0.2))
        latency = time.perf_counter() - start

        return LLMResult(
            text=text,
            input_tokens=estimate_tokens(system_prompt + user_prompt),
            output_tokens=estimate_tokens(text),
            latency_s=latency,
            model="mock-yandexgpt",
        )


# Имитация относительной "скорости" агентов (для наглядных таблиц latency)
MOCK_LATENCY = {
    "Strategist": 0.9,
    "Copywriter": 0.6,
    "Editor": 0.4,
    "Publisher": 0.5,
}


def estimate_tokens(text: str) -> int:
    """
    Грубая оценка токенов. Для кириллицы токенизаторы дают ~1 токен на 2-3
    символа; берём ~3 символа/токен как консервативную оценку.
    """
    if not text:
        return 0
    return max(1, len(text) // 3)
