"""Построение графа LangGraph: маршрутизация состояния между агентами."""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .agents import (
    copywriter_node,
    editor_node,
    publisher_node,
    route_after_editor,
    route_after_publisher,
    strategist_node,
)
from .state import SMMState


def finalize_node(state: SMMState) -> dict:
    """Собирает финальный отчёт: контент-план + все опубликованные посты."""
    parts = ["# Финальный результат SMM-отдела\n", "## Контент-план на неделю\n", state["content_plan"], "\n## Готовые посты (версия Паблишера)\n"]
    for i, post in enumerate(state["posts"], start=1):
        parts.append(f"\n### Пост {i} — {post['topic']}")
        parts.append(f"_Формат: {post['format']} · доработок: {post['revisions']}_\n")
        parts.append(post["published"] or post["draft"])
    return {"final_output": "\n".join(parts)}


def build_graph():
    graph = StateGraph(SMMState)

    graph.add_node("strategist", strategist_node)
    graph.add_node("copywriter", copywriter_node)
    graph.add_node("editor", editor_node)
    graph.add_node("publisher", publisher_node)
    graph.add_node("finalize", finalize_node)

    # Пользователь -> Strategist -> Copywriter -> Editor
    graph.add_edge(START, "strategist")
    graph.add_edge("strategist", "copywriter")
    graph.add_edge("copywriter", "editor")

    # Условный переход после Редактора (обратная связь / доработка)
    graph.add_conditional_edges(
        "editor",
        route_after_editor,
        {"revise": "copywriter", "publish": "publisher"},
    )

    # После Паблишера: следующий пост или завершение
    graph.add_conditional_edges(
        "publisher",
        route_after_publisher,
        {"next_post": "copywriter", "done": "finalize"},
    )

    graph.add_edge("finalize", END)

    return graph.compile()
