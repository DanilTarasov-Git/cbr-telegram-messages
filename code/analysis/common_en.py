"""Shared module of the preprint's added checks (stages 2a and 2b of the English version).

Repository version: the paper's common.py sits in the same folder and is imported as `prj`; outputs go to
outputs/tables_en, outputs/registry_en and outputs/figures_en; channel names come from data/channels.csv.

Original Russian docstring: Общий модуль скриптов папки ЦБ_препринт_EN: пути, реестр чисел, обёртки над common.py проекта.

Папки проекта только читаются. Константы, загрузчики и типы каналов берутся из
`ЦБ_статья_итог/код/common.py` (импорт; его mkdir касается уже существующих папок проекта и ничего не меняет).
Всё новое пишется только в `результаты/` и `рисунки/` этой папки; реестр чисел этой папки отдельный.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common as prj  # noqa: E402  (repository: the paper's paths and definitions, same folder)

ROOT_EN = prj.REPO
RES_EN = prj.RES / "tables_en"
REG_EN = prj.RES / "registry_en"
FIG_EN = prj.RES / "figures_en"
for _d in (RES_EN, REG_EN, FIG_EN):
    _d.mkdir(parents=True, exist_ok=True)

# короткие английские имена посылов для рисунков (6_ГЛОССАРИЙ_EN.md)
SHORT_EN = {"t1": "rate high for long", "t2": "4% target stays", "t3": "saving pays",
            "t4": "demand-driven inflation", "t5": "end of subsidised mortgages"}
TYPE_EN = {"агентства и СМИ": "news agencies and major media", "политические": "political and opinion",
           "финансовые": "financial", "криптовалютные": "crypto", "банковские": "banks and brokers",
           "официальные": "official", "прочие": "other"}


def channel_names_en() -> pd.DataFrame:
    # repository: data/channels.csv carries the columns of рисунки/channel_names_en.csv (name_ru, name_en, figure_marker, ...)
    return pd.read_csv(prj.SUBS)


def name_en(ru: str, table: pd.DataFrame | None = None) -> str:
    t = channel_names_en() if table is None else table
    m = t.set_index("name_ru")["name_en"]
    return m.get(ru, ru)


class Registry:
    """Реестр чисел этой папки: results/реестр/<script>.jsonl, перезапись при каждом прогоне."""

    def __init__(self, script: str):
        self.script = script
        self.items = []

    def num(self, key, value, evidence, table="", nd=1, note=""):
        if isinstance(value, (np.floating, np.integer)):
            value = value.item()
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            value = None
        self.items.append({"key": key, "value": value, "nd": nd, "evidence": evidence, "table": table,
                           "note": note, "script": self.script})
        return value

    def save(self):
        with open(REG_EN / f"{self.script}.jsonl", "w", encoding="utf-8") as f:
            for it in self.items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
        print(f"[реестр EN] {self.script}: {len(self.items)} записей")


def save_tab(df: pd.DataFrame, name: str) -> str:
    path = RES_EN / name
    df.to_csv(path, index=False, encoding="utf-8")
    return str(path.relative_to(ROOT_EN))


def fmt_en(x, nd=1) -> str:
    """Число для английского текста: запятая между тысячами, точка как десятичный знак."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    if nd == 0:
        return f"{int(round(x)):,}"
    return f"{x:,.{nd}f}"
