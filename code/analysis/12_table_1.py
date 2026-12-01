# Table 1 of the Russian version from the tables of scripts 02 and 03. Original file: 12_table_1.py
"""Таблица 1 статьи: эхо по посылам в целом и вокруг заседаний. Пишет статья/таблица_1.md (вставляется в текст при сборке)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa

e = pd.read_csv(TAB / "02_echo_by_message.csv").set_index("посыл")
ph = pd.read_csv(TAB / "03_echo_by_phase.csv")
pl = pd.read_csv(TAB / "03_placebo_tone_gap.csv").set_index("посыл")
g = lambda f, tk: ph[(ph.фаза == f) & (ph.посыл == tk)]["эхо_%"].iloc[0]  # noqa
n = lambda f, tk: ph[(ph.фаза == f) & (ph.посыл == tk)]["пар"].iloc[0]  # noqa
rows = ["| Посыл | Пар | Эхо, по постам | Эхо, по просмотрам | Первые 3 часа: эхо (пар) | Сутки 2–3: эхо (пар) | p против плацебо |",
        "|--------------------------|--------|---------|------------|-------------|-------------|---------|"]
for tk in ["t3", "t1", "t2", "t5", "t4"]:
    p = pl.loc[tk, "p"]
    ps = fmt(p, 3)
    rows.append(f"| {THEME[tk]} | {fmt(e.loc[tk, 'пар'], 0)} | {fmt(e.loc[tk, 'эхо_посты_%'], 0)} | {fmt(e.loc[tk, 'эхо_просмотры_%'], 0)} | "
                f"{fmt(g('первые 3 часа', tk), 0)} ({fmt(n('первые 3 часа', tk), 0)}) | {fmt(g('сутки 2–3', tk), 0)} ({fmt(n('сутки 2–3', tk), 0)}) | {ps} |")
out = "\n".join(rows) + "\n"
(RES / "table_1.md").write_text(out, encoding="utf-8")  # repository: was статья/таблица_1.md
reg = Registry("12_table_1")
reg.num("p_плацебо_граница_таблицы", 0.01, "обозначение в таблице", nd=2)
reg.save()
print(out)
