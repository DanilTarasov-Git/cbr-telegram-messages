# Collects all registry entries (outputs/registry/*.jsonl) and published constants into outputs/РЕЕСТР_ЧИСЕЛ_СТАТЬИ.md.
# Original file: 11_реестр.py
"""Собирает числа всех скриптов (результаты/реестр/*.jsonl) и опубликованные константы в
результаты/РЕЕСТР_ЧИСЕЛ_СТАТЬИ.md и результаты/реестр/все.jsonl. Для каждого числа печатает текстовую форму,
в которой оно идёт в статью (по-русски, с округлением до заданного числа знаков)."""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa

items = []
for f in sorted(REG.glob("*.jsonl")):
    if f.name == "все.jsonl":
        continue
    for l in open(f, encoding="utf-8"):
        items.append(json.loads(l))
for c in json.load(open(Path(__file__).parent / "constants_published.json", encoding="utf-8")):
    c.update({"script": "constants_published.json", "table": ""})
    items.append(c)
with open(REG / "все.jsonl", "w", encoding="utf-8") as f:
    for it in items:
        f.write(json.dumps(it, ensure_ascii=False) + "\n")


def form(v, nd):
    if isinstance(v, (int, float)) and nd is not None:
        return fmt(v, nd)
    return str(v)


lines = ["# Реестр чисел статьи", "",
         "Собран скриптом `код/11_реестр.py` из записей, которые пишут расчётные скрипты (`результаты/реестр/*.jsonl`), и из файла "
         "опубликованных констант `код/constants_published.json`. Колонка «в тексте» — форма, в которой число идёт в статью "
         "(проверка `код/проверка_чисел_статьи.py` принимает также округление на один знак меньше или больше). "
         "Таблицы расчётов лежат рядом, в `результаты/таблицы/`. Рисунки — в конце.", "",
         f"Всего записей: {len(items)}.", ""]
by = {}
for it in items:
    by.setdefault(it["script"], []).append(it)
for s, its in by.items():
    lines += [f"## {s}", "", "| ключ | значение | в тексте | тип свидетельства | таблица | примечание |", "|---|---|---|---|---|---|"]
    for it in its:
        if it.get("kind") == "рисунок":
            continue
        v = it["value"]
        vs = f"{v:.6g}" if isinstance(v, float) else str(v)
        lines.append(f"| {it['key']} | {vs} | {form(v, it.get('nd'))} | {it.get('evidence','')} | {it.get('table','')} | {it.get('note','')} |")
    lines.append("")
lines += ["## Рисунки", "", "| рисунок | файл | тип свидетельства | скрипт |", "|---|---|---|---|"]
for it in items:
    if it.get("kind") == "рисунок":
        lines.append(f"| {it['key']} | {it['value']} | {it['evidence']} | {it['script']} |")
open(RES / "РЕЕСТР_ЧИСЕЛ_СТАТЬИ.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("записей:", len(items))
