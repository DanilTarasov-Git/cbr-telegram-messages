"""Шаг 10. Графы каналов по каждому типу связи и их сравнение.

Для четырёх типов связей (пересылки, ссылки и упоминания, копии, смысловая близость) строим
ориентированные взвешенные графы на 95 каналах сотни (внутренний контур) и для пересылок
и ссылок — расширенный граф «сотня + внешние каналы».
Веса: число постов (n) и сумма просмотров постов-получателей (views_sum).
Меры: входящая и исходящая взвешенная степень, PageRank (по направлению влияния: источник → получатель),
посредничество, сообщества Лувена (на неориентированной симметризованной проекции, 50 запусков,
берётся разбиение с наибольшей модулярностью; устойчивость — средняя попарная нормированная
взаимная информация между запусками), роли «источник / ретранслятор / замкнутый».
Сравнение типов связей: пересечение рёбер (Жаккар), корреляция Спирмена весов на общих парах,
корреляция рангов узлов по PageRank, сходство разбиений (нормированная взаимная информация).

Выход:
  результаты/графы/<тип>_<контур>_рёбра.csv, _узлы.csv, .graphml
  результаты/таблицы/10_сравнение_типов_связей.csv, 10_сообщества.csv, 10_центральность.csv
  результаты/рисунки/10_<тип>_граф.png, 10_сравнение_типов.png
"""
from __future__ import annotations

import itertools
import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import spearmanr
from sklearn.metrics import normalized_mutual_info_score

from common import EXT, FIG, FULL, LINKS, RES, TAB, TMP, fmt, log, register, reset_registry_for

SCRIPT = "10_graphs.py"
GR = RES / "графы"
GR.mkdir(exist_ok=True)
N_LOUVAIN = 50
MIN_W = 2  # минимальный вес ребра (постов) для основного графа


def load_edges():
    """Возвращает словарь: тип -> DataFrame с колонками src_id, dst_id, n, views_sum (+ src_in_core)."""
    out = {}
    e = pd.read_csv(LINKS / "пересылки_рёбра.csv")
    out["пересылки"] = e[["src_id", "src_name", "src_in_core", "dst_id", "dst_name", "n", "views_sum"]].copy()
    e = pd.read_csv(LINKS / "ссылки_рёбра.csv")
    e = e[e.src_id.notna()].copy()
    e["src_id"] = e.src_id.astype("int64")
    e = e.groupby(["src_id", "src_name", "src_in_core", "dst_id", "dst_name"], as_index=False).agg(n=("n", "sum"), views_sum=("views_sum", "sum"))
    out["ссылки"] = e
    e = pd.read_csv(LINKS / "копии_рёбра.csv")
    e["src_in_core"] = True
    out["копии"] = e[["src_id", "src_name", "src_in_core", "dst_id", "dst_name", "n", "views_sum"]].copy()
    p = LINKS / "смысловые_рёбра.csv"
    if p.exists():
        e = pd.read_csv(p)
        e["src_in_core"] = True
        out["смысловые"] = e[["src_id", "src_name", "src_in_core", "dst_id", "dst_name", "n", "views_sum"]].copy()
    return out


def build(df, weight="n", min_w=MIN_W):
    G = nx.DiGraph()
    for r in df[df[weight] >= (min_w if weight == "n" else 0)].itertuples():
        if weight == "views_sum" and r.n < min_w:
            continue
        if int(r.src_id) == int(r.dst_id):
            continue
        w = float(getattr(r, weight))
        if w <= 0:
            continue
        G.add_edge(int(r.src_id), int(r.dst_id), weight=w, n=int(r.n), views=float(r.views_sum))
    return G


def louvain_stable(G, seeds=N_LOUVAIN):
    U = nx.Graph()
    for u, v, d in G.edges(data=True):
        w = d["weight"]
        if U.has_edge(u, v):
            U[u][v]["weight"] += w
        else:
            U.add_edge(u, v, weight=w)
    if U.number_of_edges() == 0:
        return {}, 0.0, float("nan")
    parts, mods = [], []
    for s in range(seeds):
        c = nx.community.louvain_communities(U, weight="weight", seed=s, resolution=1.0)
        parts.append(c)
        mods.append(nx.community.modularity(U, c, weight="weight"))
    best = int(np.argmax(mods))
    nodes = sorted(U.nodes())
    labels = []
    for c in parts:
        lab = {}
        for i, comm in enumerate(c):
            for n in comm:
                lab[n] = i
        labels.append([lab[n] for n in nodes])
    nmis = [normalized_mutual_info_score(labels[i], labels[j]) for i, j in itertools.combinations(range(seeds), 2)]
    lab = {}
    for i, comm in enumerate(sorted(parts[best], key=len, reverse=True)):
        for n in comm:
            lab[n] = i
    return lab, float(mods[best]), float(np.mean(nmis))


