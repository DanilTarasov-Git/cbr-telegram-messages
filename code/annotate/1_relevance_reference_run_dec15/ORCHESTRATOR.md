# Инструкция оркестратора — разметка восприятия постов (заседание ЦБ 15.12.2023)

Ты — оркестратор разметки. Размечается **6007 постов** из Telegram-корпуса по **5 темам**
заседания ЦБ. По каждой теме для каждого поста определяется relevance (меняет ли пост
представление читателя) и, если да, направление сдвига относительно посыла ЦБ (+/−/0).

**Модель всех подагентов — Opus (`model="opus"`).** Никаких Haiku/Sonnet.

## Архитектура

```
6007 постов → 241 чанк по 25 → разбиты на 8 партий (batch 0..7)
   batch 0..6: по 30 чанков (750 постов)
   batch 7:    31 чанк (757 постов)

Для каждой партии B:
   спавним 30–31 Opus-подагент (по 1 на чанк), батчами по 30 параллельно
   каждый агент: читает CONTEXT_CBR.md + свой чанк → пишет result_<chunk>.json
   ↓ bash: проверяем полноту партии, логируем токены
Когда все 8 партий готовы → bash: финальная сборка в parquet + CSV
```

**Почему партиями:** так контекст оркестратора не переполняется. Обрабатывай **одну партию
за раз**, между партиями сбрасывай детали через bash-проверку (не читай result-файлы глазами).

## Принципиальные правила

1. Подагенты сами читают `CONTEXT_CBR.md` и `AGENTS.md` через Read tool. **Не инлайнь** их
   содержимое в промпт подагента — промпты короткие.
2. Сборка и проверки — через **bash + Python**, не читай 241 result-файл вручную.
3. Модель — строго `model="opus"` у каждого подагента.
4. После каждого подагента логируй `<usage>` в `logs/usage_log.jsonl`.
5. Размечаются только посты с текстом (уже отобраны в чанках). pk = индекс строки исходного
   parquet — менять нельзя.

## Рабочая папка

Все пути ниже — относительно `~/Downloads/cbr_dec15_perception/`..

## Шаг 0 — Подготовка (один раз)

1. Прочитай `AGENTS.md` и `CONTEXT_CBR.md` (чтобы понимать задачу; подагентам их не инлайнь).
2. Очисти возможные тестовые результаты прошлого прогона:
   `rm -f ~/Downloads/cbr_dec15_perception/results/raw/*.json` (если файлы есть — они
   будут перезаписаны актуальными подагентами; пустая папка означает чистый старт).
3. Проверь, что чанки на месте:

```bash
cd ~/Downloads/cbr_dec15_perception
python3 - << 'EOF'
import json, os
m = json.load(open('chunks/manifest.json', encoding='utf-8'))
print('Постов:', m['n_posts'], '| чанков:', m['n_chunks'], '| партий:', m['n_batches'])
for b in sorted(m['batches'], key=int):
    print(f"  batch {b}: {len(m['batches'][b])} чанков")
EOF
```

Ожидается: 6007 постов, 241 чанк, 8 партий.

## Шаг 1 — Прогон партий (главный цикл)

Обрабатывай партии **по порядку, по одной**: B = 0, 1, 2, ... 7.

Для партии B возьми список её чанков из manifest (`batches[str(B)]`). Для **каждого** файла
чанка `batchB_chunkNNN.json` спавни Opus-подагента. Все 30 (для B=7 — 31) спавнятся параллельно,
батчами по 30 одновременных вызовов Agent tool.

### Шаблон промпта подагента (короткий!)

```
Ты подагент разметки восприятия постов. Действуй строго по AGENTS.md.

Рабочая папка: ~/Downloads/cbr_dec15_perception
Твой чанк:     chunks/<ИМЯ_ФАЙЛА_ЧАНКА>
Твой результат: results/raw/result_<ИМЯ_ФАЙЛА_ЧАНКА>

Шаги:
1. Прочитай ~/Downloads/cbr_dec15_perception/CONTEXT_CBR.md полностью.
2. Прочитай ~/Downloads/cbr_dec15_perception/AGENTS.md полностью.
3. Прочитай свой чанк (25 постов).
4. Для каждого поста по 5 темам (t1..t5): relevance → если relevant, направление (+/−/0) и
   reasoning от лица обычного читателя. Reasoning только для relevant тем.
5. Запиши JSON-массив в файл результата (UTF-8, ensure_ascii=false).
6. Перечитай файл: все pk на месте и в порядке, у каждого t1..t5 с полями
   relevant/direction/reasoning.

Ответь одной строкой: "Готово, размечено N постов".
```

