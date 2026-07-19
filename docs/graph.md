# Граф мультиагентной системы

## Схема (Mermaid)

```mermaid
flowchart TD
    U([Пользователь: ниша + задача]) --> S[Strategist<br/>анализ ниши + контент-план + брифы]
    S --> C[Copywriter<br/>пишет текст поста по брифу]
    C --> E{Editor<br/>проверка: ТЗ, стиль, CTA}
    E -- rejected и revisions < 3 --> C
    E -- approved ИЛИ достигнут лимит 3 --> P[Publisher<br/>адаптация под VK + эмодзи + хештеги]
    P -- есть ещё посты --> C
    P -- все 3 поста готовы --> F[Finalize<br/>сборка контент-плана и постов]
    F --> END([Финальный результат])
```

## Кто кому и при каких условиях передаёт данные

| Переход | Тип ребра | Условие |
|---------|-----------|---------|
| START → Strategist | обычное | старт пайплайна |
| Strategist → Copywriter | обычное | всегда, для первого поста |
| Copywriter → Editor | обычное | всегда после написания черновика |
| Editor → Copywriter | **условное** (`route_after_editor`) | `verdict == rejected` И `revisions < MAX_REVISIONS (3)` |
| Editor → Publisher | **условное** (`route_after_editor`) | `verdict == approved` ИЛИ достигнут лимит доработок |
| Publisher → Copywriter | **условное** (`route_after_publisher`) | остались необработанные посты |
| Publisher → Finalize | **условное** (`route_after_publisher`) | все 3 поста опубликованы |
| Finalize → END | обычное | завершение |

## Состояние (State), передаваемое между агентами

- `messages` — накопительный (append-only) лог общения: каждый агент читает
  предыдущую переписку и дописывает свой результат.
- `content_plan` — контент-план и брифы от Стратега.
- `posts[]` — массив постов; у каждого: `brief`, `draft`, `editor_verdict`,
  `editor_feedback`, `revisions`, `published`.
- `current_index` — какой пост обрабатывается сейчас.
- `final_output` — итоговая сборка.

Реализация: `src/state.py`, `src/graph.py`, `src/agents.py`.
Лимит итераций `MAX_REVISIONS = 3` защищает от бесконечного цикла Copywriter ↔ Editor.
