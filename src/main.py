"""
Точка входа: запуск мультиагентного SMM-пайплайна.

Примеры:
    python -m src.main
    python -m src.main --niche "Онлайн-школа английского" --task "..."
    python -m src.main --niche "Продажа оборудования для АЭС в TikTok"   # стресс-тест
"""

from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from datetime import datetime

from .config import settings
from .graph import build_graph

DEFAULT_NICHE = "Сеть кофеен в Москве"
DEFAULT_TASK = (
    "Сформировать контент-план на неделю для сети кофеен в Москве "
    "и написать готовые тексты для 3-х постов из этого плана."
)


def _setup_langfuse():
    """Возвращает (langfuse_client, span_ctx_factory) или (None, None)."""
    if settings.llm_mode != "yandex" or not settings.langfuse_enabled:
        return None, None
    try:
        from langfuse import get_client

        client = get_client()
        return client, client
    except Exception as exc:  # noqa: BLE001
        print(f"[langfuse] не удалось инициализировать: {exc}")
        return None, None


def _pipeline_span(langfuse, name: str):
    """Родительский спан пайплайна, совместимый с Langfuse v3 и v4."""
    if hasattr(langfuse, "start_as_current_span"):  # Langfuse v3
        return langfuse.start_as_current_span(name=name)
    # Langfuse v4+
    return langfuse.start_as_current_observation(name=name, as_type="span")


def run(niche: str, task: str) -> dict:
    app = build_graph()
    initial = {"niche": niche, "task": task, "messages": [], "current_index": 0}

    langfuse, _ = _setup_langfuse()
    config = {"run_name": "smm-pipeline", "recursion_limit": 50}

    if langfuse is not None:
        with _pipeline_span(langfuse, "smm-pipeline") as span:
            span.update(input={"niche": niche, "task": task})
            result = app.invoke(initial, config=config)
            span.update(output={"posts": len(result.get("posts", []))})
        langfuse.flush()
    else:
        result = app.invoke(initial, config=config)

    return result


# ---------------------------------------------------------------------------
# Отчётность
# ---------------------------------------------------------------------------
def print_conversation(messages: list[dict]) -> None:
    print("\n" + "=" * 70)
    print("ЛОГ ОБЩЕНИЯ АГЕНТОВ")
    print("=" * 70)
    for i, m in enumerate(messages, start=1):
        tag = f"#{i} [{m['role']} · {m['phase']}"
        if m["post_index"] >= 0:
            tag += f" · пост {m['post_index'] + 1}"
        tag += "]"
        print(f"\n{tag}")
        print("-" * len(tag))
        print(m["content"].strip())


def conversation_md(niche: str, messages: list[dict]) -> str:
    lines = [f"# Лог общения агентов\n", f"**Ниша:** {niche}\n"]
    for i, m in enumerate(messages, start=1):
        tag = f"{m['role']} · {m['phase']}"
        if m["post_index"] >= 0:
            tag += f" · пост {m['post_index'] + 1}"
        lines.append(f"\n## #{i} [{tag}]")
        lines.append(
            f"_input: {m['input_tokens']} ток · output: {m['output_tokens']} ток · "
            f"latency: {m['latency_s']} с_\n"
        )
        lines.append("```")
        lines.append(m["content"].strip())
        lines.append("```")
    return "\n".join(lines)


