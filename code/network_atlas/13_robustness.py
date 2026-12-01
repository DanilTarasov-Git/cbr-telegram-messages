"""Шаг 13. Устойчивость сетевых мер к окну, порогу и взвешиванию.

Для каждого типа связи (пересылки, ссылки, копии, смысловые; контур сотня):
  - окна: пять кварталов плюс всё окно (2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3; 2023Q2 — один месяц, июнь, присоединён к 2023Q3);
  - пороги веса ребра: 1, 2, 5 постов;
  - взвешивание: посты и просмотры.
Меры: топ-10 по PageRank и по исходящему весу (источники), сообщества Лувена.
Устойчивость узла: в скольких из пяти оконных графов он входит в топ-10 (при пороге 2, вес посты).
Устойчивость ребра: в скольких кварталах оно присутствует (из таблицы рёбер).
Устойчивость сообществ: нормированная взаимная информация между разбиением по всему окну и по
каждому кварталу; между порогами; между взвешиваниями.

Выход: результаты/таблицы/13_robustness_узлов.csv, 13_robustness_сообществ.csv,
       13_robustness_рёбер.csv, 13_сводка.csv; результаты/рисунки/13_robustness_топ10.png
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.metrics import normalized_mutual_info_score

from common import FIG, FULL, LINKS, TAB, fmt, log, register, reset_registry_for

SCRIPT = "13_robustness.py"
QUARTERS = ["2023Q3", "2023Q4", "2024Q1", "2024Q2", "2024Q3"]


def load_posts():
    out = {}
    fw = pd.read_parquet(LINKS / "пересылки_посты.parquet", columns=["src_id", "src_in_core", "dst_id", "dst_time", "views"])
    fw = fw[fw.src_in_core & (fw.src_id != fw.dst_id)]
    out["пересылки"] = fw.rename(columns={"dst_time": "time"})[["src_id", "dst_id", "time", "views"]]
    lk = pd.read_parquet(LINKS / "ссылки_посты.parquet", columns=["src_id", "src_in_core", "dst_id", "dst_time", "views", "in_forward"])
    lk = lk[lk.src_in_core & (~lk.in_forward)]
    lk["src_id"] = lk.src_id.astype("int64")
    out["ссылки"] = lk.rename(columns={"dst_time": "time"})[["src_id", "dst_id", "time", "views"]]
    cp = pd.read_parquet(LINKS / "копии_посты.parquet", columns=["src_id", "dst_id", "dst_time", "views", "common_source"])
    cp = cp[~cp.common_source.astype(bool)]
    out["копии"] = cp.rename(columns={"dst_time": "time"})[["src_id", "dst_id", "time", "views"]]
    p = LINKS / "смысловые_посты.parquet"
    if p.exists():
        sm = pd.read_parquet(p, columns=["src_id", "dst_id", "dst_time", "views"])
        out["смысловые"] = sm.rename(columns={"dst_time": "time"})
    for k in out:
        t = pd.to_datetime(out[k].time, utc=True)
        q = t.dt.year.astype(str) + "Q" + t.dt.quarter.astype(str)
        out[k] = out[k].assign(quarter=q.replace({"2023Q2": "2023Q3"}))
    return out


def graph(df, min_w, weight):
    e = df.groupby(["src_id", "dst_id"]).agg(n=("views", "size"), v=("views", "sum")).reset_index()
    e = e[e.n >= min_w]
    G = nx.DiGraph()
    for r in e.itertuples():
        w = float(r.n if weight == "посты" else max(r.v, 1.0))
        G.add_edge(int(r.src_id), int(r.dst_id), weight=w)
    return G


def measures(G):
    if G.number_of_edges() == 0:
        return {}, {}, {}
    pr = nx.pagerank(G, weight="weight")
    outw = {n: sum(d["weight"] for _, _, d in G.out_edges(n, data=True)) for n in G.nodes()}
    U = nx.Graph()
    for u, v, d in G.edges(data=True):
        U.add_edge(u, v, weight=U[u][v]["weight"] + d["weight"] if U.has_edge(u, v) else d["weight"])
    best, bm = None, -1
    for s in range(20):
        c = nx.community.louvain_communities(U, weight="weight", seed=s)
        m = nx.community.modularity(U, c, weight="weight")
        if m > bm:
            best, bm = c, m
    comm = {n: i for i, cset in enumerate(best) for n in cset}
    return pr, outw, comm


def main():
    reset_registry_for(SCRIPT)
    full = pq.read_table(FULL, columns=["channel_id", "channel_name"]).to_pandas().drop_duplicates()
    names = dict(zip(full.channel_id, full.channel_name))
    names[1059815658] = "Лентач (@lentachold)"
    names[1060302681] = "Лентач (@oldlentach)"
    P = load_posts()
    node_rows, comm_rows, edge_rows, summ = [], [], [], []
    top_stability = {}
    for t, df in P.items():
        # базовое разбиение: всё окно, порог 2, посты
        G0 = graph(df, 2, "посты")
        pr0, out0, c0 = measures(G0)
        top10_pr0 = set(sorted(pr0, key=lambda n: -pr0[n])[:10])
        top10_out0 = set(sorted(out0, key=lambda n: -out0[n])[:10])
        # по кварталам
        in_top_pr = {n: 0 for n in G0.nodes()}
        in_top_out = {n: 0 for n in G0.nodes()}
        for q in QUARTERS:
            Gq = graph(df[df.quarter == q], 2, "посты")
            prq, outq, cq = measures(Gq)
            if not prq:
                continue
            for n in sorted(prq, key=lambda n: -prq[n])[:10]:
                in_top_pr[n] = in_top_pr.get(n, 0) + 1
            for n in sorted(outq, key=lambda n: -outq[n])[:10]:
                in_top_out[n] = in_top_out.get(n, 0) + 1
            common = [n for n in c0 if n in cq]
            nmi = normalized_mutual_info_score([c0[n] for n in common], [cq[n] for n in common]) if len(common) >= 5 else np.nan
            comm_rows.append(dict(тип=t, сравнение=f"всё окно vs {q}", общих_узлов=len(common), NMI=nmi, узлов_в_квартале=Gq.number_of_nodes(), рёбер_в_квартале=Gq.number_of_edges()))
        # пороги и взвешивание
        for mw in (1, 5):
            Gm = graph(df, mw, "посты")
            prm, outm, cm = measures(Gm)
            common = [n for n in c0 if n in cm]
            comm_rows.append(dict(тип=t, сравнение=f"порог 2 vs порог {mw}", общих_узлов=len(common), NMI=normalized_mutual_info_score([c0[n] for n in common], [cm[n] for n in common]) if len(common) >= 5 else np.nan, узлов_в_квартале=Gm.number_of_nodes(), рёбер_в_квартале=Gm.number_of_edges()))
            top = set(sorted(prm, key=lambda n: -prm[n])[:10])
            summ.append(dict(тип=t, вариант=f"порог {mw}, посты", совпадение_топ10_PageRank_с_базой=len(top & top10_pr0) / 10, совпадение_топ10_источников_с_базой=len(set(sorted(outm, key=lambda n: -outm[n])[:10]) & top10_out0) / 10))
        Gv = graph(df, 2, "просмотры")
        prv, outv, cv = measures(Gv)
        common = [n for n in c0 if n in cv]
        comm_rows.append(dict(тип=t, сравнение="посты vs просмотры", общих_узлов=len(common), NMI=normalized_mutual_info_score([c0[n] for n in common], [cv[n] for n in common]) if len(common) >= 5 else np.nan, узлов_в_квартале=Gv.number_of_nodes(), рёбер_в_квартале=Gv.number_of_edges()))
        summ.append(dict(тип=t, вариант="порог 2, просмотры", совпадение_топ10_PageRank_с_базой=len(set(sorted(prv, key=lambda n: -prv[n])[:10]) & top10_pr0) / 10, совпадение_топ10_источников_с_базой=len(set(sorted(outv, key=lambda n: -outv[n])[:10]) & top10_out0) / 10))
        for n in G0.nodes():
            node_rows.append(dict(тип=t, канал=names.get(n, n), channel_id=n, pagerank_всё_окно=pr0.get(n, 0), исходящий_вес_всё_окно=out0.get(n, 0), в_топ10_PageRank_база=n in top10_pr0, кварталов_в_топ10_PageRank=in_top_pr.get(n, 0), в_топ10_источников_база=n in top10_out0, кварталов_в_топ10_источников=in_top_out.get(n, 0), сообщество_база=c0.get(n)))
        # рёбра по кварталам
        eq = df.groupby(["src_id", "dst_id", "quarter"]).size().unstack(fill_value=0)
        eq["кварталов_с_ребром"] = (eq[[q for q in QUARTERS if q in eq.columns]] > 0).sum(axis=1)
        eq["всего"] = eq[[q for q in QUARTERS if q in eq.columns]].sum(axis=1)
        eq = eq.reset_index()
        eq["тип"] = t
        eq["src_name"] = eq.src_id.map(names)
        eq["dst_name"] = eq.dst_id.map(names)
        edge_rows.append(eq)
        stable = eq[(eq.всего >= 5)]
        top_stability[t] = (int((stable.кварталов_с_ребром >= 4).sum()), int(len(stable)))
        register(SCRIPT, "число", TAB / "13_robustness_рёбер.csv", f"{t}: рёбер с 5+ постами всего", int(len(stable)))
        register(SCRIPT, "число", TAB / "13_robustness_рёбер.csv", f"{t}: из них присутствуют в 4–5 кварталах из 5", int((stable.кварталов_с_ребром >= 4).sum()))
        register(SCRIPT, "число", TAB / "13_robustness_рёбер.csv", f"{t}: из них только в одном квартале", int((stable.кварталов_с_ребром == 1).sum()))
    N = pd.DataFrame(node_rows)
    N.to_csv(TAB / "13_robustness_узлов.csv", index=False)
    C = pd.DataFrame(comm_rows)
    C.to_csv(TAB / "13_robustness_сообществ.csv", index=False)
    E = pd.concat(edge_rows, ignore_index=True)
    E.to_csv(TAB / "13_robustness_рёбер.csv", index=False)
    S = pd.DataFrame(summ)
    S.to_csv(TAB / "13_сводка.csv", index=False)
    register(SCRIPT, "файл", TAB / "13_robustness_узлов.csv", "узлы: попадание в топ-10 по кварталам (PageRank и исходящий вес)")
    register(SCRIPT, "файл", TAB / "13_robustness_сообществ.csv", "сходство разбиений на сообщества между окнами, порогами и взвешиваниями (NMI)")
    register(SCRIPT, "файл", TAB / "13_robustness_рёбер.csv", "рёбра по кварталам: в скольких кварталах присутствуют")
    register(SCRIPT, "файл", TAB / "13_сводка.csv", "совпадение топ-10 при смене порога и взвешивания")
    for t in P:
        x = N[N.тип == t]
        register(SCRIPT, "число", TAB / "13_robustness_узлов.csv", f"{t}: узлов из базового топ-10 PageRank, которые в топ-10 не менее чем в 3 кварталах", int((x.в_топ10_PageRank_база & (x.кварталов_в_топ10_PageRank >= 3)).sum()))
        register(SCRIPT, "число", TAB / "13_robustness_узлов.csv", f"{t}: узлов из базового топ-10 источников, которые в топ-10 не менее чем в 3 кварталах", int((x.в_топ10_источников_база & (x.кварталов_в_топ10_источников >= 3)).sum()))
        for r in C[C.тип == t].itertuples():
            register(SCRIPT, "число", TAB / "13_robustness_сообществ.csv", f"{t}: NMI {r.сравнение}", float(r.NMI) if pd.notna(r.NMI) else None)
        for r in S[S.тип == t].itertuples():
            register(SCRIPT, "число", TAB / "13_сводка.csv", f"{t}: {r.вариант}: совпадение топ-10 PageRank с базой", float(r.совпадение_топ10_PageRank_с_базой))
    # рисунок
    fig, axes = plt.subplots(1, len(P), figsize=(5 * len(P), 5))
    if len(P) == 1:
        axes = [axes]
    for ax, t in zip(axes, P):
        x = N[(N.тип == t) & N.в_топ10_PageRank_база].sort_values("pagerank_всё_окно", ascending=False)
        ax.barh([names.get(n, str(n))[:20] for n in x.channel_id][::-1], x.кварталов_в_топ10_PageRank.values[::-1], color="C0")
        ax.set_xlim(0, 5)
        ax.set_xlabel("кварталов в топ-10 по PageRank (из 5)")
        ax.set_title(t)
    fig.tight_layout()
    fig.savefig(FIG / "13_robustness_топ10.png", dpi=150)
    register(SCRIPT, "рисунок", FIG / "13_robustness_топ10.png", "устойчивость топ-10 по PageRank по кварталам")
    log(S.to_string())
    log(C.to_string())


if __name__ == "__main__":
    main()