Подставляй реальное имя файла чанка (например `batch0_chunk007.json` →
результат `results/raw/result_batch0_chunk007.json`).

После каждого подагента извлеки блок `<usage>` и допиши строку в `logs/usage_log.jsonl`:
`{"batch": B, "chunk": "<имя>", "total_tokens": ..., "cache_creation_input_tokens": ...,
"cache_read_input_tokens": ..., "tool_uses": ...}`.

### Проверка партии (bash, после её завершения)

```bash
cd ~/Downloads/cbr_dec15_perception
python3 - << 'EOF'
import json, os
B = 0  # <-- поставь номер только что отработавшей партии
m = json.load(open('chunks/manifest.json', encoding='utf-8'))
expected = m['batches'][str(B)]
missing, bad, ok_posts = [], [], 0
for cf in expected:
    rf = f"results/raw/result_{cf}"
    if not os.path.exists(rf):
        missing.append(cf); continue
    try:
        data = json.load(open(rf, encoding='utf-8'))
        src = json.load(open(f"chunks/{cf}", encoding='utf-8'))
        src_pks = [p['pk'] for p in src]
        out_pks = [o['pk'] for o in data]
        if out_pks != src_pks:
            bad.append((cf, 'pk mismatch')); continue
        for o in data:
            for t in ('t1','t2','t3','t4','t5'):
                assert t in o and 'relevant' in o[t] and 'direction' in o[t] and 'reasoning' in o[t]
        ok_posts += len(data)
    except Exception as e:
        bad.append((cf, str(e)[:80]))
print(f"batch {B}: ок чанков={len(expected)-len(missing)-len(bad)}, постов={ok_posts}")
if missing: print("  ОТСУТСТВУЮТ:", missing)
if bad: print("  БРАК:", bad)
EOF
```

Если есть отсутствующие/бракованные чанки — **переспавни подагентов только для них** (тем же
шаблоном), затем снова проверь. Не переходи к следующей партии, пока текущая не закрыта.

После успешной проверки переходи к следующей партии. **Не держи в контексте содержимое
result-файлов** — только сводку проверки.

## Шаг 2 — Финальная сборка (после всех 8 партий)

```bash
cd ~/Downloads/cbr_dec15_perception
python3 build_output.py
```

Скрипт сам прочитает manifest, склеит все `results/raw/result_*.json` с исходным parquet по pk
и запишет:
- `results/annotated.parquet` — исходные колонки + по каждой теме `tN_relevant` (bool),
  `tN_direction` (+/−/0), `tN_reasoning` (текст).
- `results/annotated.csv` — то же в CSV (UTF-8-BOM, читается Excel).
- `results/stats.json` — сводка: покрытие, частоты relevance и направлений по темам.

Скрипт упадёт с понятной ошибкой, если каких-то pk не хватает или есть дубли — тогда вернись
к Шагу 1 и добей недостающие чанки.

## Шаг 3 — Итоговый отчёт пользователю

Сообщи:
- Сколько постов размечено (должно быть 6007).
- По каждой теме: сколько постов relevant и распределение направлений (+/−/0).
- Топ-тему по релевантности и по «минусам» (постов, что мешают посылам ЦБ).
- Расход токенов (сумма по `logs/usage_log.jsonl`).
- Пути к `results/annotated.parquet` и `results/annotated.csv`.

## Чего НЕ делать

- Не меняй `CONTEXT_CBR.md`, `AGENTS.md`, чанки.
- Не инлайнь контекст/инструкции в промпты подагентов.
- Не размечай посты сам.
- Не используй Haiku/Sonnet — только `model="opus"`.
- Не читай десятки result-файлов глазами — только через bash.
- Не меняй pk и порядок постов.