def node_table(G, names, comm):
    rows = []
    pr = nx.pagerank(G, weight="weight") if G.number_of_edges() else {}
    btw = nx.betweenness_centrality(G, weight=None, normalized=True) if G.number_of_edges() else {}
    for n in G.nodes():
        ind = sum(d["weight"] for _, _, d in G.in_edges(n, data=True))
        outd = sum(d["weight"] for _, _, d in G.out_edges(n, data=True))
        sr = (outd / (ind + outd)) if (ind + outd) > 0 else np.nan
        role = "замкнутый" if (ind + outd) == 0 else ("источник" if sr >= 0.8 else ("получатель" if sr <= 0.2 else "ретранслятор"))
        rows.append(dict(channel_id=n, name=names.get(n, str(n)), in_weight=ind, out_weight=outd, in_degree=G.in_degree(n), out_degree=G.out_degree(n),
                         pagerank=pr.get(n, 0.0), betweenness=btw.get(n, 0.0), community=comm.get(n), role=role,
                         source_ratio=(outd / (ind + outd)) if (ind + outd) > 0 else np.nan))
    return pd.DataFrame(rows).sort_values("pagerank", ascending=False)


def draw(G, names, comm, title, path, top_labels=40):
    if G.number_of_nodes() == 0:
        return
    fig, ax = plt.subplots(figsize=(12, 10))
    U = G.to_undirected()
    # вес ребра переводим в «близость» через логарифм, чтобы сверхтяжёлые пары не схлопывали рисунок
    for u, v, d in U.edges(data=True):
        d["lw"] = math.log1p(d["weight"])
    pos = nx.spring_layout(U, weight="lw", seed=3, k=2.5 / math.sqrt(max(U.number_of_nodes(), 1)), iterations=200)
    pr = nx.pagerank(G, weight="weight")
    ncol = [comm.get(n, -1) for n in G.nodes()]
    sizes = [300 + 6000 * pr[n] for n in G.nodes()]
    wmax = max(d["weight"] for _, _, d in G.edges(data=True))
    widths = [0.2 + 3 * d["weight"] / wmax for _, _, d in G.edges(data=True)]
    nx.draw_networkx_edges(G, pos, ax=ax, width=widths, alpha=0.25, arrows=True, arrowsize=6, connectionstyle="arc3,rad=0.08")
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=sizes, node_color=ncol, cmap="tab10", alpha=0.85, linewidths=0.5, edgecolors="k")
    top = sorted(G.nodes(), key=lambda n: -pr[n])[:top_labels]
    nx.draw_networkx_labels(G, pos, labels={n: names.get(n, str(n))[:22] for n in top}, ax=ax, font_size=7)
    rest = [n for n in G.nodes() if n not in set(top)]
    nx.draw_networkx_labels(G, pos, labels={n: names.get(n, str(n))[:16] for n in rest}, ax=ax, font_size=4, font_color="dimgray")
    ncomm = len(set(comm.values()))
    ax.text(0.01, 0.01, f"узлов {G.number_of_nodes()}, рёбер {G.number_of_edges()}, сообществ {ncomm}; размер узла — PageRank, цвет — сообщество, стрелка — от источника к получателю", transform=ax.transAxes, fontsize=7)
    ax.set_title(title)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    reset_registry_for(SCRIPT)
    full = pq.read_table(FULL, columns=["channel_id", "channel_name"]).to_pandas().drop_duplicates()
    names = dict(zip(full.channel_id, full.channel_name))
    names[1059815658] = "Лентач (@lentachold)"
    names[1060302681] = "Лентач (@oldlentach)"
    core = set(names)
    ref = pd.read_parquet(TMP / "справочник_каналов.parquet")
    ext_names = {int(r.channel_id): (r.name or ("@" + r.username if isinstance(r.username, str) else str(r.channel_id))) for r in ref.itertuples()}
    E = load_edges()
    for t, e in E.items():
        for r in e.itertuples():
            if int(r.src_id) not in names:
                names[int(r.src_id)] = ext_names.get(int(r.src_id), r.src_name if isinstance(r.src_name, str) else str(r.src_id))

    results = {}
    comm_tables = []
    cent_tables = []
    summary = []
    for t, e in E.items():
        for contour in (["сотня", "расширенный"] if t in ("пересылки", "ссылки") else ["сотня"]):
            ee = e[e.src_in_core] if contour == "сотня" else e
            ee = ee[ee.dst_id.isin(core)]
            for weight in ("n", "views_sum"):
                G = build(ee, weight=weight)
                if contour == "расширенный":
                    # оставляем внешние узлы с суммарным весом не меньше 20 постов, чтобы граф читался
                    ext_w = ee[~ee.src_in_core].groupby("src_id").n.sum()
                    keep = set(core) | set(ext_w[ext_w >= 20].index)
                    G = G.subgraph([n for n in G.nodes() if n in keep]).copy()
                comm, mod, nmi = louvain_stable(G)
                nodes = node_table(G, names, comm)
                key = f"{t}_{contour}_{'посты' if weight == 'n' else 'просмотры'}"
                results[key] = (G, comm, nodes)
                nodes.to_csv(GR / f"{key}_узлы.csv", index=False)
                ed = pd.DataFrame([dict(src_id=u, src_name=names.get(u, u), dst_id=v, dst_name=names.get(v, v), n=d["n"], views_sum=d["views"], weight=d["weight"]) for u, v, d in G.edges(data=True)])
                ed.to_csv(GR / f"{key}_рёбра.csv", index=False)
                H = nx.relabel_nodes(G, {n: str(n) for n in G.nodes()})
                nx.set_node_attributes(H, {str(n): names.get(n, str(n)) for n in G.nodes()}, "name")
                nx.set_node_attributes(H, {str(n): int(comm.get(n, -1)) for n in G.nodes()}, "community")
                nx.write_graphml(H, GR / f"{key}.graphml")
                summary.append(dict(тип=t, контур=contour, вес=weight, узлов=G.number_of_nodes(), рёбер=G.number_of_edges(), сумма_весов=sum(d["weight"] for _, _, d in G.edges(data=True)),
                                    плотность=nx.density(G), модулярность=mod, устойчивость_разбиения_NMI=nmi, сообществ=len(set(comm.values())),
                                    крупнейшая_компонента=len(max(nx.weakly_connected_components(G), key=len)) if G.number_of_nodes() else 0,
                                    взаимных_рёбер=sum(1 for u, v in G.edges() if G.has_edge(v, u)) // 2))
                if weight == "n":
                    draw(G, names, comm, f"{t}, {contour}, вес — посты", FIG / f"10_{t}_{contour}_граф.png")
                    register(SCRIPT, "рисунок", FIG / f"10_{t}_{contour}_граф.png", f"граф «{t}» ({contour}), размер узла — PageRank, цвет — сообщество Лувена")
                    for n, c in comm.items():
                        comm_tables.append(dict(тип=t, контур=contour, channel_id=n, name=names.get(n, n), community=c))
                cent_tables.append(nodes.assign(тип=t, контур=contour, вес=weight))
                register(SCRIPT, "файл", GR / f"{key}_узлы.csv", f"узлы графа «{t}» ({contour}, вес {weight}): степени, PageRank, посредничество, сообщество, роль")
    S = pd.DataFrame(summary)
    S.to_csv(TAB / "10_сводка_графов.csv", index=False)
    pd.DataFrame(comm_tables).to_csv(TAB / "10_сообщества.csv", index=False)
    pd.concat(cent_tables).to_csv(TAB / "10_центральность.csv", index=False)
    register(SCRIPT, "файл", TAB / "10_сводка_графов.csv", "сводка по графам: узлы, рёбра, плотность, модулярность, устойчивость разбиения")
    register(SCRIPT, "файл", TAB / "10_сообщества.csv", "принадлежность каналов к сообществам по каждому типу связи")
    register(SCRIPT, "файл", TAB / "10_центральность.csv", "центральности каналов по каждому типу связи и взвешиванию")
    for r in S.itertuples():
        register(SCRIPT, "число", TAB / "10_сводка_графов.csv", f"граф {r.тип}/{r.контур}/{r.вес}: узлов {r.узлов}, рёбер {r.рёбер}, модулярность {r.модулярность:.3f}, NMI запусков {r.устойчивость_разбиения_NMI:.3f}", None)

    # ---------- сравнение типов связей (контур сотня, вес посты)
    keys = [k for k in results if k.endswith("сотня_посты")]
    rows = []
    for a, b in itertools.combinations(keys, 2):
        Ga, ca, na = results[a]
        Gb, cb, nb = results[b]
        ea, eb = set(Ga.edges()), set(Gb.edges())
        inter = ea & eb
        jac = len(inter) / len(ea | eb) if (ea | eb) else np.nan
        # корреляция весов на общих рёбрах
        wa = [Ga[u][v]["weight"] for u, v in inter]
        wb = [Gb[u][v]["weight"] for u, v in inter]
        rho_e = spearmanr(wa, wb).correlation if len(inter) >= 5 else np.nan
        # корреляция PageRank по общим узлам
        common = sorted(set(Ga.nodes()) & set(Gb.nodes()))
        pa = na.set_index("channel_id").pagerank.reindex(common)
        pb = nb.set_index("channel_id").pagerank.reindex(common)
        rho_n = spearmanr(pa, pb).correlation if len(common) >= 5 else np.nan
        oa = na.set_index("channel_id").out_weight.reindex(common)
        ob = nb.set_index("channel_id").out_weight.reindex(common)
        rho_out = spearmanr(oa, ob).correlation if len(common) >= 5 else np.nan
        ia = na.set_index("channel_id").in_weight.reindex(common)
        ib = nb.set_index("channel_id").in_weight.reindex(common)
        rho_in = spearmanr(ia, ib).correlation if len(common) >= 5 else np.nan
        cn = [n for n in common if n in ca and n in cb]
        nmi = normalized_mutual_info_score([ca[n] for n in cn], [cb[n] for n in cn]) if len(cn) >= 5 else np.nan
        # ненаправленное пересечение (пара связана в любую сторону)
        ua = {frozenset(e) for e in ea}
        ub = {frozenset(e) for e in eb}
        jac_u = len(ua & ub) / len(ua | ub) if (ua | ub) else np.nan
        rows.append(dict(тип_А=a.replace("_сотня_посты", ""), тип_Б=b.replace("_сотня_посты", ""), рёбер_А=len(ea), рёбер_Б=len(eb), общих_рёбер=len(inter), Жаккар_рёбер=jac,
                         Жаккар_пар_без_направления=jac_u, Спирмен_весов_общих_рёбер=rho_e, общих_узлов=len(common), Спирмен_PageRank=rho_n, Спирмен_исходящей=rho_out, Спирмен_входящей=rho_in, NMI_сообществ=nmi))
    Cmp = pd.DataFrame(rows)
    Cmp.to_csv(TAB / "10_сравнение_типов_связей.csv", index=False)
    register(SCRIPT, "файл", TAB / "10_сравнение_типов_связей.csv", "попарное сравнение графов разных типов связей: пересечение рёбер, корреляции весов и центральностей, сходство сообществ")
    for r in Cmp.itertuples():
        register(SCRIPT, "число", TAB / "10_сравнение_типов_связей.csv", f"{r.тип_А} vs {r.тип_Б}: Жаккар рёбер {r.Жаккар_рёбер:.3f}, общих рёбер {r.общих_рёбер}, Спирмен PageRank {r.Спирмен_PageRank:.3f}, NMI {r.NMI_сообществ:.3f}", None)
    # рисунок сравнения
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))
    labels = [k.replace("_сотня_посты", "") for k in keys]
    for ax, col, ttl in zip(axes, ["Жаккар_рёбер", "Спирмен_PageRank", "NMI_сообществ"], ["Пересечение рёбер (Жаккар)", "Корреляция PageRank (Спирмен)", "Сходство сообществ (NMI)"]):
        M = pd.DataFrame(np.nan, index=labels, columns=labels)
        for r in Cmp.itertuples():
            M.loc[r.тип_А, r.тип_Б] = M.loc[r.тип_Б, r.тип_А] = getattr(r, col)
        np.fill_diagonal(M.values, 1.0)
        im = ax.imshow(M.values.astype(float), vmin=0, vmax=1, cmap="Blues")
        ax.set_xticks(range(len(labels)), labels, rotation=30)
        ax.set_yticks(range(len(labels)), labels)
        for i in range(len(labels)):
            for j in range(len(labels)):
                ax.text(j, i, f"{M.values[i, j]:.2f}", ha="center", va="center", fontsize=8)
        ax.set_title(ttl)
    fig.tight_layout()
    fig.savefig(FIG / "10_сравнение_типов.png", dpi=150)
    register(SCRIPT, "рисунок", FIG / "10_сравнение_типов.png", "сравнение графов разных типов связей")
    # согласованные рёбра (подтверждены двумя и более типами)
    allpairs = {}
    for k in keys:
        G = results[k][0]
        for u, v, d in G.edges(data=True):
            allpairs.setdefault((u, v), {})[k.replace("_сотня_посты", "")] = d["n"]
    rows = [dict(src_id=u, src_name=names.get(u), dst_id=v, dst_name=names.get(v), типов=len(d), **{f"n_{t}": d.get(t, 0) for t in labels}) for (u, v), d in allpairs.items()]
    AP = pd.DataFrame(rows).sort_values(["типов", "n_пересылки"], ascending=False)
    AP.to_csv(TAB / "10_рёбра_по_числу_подтверждающих_типов.csv", index=False)
    register(SCRIPT, "файл", TAB / "10_рёбра_по_числу_подтверждающих_типов.csv", "все пары каналов сотни с указанием, сколькими типами связей подтверждены")
    for k in range(1, len(labels) + 1):
        register(SCRIPT, "число", TAB / "10_рёбра_по_числу_подтверждающих_типов.csv", f"пар каналов, подтверждённых ровно {k} типами связей", int((AP.типов == k).sum()))
    log(S.to_string())
    log(Cmp.to_string())


if __name__ == "__main__":
    main()
