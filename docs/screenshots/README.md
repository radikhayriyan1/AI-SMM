# Скриншоты Langfuse

Сюда нужно положить 3 скриншота после реального запуска в режиме `LLM_MODE=yandex`
с настроенными ключами Langfuse (см. корневой README, раздел «Наблюдаемость»).

Требуемые файлы (замените плейсхолдеры своими PNG):

1. `01_dashboard.png` — главный дашборд Langfuse (Traces, latency, tokens, cost).
2. `02_trace.png` — полный Trace одного запуска `smm-pipeline` с деревом спанов
   Strategist → Copywriter → Editor → (revise) → Copywriter → Editor → Publisher → …
3. `03_generation.png` — детализация одного вызова модели (input/output, токены,
   latency, модель, стоимость если доступна).

После добавления файлов они автоматически отобразятся в корневом README.md.
