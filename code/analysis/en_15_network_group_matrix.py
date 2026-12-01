# Preprint check (third version). Links between the six network groups, from the released edge tables of this repository. Original file: код/15_network_group_matrix.py
"""Матрица связей между шестью группами сети (пересылки и копии), та же агрегация, что рисует рисунок групп сети
(fig06b в рисунки_EN.py): рёбра каналов от двух пересылок или десяти копий (таблицы проекта 05_forwards_edges_panel.csv
и 05_copies_edges_panel.csv), просуммированные по упорядоченной паре групп и типу связи. Таблица C2 приложения C
третьей версии; новых данных нет, только выписанные числа рисунка. Выход: результаты/15_network_group_matrix.csv и
записи реестра результаты/реестр/15_network_group_matrix.jsonl.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

import pandas as pd

import os
TAB = prj.TAB if os.environ.get("FIGURES_FROM_OUTPUTS") == "1" else prj.REF_TAB   # repository: released tables by default
GROUP_EN = {"банки, брокеры и РБК": "banks, brokers and the RBC group", "сетка взаимных копий": "the financial mutual-copy cluster",
            "агентства и СМИ": "news agencies and major media", "политические": "political and opinion channels",
            "прочие финансовые и крипто": "other financial and crypto channels", "Банк России": "the Bank of Russia"}
ORDER = ["агентства и СМИ", "сетка взаимных копий", "банки, брокеры и РБК", "политические", "прочие финансовые и крипто", "Банк России"]

nodes = pd.read_csv(TAB / "05_nodes.csv").set_index("channel_id")
fe = pd.read_csv(TAB / "05_forwards_edges_panel.csv"); fe = fe[fe.n >= 2]
ce_ = pd.read_csv(TAB / "05_copies_edges_panel.csv"); ce_ = ce_[ce_.n >= 10]
grp = nodes["контур"]
rows = []
for s_, d_, n in fe[["src", "channel_id", "n"]].itertuples(index=False):
    if s_ in nodes.index and d_ in nodes.index:
        rows.append((grp[s_], grp[d_], "forwards", int(n)))
for s_, d_, n in ce_[["src_id", "dst_id", "n"]].itertuples(index=False):
    if s_ in nodes.index and d_ in nodes.index:
        rows.append((grp[s_], grp[d_], "copies", int(n)))
E = pd.DataFrame(rows, columns=["источник", "получатель", "тип", "n"])
M = E.groupby(["источник", "получатель", "тип"]).n.sum().unstack("тип").fillna(0).astype(int).reset_index()
M["источник_en"] = M["источник"].map(GROUP_EN); M["получатель_en"] = M["получатель"].map(GROUP_EN)
M["порядок_источника"] = M["источник"].map(ORDER.index); M["порядок_получателя"] = M["получатель"].map(ORDER.index)
M = M.sort_values(["порядок_источника", "порядок_получателя"]).drop(columns=["порядок_источника", "порядок_получателя"])
if "forwards" not in M: M["forwards"] = 0
if "copies" not in M: M["copies"] = 0
M = M[["источник", "получатель", "источник_en", "получатель_en", "forwards", "copies"]]
M.to_csv(RES_EN / "15_network_group_matrix.csv", index=False, encoding="utf-8")

reg = Registry("15_network_group_matrix")
for r in M.itertuples(index=False):
    key = f"сеть_группы_{r.источник}_в_{r.получатель}"
    reg.num(key + "_пересылок", int(r.forwards), "описательный факт (агрегация рёбер каналов ≥2 пересылок / ≥10 копий по группам сети)", nd=0,
            table="результаты/15_network_group_matrix.csv", note=f"{r.источник_en} → {r.получатель_en}")
    reg.num(key + "_копий", int(r.copies), "описательный факт (агрегация рёбер каналов ≥2 пересылок / ≥10 копий по группам сети)", nd=0,
            table="результаты/15_network_group_matrix.csv", note=f"{r.источник_en} → {r.получатель_en}")
G = E.groupby(["источник", "получатель", "тип"]).n.sum().reset_index()
between = G[G["источник"] != G["получатель"]]
reg.num("сеть_группы_между_группами_стрелок_от_20", int((between.n >= 20).sum()), "описательный факт", nd=0,
        note="число межгрупповых стрелок с ≥20 связями (порог рисунка групп второй версии)")
reg.num("сеть_группы_между_группами_стрелок_от_200", int((between.n >= 200).sum()), "описательный факт", nd=0,
        note="число межгрупповых стрелок с ≥200 связями (порог упрощённого рисунка 7 третьей версии)")
reg.num("сеть_группы_между_группами_связей_всего", int(between.n.sum()), "описательный факт", nd=0, note="все межгрупповые связи (пересылки и копии) после порогов рёбер")
reg.num("сеть_группы_между_группами_связей_в_стрелках_от_200_%", float(between[between.n >= 200].n.sum() / between.n.sum() * 100), "описательный факт", nd=1, note="доля межгрупповых связей, попадающих в стрелки ≥200")
reg.save()
print(M.to_string(index=False))
