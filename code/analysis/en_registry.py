# Collects the registry of the preprint's added checks into outputs/tables_en/РЕЕСТР_ЧИСЕЛ_EN.md. Original file: код/реестр_EN.py
"""Собирает реестр чисел этой папки из результаты/реестр/*.jsonl в результаты/РЕЕСТР_ЧИСЕЛ_EN.md.
Реестр проекта (0_исходники/реестр_чисел_статьи.md) остаётся главным источником чисел НИРС; здесь только числа,
пересчитанные или добавленные на этапах 2а, 2б и при подготовке рисунков. Колонка «в тексте» в английском формате.
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

rows = []
const = json.load(open(HERE / "constants_documents_EN.json", encoding="utf-8"))["записи"]
for r in const:
    r.setdefault("table", ""); r["script"] = "константы_документов"
    rows.append(r)
for f in sorted(REG_EN.glob("*.jsonl")):
    for line in open(f, encoding="utf-8"):
        rows.append(json.loads(line))
out = ["# Реестр чисел английской версии (этапы 2а, 2б, рисунки)", "",
       "Собран скриптом `код/реестр_EN.py`. Числа НИРС берутся из `0_исходники/реестр_чисел_статьи.md`; здесь только пересчитанные и добавленные. "
       "Колонка «в тексте» даёт форму для английского текста (десятичная точка, запятая между тысячами); проверка чисел принимает также округление на один знак больше или меньше.", "",
       f"Всего записей: {len(rows)}.", ""]
by = {}
for r in rows:
    by.setdefault(r["script"], []).append(r)
for s, items in by.items():
    out += [f"## {s}", "", "| ключ | значение | в тексте | тип свидетельства | таблица | примечание |", "|---|---|---|---|---|---|"]
    for r in items:
        v = r["value"]; nd = r.get("nd")
        if isinstance(v, (int, float)) and v is not None and nd is not None:
            txt = fmt_en(v, nd)
            val = f"{v:.6g}" if isinstance(v, float) else str(v)
        else:
            txt = str(v); val = str(v)
        out.append(f"| {r['key']} | {val} | {txt} | {r['evidence']} | {r.get('table','')} | {r.get('note','')} |")
    out.append("")
(RES_EN / "РЕЕСТР_ЧИСЕЛ_EN.md").write_text("\n".join(out), encoding="utf-8")
print("записей:", len(rows), "->", RES_EN / "РЕЕСТР_ЧИСЕЛ_EN.md")
