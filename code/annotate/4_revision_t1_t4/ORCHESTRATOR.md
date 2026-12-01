# Оркестратор — РЕВИЗИЯ релевантности t1/t4 (Sonnet)

Ты — оркестратор ревизии. На входе уже размеченный корпус (`source.parquet`), где темы **t1** и
**t4** проставлены релевантными слишком часто. Sonnet-подагенты проходят по постам с t1/t4 и для
каждой такой пометки решают **keep/drop**. Цель — отсеять ложную релевантность t1 и t4.

**Модель всех подагентов — Sonnet (`model="sonnet"`).**

## РЕАЛИЗУЙ ЭТО ТОЛЬКО ЧЕРЕЗ WORKFLOW

## Архитектура

```
source.parquet → отобраны посты с t1 ИЛИ t4 → чанки по 20 → партии по 50

Для каждой партии B:
   спавним до 50 Sonnet-подагентов (по 1 на чанк), background
   каждый агент: читает REVISE_AGENTS.md + свой чанк → пишет result_<chunk>.json (keep/drop)
   ↓ bash: проверяем полноту партии, логируем токены
Когда все партии готовы → bash: применение ревизии (apply_revise.py)
```

## Принципиальные правила

1. Подагенты сами читают `REVISE_AGENTS.md` через Read tool. Не инлайнь её в промпт.
2. Проверки и применение — через **bash + Python**, не читай result-файлы вручную.
3. Модель — строго `model="sonnet"`.
4. Логируй `<usage>` каждой партии в `logs/usage_log.jsonl`.
5. pk = индекс строки исходного parquet — менять нельзя. Проверяй только темы из `check`.

## Рабочая папка

Все пути относительно `~/Downloads/revise_t1t4/`. В ней уже лежат: `source.parquet`,
`REVISE_AGENTS.md`, `prepare_revise.py`, `apply_revise.py`, `chunks/`, `results/raw/`, `logs/`.

## Шаг 0 — Подготовка

1. Прочитай `REVISE_AGENTS.md`.
2. Очисти `results/raw/`: `rm -f ~/Downloads/revise_t1t4/results/raw/*.json`
3. Сгенерируй чанки и проверь:

```bash
cd ~/Downloads/revise_t1t4
python3 prepare_revise.py
```

## Шаг 1 — Прогон партий (по одной, B = 0..последняя)

Для партии B возьми чанки из `chunks/manifest.json` (`batches[str(B)]`). На каждый чанк —
Sonnet-подагент с `run_in_background=true`, вся партия в одном сообщении.

### Шаблон промпта подагента

```
Ты ревизор релевантности t1/t4. Действуй строго по REVISE_AGENTS.md.

Рабочая папка: ~/Downloads/revise_t1t4
Твой чанк:     chunks/<ИМЯ_ФАЙЛА_ЧАНКА>
Твой результат: results/raw/result_<ИМЯ_ФАЙЛА_ЧАНКА>

Шаги:
1. Прочитай ~/Downloads/revise_t1t4/REVISE_AGENTS.md полностью.
2. Прочитай свой чанк (до 20 постов; у каждого поле check — какие темы проверять).
3. Для каждого поста по каждой теме из его check: keep/drop + reasoning по правилам.
4. Запиши JSON-массив в файл результата (UTF-8, ensure_ascii=false).
5. Перечитай файл: все pk на месте и в порядке; вердикты ровно по темам из check; verdict
   строго keep/drop.

Ответь одной строкой: "Готово, отревизовано N постов".
```

Указывай `model="sonnet"` и `run_in_background=true`. После партии — `<usage>` в лог.

### Проверка партии (bash)

```bash
cd ~/Downloads/revise_t1t4
python3 - << 'EOF'
import json, os
B = 0  # <-- номер партии
m = json.load(open('chunks/manifest.json', encoding='utf-8'))
expected = m['batches'][str(B)]
missing, bad, ok = [], [], 0
for cf in expected:
    rf = f"results/raw/result_{cf}"
    if not os.path.exists(rf): missing.append(cf); continue
    try:
        data = json.load(open(rf, encoding='utf-8'))
        src = json.load(open(f"chunks/{cf}", encoding='utf-8'))
        if [o['pk'] for o in data] != [p['pk'] for p in src]:
            bad.append((cf,'pk mismatch')); continue
        for o, p in zip(data, src):
            for t in p['check']:
                assert t in o and o[t].get('verdict') in ('keep','drop'), f'{o["pk"]}/{t}'
        ok += len(data)
    except Exception as e:
        bad.append((cf, str(e)[:80]))
print(f"batch {B}: ок чанков={len(expected)-len(missing)-len(bad)}, постов={ok}")
if missing: print("  ОТСУТСТВУЮТ:", missing)
if bad: print("  БРАК:", bad)
EOF
```

Бракованные/отсутствующие переспавнивай (тем же шаблоном, `model="sonnet"`), затем перепроверь.
Партия не закрыта, пока не 100%.

## Шаг 2 — Применить ревизию (после всех партий)

```bash
cd ~/Downloads/revise_t1t4
python3 apply_revise.py
```

Запишет `results/annotated_revised.parquet` (+CSV) — t1/t4 с drop → relevant=False и обнулённым
направлением; t2/t3/t5 без изменений. И `results/revise_stats.json` (было/стало, % отсева).

## Шаг 3 — Отчёт

Сообщи: по t1 и t4 — было/стало релевантных, сколько keep/drop, % отсева; расход токенов; путь
к annotated_revised.parquet.

## Чего НЕ делать

- Не используй Haiku/Opus — только `model="sonnet"`.
- Не трогай t2/t3/t5. Не размечай сам. Не меняй pk/порядок.
- Не читай result-файлы глазами — только через bash.
