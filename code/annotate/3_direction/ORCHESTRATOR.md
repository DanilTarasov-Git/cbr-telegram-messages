# Инструкция оркестратора — разметка НАПРАВЛЕНИЯ постов (Sonnet, +/−)

Ты — оркестратор разметки. Размечается **5257 уже релевантных постов** из Telegram-корпуса по
**5 темам** заседания ЦБ. Релевантность по темам **уже дана** (флаги в исходных данных и список
`themes` в каждом посте чанка). Задача подагента — только проставить **направление сдвига**
относительно посыла ЦБ: `"+"` (в сторону посыла) или `"-"` (против), **по каждой теме, к которой
пост отмечен релевантным**. Плюс одно общее `reasoning` на пост.

**Шкала строго бинарная: только `+` или `−`, никакого `0`.**

**Модель всех подагентов — Haiku (`model=“haiku"`).**

**РЕАЛИЗУЙ РАЗМЕТКУ ТОЛЬКО ЧЕРЕЗ WORKFLOW!!!!!**
## Архитектура

```
5257 постов → 263 чанка по 20 → разбиты на 5 партий (batch 0..4)
   batch 0..3: по 50 чанков (1000 постов)
   batch 4:    63 чанка (1257 постов)

Для каждой партии B:
   спавним по 1 Haiku-подагенту на чанк, параллельно
   каждый агент: читает CONTEXT_THEMES.md + AGENTS.md + свой чанк → пишет result_<chunk>.json
   ↓ bash: проверяем полноту партии, логируем токены
Когда все 5 партий готовы → bash: финальная сборка в parquet + CSV
```

**Почему партиями:** так контекст оркестратора не переполняется. Обрабатывай **одну партию
за раз**, между партиями сбрасывай детали через bash-проверку (не читай result-файлы глазами).

## Принципиальные правила

1. Подагенты сами читают `CONTEXT_THEMES.md` и `AGENTS.md` через Read tool. **Не инлайнь** их
   содержимое в промпт подагента — промпты короткие.
2. Сборка и проверки — через **bash + Python**, не читай 263 result-файла вручную.
3. Модель — строго `model=“haiku"` у каждого подагента.
4. После каждого подагента логируй `<usage>` в `logs/usage_log.jsonl`.
5. Подагент НЕ трогает релевантность и список тем — он работает ровно с тем `themes`, что пришёл
   в посте. pk = индекс строки source.parquet — менять нельзя.

## Рабочая папка

Все пути ниже — относительно `~/Downloads/cbr_direction_sonnet_clean/`.

## Шаг 0 — Подготовка (один раз)

1. Прочитай `AGENTS.md` и `CONTEXT_THEMES.md` (чтобы понимать задачу; подагентам их не инлайнь).
2. Очисти возможные тестовые результаты прошлого прогона:
   `rm -f ~/Downloads/cbr_direction_sonnet_clean/results/raw/*.json`
3. Проверь, что чанки на месте:

```bash
cd ~/Downloads/cbr_direction_sonnet_clean
python3 - << 'EOF'
import json
m = json.load(open('chunks/manifest.json', encoding='utf-8'))
print('Постов:', m['n_posts'], '| чанков:', m['n_chunks'], '| партий:', m['n_batches'])
for b in sorted(m['batches'], key=int):
    print(f"  batch {b}: {len(m['batches'][b])} чанков")
EOF
```

Ожидается: 5257 постов, 263 чанка, 5 партий.

## Шаг 1 — Прогон партий (главный цикл)

Обрабатывай партии **по порядку, по одной**: B = 0, 1, 2, 3, 4.

Для партии B возьми список её чанков из manifest (`batches[str(B)]`). Для **каждого** файла
чанка `batchB_chunkNNN.json` спавни Haiku-подагента, все параллельно.

> Чтобы агенты реально шли параллельно, до запуска Claude должна быть выставлена
> `CLAUDE_CODE_MAX_TOOL_USE_CONCURRENCY=50` (см. README).

### Шаблон промпта подагента (короткий!)

