"""Определение состояния (State), которое передаётся между агентами в графе."""

from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict


class PostDraft(TypedDict):
    """Один пост, проходящий через пайплайн."""

    topic: str            # тема из контент-плана
    format: str           # формат поста (обучающий, вовлекающий и т.д.)
    brief: str            # ТЗ от Стратега на конкретный пост
    draft: str            # текущий текст Копирайтера
    editor_verdict: str   # "approved" | "rejected"
    editor_feedback: str  # комментарии Редактора
    revisions: int        # сколько раз пост уже дорабатывался
    published: str        # финальный текст от Паблишера


class SMMState(TypedDict, total=False):
    """
    Общее состояние графа.

    `messages` — накопительный лог общения агентов (каждый агент читает
    предыдущую переписку и дописывает свой результат), что и требуется
    в задании: передача контекста по цепочке.
    """

    # Вход пользователя
    niche: str
    task: str

    # Накопительный лог общения (append-only)
    messages: Annotated[list[dict], operator.add]

    # Артефакты пайплайна
    content_plan: str
    posts: list[PostDraft]

    # Указатель на пост, который сейчас обрабатывается
    current_index: int

    # Финальный сборный результат
    final_output: str


Verdict = Literal["approved", "rejected"]
