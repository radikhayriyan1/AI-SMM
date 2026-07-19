# Скриншоты Langfuse

Скриншоты реального запуска (`LLM_MODE=yandex`, трейс `smm-pipeline`
`6a4d4f14f9fad1d24701ed2e1a65df8f`). Все добавлены и встроены в корневой `README.md`.

| Файл | Что на нём |
|------|-----------|
| `01_dashboard.png` | Главный дашборд Langfuse (Traces, Model costs, Observations, Model Usage). |
| `02_trace.png` | Полный Trace `smm-pipeline` — дерево всех агентов (Strategist → Copywriter → Editor → Publisher × 3 поста), общая Latency 26.30 с. |
| `03_generation.png` | Детализация одного вызова модели (Strategist): input/output, токены 565 → 655, latency 8.23 с, модель, temperature. |
| `04_metrics_table.png` | Таблица шагов с колонками Latency / Cost по каждому вызову. |
