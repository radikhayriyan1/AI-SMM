"""Агенты-узлы графа: Strategist, Copywriter, Editor, Publisher."""

from __future__ import annotations

import re

from .config import settings
from .llm import LLMClient, LLMResult
from .prompts import (
    COPYWRITER_SYSTEM,
    EDITOR_SYSTEM,
    PUBLISHER_SYSTEM,
    STRATEGIST_SYSTEM,
)
from .state import SMMState

llm = LLMClient()


def _log(role: str, phase: str, content: str, res: LLMResult, post_index: int = -1) -> dict:
    """Единая запись в накопительный лог общения (+ метрики для отчёта)."""
    return {
        "role": role,
        "phase": phase,
        "post_index": post_index,
        "content": content,
        "input_tokens": res.input_tokens,
        "output_tokens": res.output_tokens,
        "latency_s": round(res.latency_s, 3),
        "model": res.model,
    }


def _parse_briefs(plan_md: str) -> list[dict]:
    """Достаём брифы из раздела «### Пост N — <тема>» контент-плана."""
    posts: list[dict] = []
    blocks = re.split(r"^###\s+", plan_md, flags=re.MULTILINE)
    for block in blocks:
        block = block.strip()
        if not block.lower().startswith("пост"):
            continue
        heading = block.splitlines()[0].strip()
        topic = heading.split("—", 1)[-1].strip() if "—" in heading else heading
        fmt_match = re.search(r"Формат:\s*(.+)", block)
        fmt = fmt_match.group(1).strip() if fmt_match else "пост"
        posts.append(
            {
                "topic": topic,
                "format": fmt,
                "brief": "### " + block,
                "draft": "",
                "editor_verdict": "",
                "editor_feedback": "",
                "revisions": 0,
                "published": "",
            }
        )
    # Фолбэк: если формат ответа неожиданный — один пост из всего плана
    if not posts:
        posts.append(
            {
                "topic": "Пост по контент-плану",
                "format": "пост",
                "brief": plan_md,
                "draft": "",
                "editor_verdict": "",
                "editor_feedback": "",
                "revisions": 0,
                "published": "",
            }
        )
    return posts[:3]


# ---------------------------------------------------------------------------
# STRATEGIST
# ---------------------------------------------------------------------------
def strategist_node(state: SMMState) -> dict:
    user = (
        f"Ниша бизнеса: {state['niche']}\n\n"
        f"Задача: {state['task']}\n\n"
        "Сформируй анализ ниши, контент-план на неделю и брифы для 3 постов "
        "строго в требуемом формате."
    )
    res = llm.generate("Strategist", STRATEGIST_SYSTEM, user)
    posts = _parse_briefs(res.text)
    return {
        "content_plan": res.text,
        "posts": posts,
        "current_index": 0,
        "messages": [_log("Strategist", "plan", res.text, res)],
    }


# ---------------------------------------------------------------------------
# COPYWRITER
# ---------------------------------------------------------------------------
def copywriter_node(state: SMMState) -> dict:
    posts = [dict(p) for p in state["posts"]]
    idx = state["current_index"]
    post = posts[idx]

    if post["editor_feedback"]:
        user = (
            f"Бриф Стратега (соблюдай его!):\n{post['brief']}\n\n"
            f"Твой предыдущий вариант:\n{post['draft']}\n\n"
            f"Правки редактора (исправь каждый пункт):\n{post['editor_feedback']}\n\n"
            "Перепиши пост с учётом правок, не теряя ТЗ Стратега."
        )
        phase = f"revision#{post['revisions'] + 1}"
    else:
        user = (
            f"Напиши текст поста строго по этому брифу Стратега:\n{post['brief']}"
        )
        phase = "draft"

    res = llm.generate("Copywriter", COPYWRITER_SYSTEM, user)
    post["draft"] = res.text
    posts[idx] = post
    return {
        "posts": posts,
        "messages": [_log("Copywriter", phase, res.text, res, idx)],
    }


# ---------------------------------------------------------------------------
# EDITOR
# ---------------------------------------------------------------------------
def editor_node(state: SMMState) -> dict:
    posts = [dict(p) for p in state["posts"]]
    idx = state["current_index"]
    post = posts[idx]

    user = (
        f"Бриф Стратега:\n{post['brief']}\n\n"
        f"Текст копирайтера на проверку:\n{post['draft']}\n\n"
        "Проверь текст и дай вердикт в требуемом формате (VERDICT + FEEDBACK)."
    )
    res = llm.generate("Editor", EDITOR_SYSTEM, user)

    verdict = "approved" if re.search(r"VERDICT:\s*approved", res.text, re.IGNORECASE) else "rejected"
    fb_match = re.search(r"FEEDBACK:\s*(.+)", res.text, re.IGNORECASE | re.DOTALL)
    feedback = fb_match.group(1).strip() if fb_match else res.text

    post["editor_verdict"] = verdict
    post["editor_feedback"] = feedback if verdict == "rejected" else ""
    if verdict == "rejected":
        post["revisions"] += 1
    posts[idx] = post

    return {
        "posts": posts,
        "messages": [_log("Editor", verdict, res.text, res, idx)],
    }


# ---------------------------------------------------------------------------
# PUBLISHER
# ---------------------------------------------------------------------------
def publisher_node(state: SMMState) -> dict:
    posts = [dict(p) for p in state["posts"]]
    idx = state["current_index"]
    post = posts[idx]

    user = (
        f"Одобренный текст поста (тема: {post['topic']}):\n{post['draft']}\n\n"
        "Адаптируй под VK: форматирование, умеренные эмодзи, 5–8 хештегов."
    )
    res = llm.generate("Publisher", PUBLISHER_SYSTEM, user)
    post["published"] = res.text
    posts[idx] = post

    return {
        "posts": posts,
        "current_index": idx + 1,
        "messages": [_log("Publisher", "published", res.text, res, idx)],
    }


# ---------------------------------------------------------------------------
# Условные переходы (Conditional Edges)
# ---------------------------------------------------------------------------
def route_after_editor(state: SMMState) -> str:
    """rejected и лимит не исчерпан -> назад к копирайтеру; иначе -> паблишер."""
    post = state["posts"][state["current_index"]]
    if post["editor_verdict"] == "rejected" and post["revisions"] < settings.max_revisions:
        return "revise"
    return "publish"


def route_after_publisher(state: SMMState) -> str:
    """Есть ещё посты -> следующий (копирайтер); иначе -> завершение."""
    if state["current_index"] < len(state["posts"]):
        return "next_post"
    return "done"