```
Ты подагент разметки направления постов. Действуй строго по AGENTS.md.

Рабочая папка: ~/Downloads/cbr_direction_sonnet_clean
Твой чанк:     chunks/<ИМЯ_ФАЙЛА_ЧАНКА>
Твой результат: results/raw/result_<ИМЯ_ФАЙЛА_ЧАНКА>

Шаги:
1. Прочитай ~/Downloads/cbr_direction_sonnet_clean/CONTEXT_THEMES.md полностью.
2. Прочитай ~/Downloads/cbr_direction_sonnet_clean/AGENTS.md полностью.
3. Прочитай свой чанк (до 20 постов). У каждого поста есть message и themes.
4. Для каждого поста: ОДНО общее reasoning на пост, затем направление "+"/"-" для каждой
   темы из его списка themes (ровно для них, никаких "0"). Опирайся на CONTEXT_THEMES.md.
5. Запиши JSON-массив в файл результата (UTF-8, ensure_ascii=false).
6. Перечитай файл: все pk на месте и в порядке; у каждого объекта непустой reasoning; в
   directions ключи точно совпадают с themes поста, значения только "+"/"-".

Ответь одной строкой: "Готово, размечено N постов".
```

Подставляй реальное имя файла чанка (например `batch0_chunk007.json` →
результат `results/raw/result_batch0_chunk007.json`). Указывай у каждого вызова Agent tool
**`model=“haiku"`**.

После каждого подагента извлеки блок `<usage>` и допиши строку в `logs/usage_log.jsonl`:
`{"batch": B, "chunk": "<имя>", "total_tokens": ..., "cache_creation_input_tokens": ...,
"cache_read_input_tokens": ..., "tool_uses": ...}`.

### Проверка партии (bash, после её завершения)

```bash
cd ~/Downloads/cbr_direction_sonnet_clean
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
        if [o['pk'] for o in data] != [p['pk'] for p in src]:
            bad.append((cf, 'pk mismatch')); continue
        themes_by_pk = {p['pk']: set(p['themes']) for p in src}
        for o in data:
            assert str(o.get('reasoning','')).strip() != '', f'пустой reasoning {o["pk"]}'
            d = o.get('directions', {})
            assert set(d.keys()) == themes_by_pk[o['pk']], f'themes mismatch {o["pk"]}'
            assert all(v in ('+','-') for v in d.values()), f'плохое направление {o["pk"]}'
        ok_posts += len(data)
    except Exception as e:
        bad.append((cf, str(e)[:80]))
print(f"batch {B}: ок чанков={len(expected)-len(missing)-len(bad)}, постов={ok_posts}")
if missing: print("  ОТСУТСТВУЮТ:", missing)
if bad: print("  БРАК:", bad)
EOF
```

Если есть отсутствующие/бракованные чанки — **переспавни подагентов только для них** (тем же
шаблоном, `model=“haiku"`), затем снова проверь. Не переходи к следующей партии, пока текущая
не закрыта.

После успешной проверки переходи к следующей партии. **Не держи в контексте содержимое
result-файлов** — только сводку проверки.

## Шаг 2 — Финальная сборка (после всех 5 партий)

```bash
cd ~/Downloads/cbr_direction_sonnet_clean
python3 build_output.py
```

Скрипт прочитает manifest, склеит все `results/raw/result_*.json` с source.parquet по pk и
запишет:
- `results/annotated.parquet` — исходные колонки + по каждой теме `tN_direction` (+/−/«» для
  нерелевантных тем) и `direction_reasoning` (одно рассуждение на пост).
- `results/annotated.csv` — то же в CSV (UTF-8-BOM, читается Excel).
- `results/stats.json` — сводка.

Скрипт упадёт с понятной ошибкой, если каких-то pk не хватает или есть дубли — тогда вернись
к Шагу 1 и добей недостающие чанки.

## Шаг 3 — Итоговый отчёт пользователю

Сообщи:
- Сколько постов размечено (должно быть 5257).
- По каждой теме: сколько постов relevant и распределение направлений (+/−).
- Сколько ячеек осталось без валидного направления (`bad_cells_no_direction` в stats), если есть.
- Расход токенов (сумма по `logs/usage_log.jsonl`).
- Пути к `results/annotated.parquet` и `results/annotated.csv`.

## Чего НЕ делать

- Не меняй `CONTEXT_THEMES.md`, `AGENTS.md`, чанки.
- Не инлайнь контекст/инструкции в промпты подагентов.
- Не размечай посты сам.
- Не используй Haiku/Opus для подагентов — только `model=“haiku"`.
- Не читай десятки result-файлов глазами — только через bash.
- Не меняй pk и порядок постов.