def metrics_md(messages: list[dict]) -> str:
    per_agent = build_metrics(messages)
    order = ("Strategist", "Copywriter", "Editor", "Publisher")

    lines = ["# Метрики пайплайна\n", "## Задержки (Latency) по агентам\n"]
    lines.append("| Агент | Вызовы | Latency, с |")
    lines.append("|-------|--------|-----------|")
    total_lat = 0.0
    for role in order:
        a = per_agent.get(role)
        if not a:
            continue
        lines.append(f"| {role} | {a['calls']} | {a['latency']:.2f} |")
        total_lat += a["latency"]
    lines.append(f"| **ИТОГО** | | **{total_lat:.2f}** |")

    lines.append("\n## Потребление токенов по агентам\n")
    lines.append("| Агент | Input | Output | Всего |")
    lines.append("|-------|-------|--------|-------|")
    ti = to = 0
    for role in order:
        a = per_agent.get(role)
        if not a:
            continue
        lines.append(f"| {role} | {a['in']} | {a['out']} | {a['in'] + a['out']} |")
        ti += a["in"]
        to += a["out"]
    lines.append(f"| **ИТОГО** | **{ti}** | **{to}** | **{ti + to}** |")
    return "\n".join(lines)


def build_metrics(messages: list[dict]) -> dict:
    per_agent = defaultdict(lambda: {"calls": 0, "in": 0, "out": 0, "latency": 0.0})
    for m in messages:
        a = per_agent[m["role"]]
        a["calls"] += 1
        a["in"] += m["input_tokens"]
        a["out"] += m["output_tokens"]
        a["latency"] += m["latency_s"]
    return per_agent


def print_metrics(messages: list[dict]) -> None:
    per_agent = build_metrics(messages)
    print("\n" + "=" * 70)
    print("МЕТРИКИ ПАЙПЛАЙНА")
    print("=" * 70)

    print("\nЗадержки (Latency) по агентам:")
    print(f"{'Агент':<12}{'Вызовы':>8}{'Latency, с':>14}")
    total_lat = 0.0
    for role in ("Strategist", "Copywriter", "Editor", "Publisher"):
        a = per_agent.get(role)
        if not a:
            continue
        print(f"{role:<12}{a['calls']:>8}{a['latency']:>14.2f}")
        total_lat += a["latency"]
    print(f"{'ИТОГО':<12}{'':>8}{total_lat:>14.2f}")

    print("\nПотребление токенов по агентам:")
    print(f"{'Агент':<12}{'Input':>10}{'Output':>10}{'Всего':>10}")
    ti = to = 0
    for role in ("Strategist", "Copywriter", "Editor", "Publisher"):
        a = per_agent.get(role)
        if not a:
            continue
        print(f"{role:<12}{a['in']:>10}{a['out']:>10}{a['in'] + a['out']:>10}")
        ti += a["in"]
        to += a["out"]
    print(f"{'ИТОГО':<12}{ti:>10}{to:>10}{ti + to:>10}")


def save_outputs(result: dict, niche: str) -> None:
    os.makedirs("outputs", exist_ok=True)
    os.makedirs("runs", exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    with open("outputs/final_result.md", "w", encoding="utf-8") as f:
        f.write(result.get("final_output", ""))

    with open("outputs/conversation_log.md", "w", encoding="utf-8") as f:
        f.write(conversation_md(niche, result["messages"]))

    with open("outputs/metrics.md", "w", encoding="utf-8") as f:
        f.write(metrics_md(result["messages"]))

    with open(f"runs/run_{ts}.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(
        f"\n[saved] outputs/final_result.md, outputs/conversation_log.md, "
        f"outputs/metrics.md, runs/run_{ts}.json"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="AI SMM-отдел (LangGraph)")
    parser.add_argument("--niche", default=DEFAULT_NICHE)
    parser.add_argument("--task", default=DEFAULT_TASK)
    args = parser.parse_args()

    print(f"Режим LLM: {settings.llm_mode} | Langfuse: {settings.langfuse_enabled}")
    print(f"Ниша: {args.niche}")

    result = run(args.niche, args.task)

    print_conversation(result["messages"])
    print_metrics(result["messages"])
    print("\n" + "=" * 70)
    print("ФИНАЛЬНЫЙ РЕЗУЛЬТАТ")
    print("=" * 70)
    print(result.get("final_output", ""))

    save_outputs(result, args.niche)


if __name__ == "__main__":
    main()
