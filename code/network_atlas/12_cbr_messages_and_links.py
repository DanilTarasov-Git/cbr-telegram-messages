"""Шаг 12. Связи и посылы Банка России: через какие узлы проходят посылы и контрнарративы,
где они переворачиваются.

1. Доля постов с посылами ЦБ в каждом типе связи против доли в корпусе (факт).
2. По каждому посылу t1…t5: каналы-источники (чьи посты с посылом берут другие) и
   каналы-ретрансляторы (кто берёт) — по пересылкам, копиям и смысловым парам; с просмотрами.
3. Переворот направления: пары связанных постов (исходный и производный), у обоих найден один
   и тот же посыл, направления «+»/«−» из preds.parquet. Доля несовпадений против нуля:
   случайные пары постов с тем же посылом из того же дня (1 000 перестановок).
   По каналам-получателям — у кого переворот чаще ожидаемого.
4. Канал Банка России (@centralbank_russia): кто пересылает, ссылается, копирует; запаздывание;
   какие посылы берут чаще.
5. Пути посылов: граф «источник → получатель» только по постам с посылом, по каждому посылу
   отдельно, с PageRank и долей «+».

Выход: результаты/таблицы/12_*.csv, результаты/рисунки/12_*.png
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from common import FIG, FULL, LINKS, PREDS, TAB, TMP, fmt, log, register, reset_registry_for

SCRIPT = "12_cbr_messages_and_links.py"
CBR_ID = 1680634724
TOPICS = {"t1": "ставка высокая надолго", "t2": "цель 4 % без вариантов", "t3": "сберегать сейчас выгодно", "t4": "инфляция от перегретого спроса", "t5": "эпоха льготной ипотеки заканчивается"}
RNG = np.random.RandomState(5)


def main():
    reset_registry_for(SCRIPT)
    full = pq.read_table(FULL, columns=["channel_id", "channel_name", "message_id", "post_date", "views", "prefilter_pass", "bert_topic_any"] + [f"pred_t{i}" for i in range(1, 6)]).to_pandas()
    names = dict(zip(full.channel_id, full.channel_name))
    names[1059815658] = "Лентач (@lentachold)"
    names[1060302681] = "Лентач (@oldlentach)"
    preds = pq.read_table(PREDS, columns=["channel_id", "message_id", "post_date"] + [f"t{i}_direction_pred" for i in range(1, 6)] + [f"pred_t{i}" for i in range(1, 6)]).to_pandas()
    preds["day"] = preds.post_date.str[:10]
    key = lambda df, a, b: list(zip(df[a], df[b]))
    full_idx = full.set_index(["channel_id", "message_id"])
    pred_idx = preds.set_index(["channel_id", "message_id"])

    # ---------- связи с метками
    FW = pd.read_parquet(LINKS / "пересылки_посты.parquet")
    FW = FW.rename(columns={"src_message_id": "src_mid", "dst_message_id": "dst_mid"})
    FW = FW[FW.src_id != FW.dst_id]
    FW["kind"] = "пересылка"
    CP = pd.read_parquet(LINKS / "копии_посты.parquet").rename(columns={"src_message_id": "src_mid", "dst_message_id": "dst_mid"})
    CP = CP[~CP.common_source.astype(bool)]
    CP["kind"] = "копия (" + CP.kind + ")"
    SM = pd.read_parquet(LINKS / "смысловые_посты.parquet").rename(columns={"src_message_id": "src_mid", "dst_message_id": "dst_mid"}) if (LINKS / "смысловые_посты.parquet").exists() else pd.DataFrame()
    if len(SM):
        SM["kind"] = "смысловая"
    LK = pd.read_parquet(LINKS / "ссылки_посты.parquet")
    LK = LK[(~LK.in_forward) & LK.src_in_core & (LK.kind == "пост")].rename(columns={"target_post": "src_mid", "dst_message_id": "dst_mid"})
    LK["src_id"] = LK.src_id.astype("int64")
    LK["kind"] = "ссылка на пост"
    cols = ["kind", "src_id", "src_mid", "dst_id", "dst_mid", "views"]
    ALL = pd.concat([FW[cols], CP[cols], SM[cols] if len(SM) else None, LK[cols]], ignore_index=True)
    ALL["src_mid"] = ALL.src_mid.astype("Int64")
    for side in ("src", "dst"):
        k = list(zip(ALL[f"{side}_id"], ALL[f"{side}_mid"]))
        for t in range(1, 6):
            ALL[f"{side}_t{t}"] = full_idx[f"pred_t{t}"].reindex(k).values
            ALL[f"{side}_dir_t{t}"] = pred_idx[f"t{t}_direction_pred"].reindex(k).values
        ALL[f"{side}_any"] = full_idx.bert_topic_any.reindex(k).values
        ALL[f"{side}_prefilter"] = full_idx.prefilter_pass.reindex(k).values
    ALL["src_name"] = ALL.src_id.map(names)
    ALL["dst_name"] = ALL.dst_id.map(names)
    ALL.to_parquet(TMP / "12_связи_с_метками.parquet", index=False)

    # 1. доли
    base_any = full.bert_topic_any.mean()
    base_pref = full.prefilter_pass.mean()
    rows = []
    for k, g in ALL.groupby("kind"):
        rows.append(dict(тип=k, пар=len(g), доля_посыл_у_производного=g.dst_any.mean(), доля_посыл_у_исходного=g.src_any.mean(),
                         доля_посыл_в_корпусе=base_any, доля_фильтр_у_производного=g.dst_prefilter.mean(), доля_фильтр_в_корпусе=base_pref,
                         просмотры_производных_с_посылом=g.loc[g.dst_any == 1, "views"].sum(), просмотры_производных_всего=g.views.sum()))
    D = pd.DataFrame(rows)
    D.to_csv(TAB / "12_доля_посылов_по_типам_связей.csv", index=False)
    register(SCRIPT, "файл", TAB / "12_доля_посылов_по_типам_связей.csv", "доля постов с посылами ЦБ среди связанных постов по типам связей против корпуса")
    for r in D.itertuples():
        register(SCRIPT, "число", TAB / "12_доля_посылов_по_типам_связей.csv", f"{r.тип}: доля производных постов с посылом, %", float(r.доля_посыл_у_производного * 100))
    register(SCRIPT, "число", TAB / "12_доля_посылов_по_типам_связей.csv", "доля постов с посылом в корпусе, %", float(base_any * 100))

    # далее — только связи внутри сотни (у внешних источников нет меток)
    ALL = ALL[ALL.src_id.isin(names.keys())].copy()
    # 2. источники и ретрансляторы по посылам
    rows = []
    for t in range(1, 6):
        g = ALL[(ALL[f"dst_t{t}"] == 1) | (ALL[f"src_t{t}"] == 1)]
        for cid in names:
            s = g[(g.src_id == cid) & (g[f"src_t{t}"] == 1)]
            d = g[(g.dst_id == cid) & (g[f"dst_t{t}"] == 1)]
            if len(s) + len(d) == 0:
                continue
            rows.append(dict(посыл=f"t{t}", канал=names[cid], channel_id=cid, отдал_постов=len(s), отдал_получателям=s.dst_id.nunique(), просмотры_у_получателей=s.views.sum(),
                             взял_постов=len(d), взял_у_источников=d.src_id.nunique(), просмотры_взятого=d.views.sum(),
                             отдал_пересылок=int((s.kind == "пересылка").sum()), отдал_копий=int(s.kind.str.startswith("копия").sum()), отдал_смысловых=int((s.kind == "смысловая").sum()),
                             взял_пересылок=int((d.kind == "пересылка").sum()), взял_копий=int(d.kind.str.startswith("копия").sum()), взял_смысловых=int((d.kind == "смысловая").sum()),
                             своих_постов_с_посылом=int(((full.channel_id == cid) & (full[f"pred_t{t}"] == 1)).sum())))
    R = pd.DataFrame(rows).sort_values(["посыл", "отдал_постов"], ascending=[True, False])
    R.to_csv(TAB / "12_источники_и_ретрансляторы_по_посылам.csv", index=False)
    register(SCRIPT, "файл", TAB / "12_источники_и_ретрансляторы_по_посылам.csv", "по каждому посылу: кто отдаёт посты с посылом другим каналам и кто берёт, с просмотрами")

    # 3. переворот направления
    rows = []
    flips = []
    for t in range(1, 6):
        g = ALL[(ALL[f"src_t{t}"] == 1) & (ALL[f"dst_t{t}"] == 1) & ALL[f"src_dir_t{t}"].notna() & ALL[f"dst_dir_t{t}"].notna()].copy()
        if len(g) == 0:
            continue
        g["flip"] = g[f"src_dir_t{t}"] != g[f"dst_dir_t{t}"]
        obs = g.flip.mean()
        # ноль: случайные пары постов с тем же посылом из того же дня, что производный пост
        pt = preds[preds[f"pred_t{t}"] == 1]
        byday = {d: grp[f"t{t}_direction_pred"].values for d, grp in pt.groupby("day")}
        dst_days = full_idx.post_date.reindex(list(zip(g.dst_id, g.dst_mid))).str[:10].values
        dst_dirs = g[f"dst_dir_t{t}"].values
        null = []
        for _ in range(1000):
            mism = 0
            n = 0
            for d, dd in zip(dst_days, dst_dirs):
                arr = byday.get(d)
                if arr is None or len(arr) < 2:
                    continue
                mism += arr[RNG.randint(len(arr))] != dd
                n += 1
            null.append(mism / n if n else np.nan)
        null = np.array(null)
        share_minus = (pt[f"t{t}_direction_pred"] == "-").mean()
        rows.append(dict(посыл=f"t{t}", название=TOPICS[f"t{t}"], пар=len(g), переворотов=int(g.flip.sum()), доля_переворотов=obs, ноль_среднее=float(np.nanmean(null)), ноль_95=float(np.nanquantile(null, .95)),
                         p_эмп=float((null >= obs).mean()), доля_минус_в_корпусе=share_minus,
                         плюс_в_минус=int(((g[f"src_dir_t{t}"] == "+") & (g[f"dst_dir_t{t}"] == "-")).sum()), минус_в_плюс=int(((g[f"src_dir_t{t}"] == "-") & (g[f"dst_dir_t{t}"] == "+")).sum()),
                         по_пересылкам_переворотов=int(g[g.kind == "пересылка"].flip.sum()), по_пересылкам_пар=int((g.kind == "пересылка").sum())))
        g["посыл"] = f"t{t}"
        flips.append(g[["посыл", "kind", "src_id", "src_name", "src_mid", "dst_id", "dst_name", "dst_mid", f"src_dir_t{t}", f"dst_dir_t{t}", "flip", "views"]].rename(columns={f"src_dir_t{t}": "src_dir", f"dst_dir_t{t}": "dst_dir"}))
    FL = pd.DataFrame(rows)
    FL.to_csv(TAB / "12_перевороты_направления.csv", index=False)
    register(SCRIPT, "файл", TAB / "12_перевороты_направления.csv", "доля пар связанных постов с противоположным направлением по посылу против перестановочного нуля")
    for r in FL.itertuples():
        register(SCRIPT, "число", TAB / "12_перевороты_направления.csv", f"{r.посыл}: пар {r.пар}, доля переворотов {r.доля_переворотов*100:.1f} %, ноль {r.ноль_среднее*100:.1f} %, p={r.p_эмп:.3f}", None)
    F = pd.concat(flips, ignore_index=True) if flips else pd.DataFrame()
    if len(F):
        F.to_csv(TAB / "12_перевороты_пары_постов.csv", index=False)
        # по получателям: доля переворотов среди пар, где получатель этот канал
        bych = F.groupby(["dst_id", "dst_name"]).agg(пар=("flip", "size"), переворотов=("flip", "sum")).reset_index()
        bych["доля"] = bych.переворотов / bych.пар
        bych = bych[bych.пар >= 10].sort_values("доля", ascending=False)
        bych.to_csv(TAB / "12_перевороты_по_получателям.csv", index=False)
        bysrc = F.groupby(["src_id", "src_name"]).agg(пар=("flip", "size"), переворотов=("flip", "sum")).reset_index()
        bysrc["доля"] = bysrc.переворотов / bysrc.пар
        bysrc = bysrc[bysrc.пар >= 10].sort_values("доля", ascending=False)
        bysrc.to_csv(TAB / "12_перевороты_по_источникам.csv", index=False)
        register(SCRIPT, "файл", TAB / "12_перевороты_по_получателям.csv", "доля переворотов направления по каналам-получателям (10+ пар)")
        register(SCRIPT, "файл", TAB / "12_перевороты_по_источникам.csv", "доля переворотов направления по каналам-источникам (10+ пар)")
        byk = F.groupby("kind").agg(пар=("flip", "size"), переворотов=("flip", "sum")).reset_index()
        byk["доля"] = byk.переворотов / byk.пар
        byk.to_csv(TAB / "12_перевороты_по_типам_связей.csv", index=False)
        for r in byk.itertuples():
            register(SCRIPT, "число", TAB / "12_перевороты_по_типам_связей.csv", f"{r.kind}: доля переворотов, % (пар {r.пар})", float(r.доля * 100))

    # 4. канал Банка России
    cb = ALL[ALL.src_id == CBR_ID]
    LKc = pd.read_parquet(LINKS / "ссылки_посты.parquet")
    LKc = LKc[(~LKc.in_forward) & (LKc.src_id == CBR_ID)]
    rows = []
    for cid, g in cb.groupby("dst_id"):
        rows.append(dict(канал=names[cid], channel_id=cid, пересылок=int((g.kind == "пересылка").sum()), копий=int(g.kind.str.startswith("копия").sum()), смысловых=int((g.kind == "смысловая").sum()), ссылок_на_посты=int((g.kind == "ссылка на пост").sum()),
                         ссылок_всего=int((LKc.dst_id == cid).sum()), просмотры=g.views.sum(), доля_с_посылом=g.dst_any.mean()))
    for cid, n in LKc.groupby("dst_id").size().items():
        if cid not in cb.dst_id.values:
            rows.append(dict(канал=names[cid], channel_id=cid, пересылок=0, копий=0, смысловых=0, ссылок_на_посты=0, ссылок_всего=int(n), просмотры=0, доля_с_посылом=np.nan))
    CB = pd.DataFrame(rows).sort_values(["пересылок", "ссылок_всего"], ascending=False)
    CB.to_csv(TAB / "12_канал_Банка_России_кто_берёт.csv", index=False)
    register(SCRIPT, "файл", TAB / "12_канал_Банка_России_кто_берёт.csv", "кто пересылает, копирует и цитирует канал Банка России")
    register(SCRIPT, "число", TAB / "12_канал_Банка_России_кто_берёт.csv", "каналов сотни, пересылавших канал Банка России", int((CB.пересылок > 0).sum()))
    register(SCRIPT, "число", TAB / "12_канал_Банка_России_кто_берёт.csv", "пересылок из канала Банка России в сотню", int(CB.пересылок.sum()))
    register(SCRIPT, "число", TAB / "12_канал_Банка_России_кто_берёт.csv", "ссылок на канал Банка России из сотни", int(CB.ссылок_всего.sum()))
    fwcb = FW[FW.src_id == CBR_ID]
    if len(fwcb):
        register(SCRIPT, "число", TAB / "12_канал_Банка_России_кто_берёт.csv", "медианное запаздывание пересылки поста Банка России, ч", float(fwcb.lag_hours.median()))
    # сколько постов ЦБ с посылами вообще пересылали
    cbposts = full[full.channel_id == CBR_ID]
    reposted = set(fwcb.src_mid.dropna().astype(int))
    register(SCRIPT, "число", TAB / "12_канал_Банка_России_кто_берёт.csv", "постов канала Банка России в окне", int(len(cbposts)))
    register(SCRIPT, "число", TAB / "12_канал_Банка_России_кто_берёт.csv", "из них переслал хотя бы один канал сотни", int(cbposts.message_id.isin(reposted).sum()))
    register(SCRIPT, "число", TAB / "12_канал_Банка_России_кто_берёт.csv", "постов Банка России с посылом, пересланных сотней", int((cbposts.message_id.isin(reposted) & (cbposts.bert_topic_any == 1)).sum()))

    # 5. графы по посылам
    rows = []
    fig, axes = plt.subplots(1, 5, figsize=(26, 6))
    for t, ax in zip(range(1, 6), axes):
        g = ALL[(ALL[f"dst_t{t}"] == 1) | (ALL[f"src_t{t}"] == 1)]
        e = g.groupby(["src_id", "dst_id"]).agg(n=("views", "size"), views=("views", "sum")).reset_index()
        G = nx.DiGraph()
        for r in e[e.n >= 2].itertuples():
            G.add_edge(r.src_id, r.dst_id, weight=float(r.n), views=float(r.views))
        if G.number_of_edges() == 0:
            continue
        pr = nx.pagerank(G, weight="weight")
        plus = {}
        for cid in G.nodes():
            p = preds[(preds.channel_id == cid) & (preds[f"pred_t{t}"] == 1)][f"t{t}_direction_pred"]
            plus[cid] = (p == "+").mean() if len(p) else np.nan
        for cid in G.nodes():
            rows.append(dict(посыл=f"t{t}", канал=names[cid], channel_id=cid, pagerank=pr[cid], исходящий_вес=sum(d["weight"] for _, _, d in G.out_edges(cid, data=True)), входящий_вес=sum(d["weight"] for _, _, d in G.in_edges(cid, data=True)), доля_плюс=plus[cid]))
        pos = nx.spring_layout(G.to_undirected(), seed=1, weight="weight")
        col = [plus[n] if not np.isnan(plus[n]) else 0.5 for n in G.nodes()]
        nx.draw_networkx_edges(G, pos, ax=ax, alpha=.2, arrows=True, arrowsize=5, width=[0.3 + d["weight"] / 10 for _, _, d in G.edges(data=True)])
        nx.draw_networkx_nodes(G, pos, ax=ax, node_size=[200 + 4000 * pr[n] for n in G.nodes()], node_color=col, cmap="RdYlGn", vmin=0, vmax=1, edgecolors="k", linewidths=.4)
        top = sorted(G.nodes(), key=lambda n: -pr[n])[:14]
        nx.draw_networkx_labels(G, pos, {n: names[n][:16] for n in top}, ax=ax, font_size=6)
        ax.set_title(f"t{t}: {TOPICS[f't{t}']}\n(цвет — доля «+» у канала, размер — PageRank)", fontsize=9)
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(FIG / "12_графы_по_посылам.png", dpi=130)
    register(SCRIPT, "рисунок", FIG / "12_графы_по_посылам.png", "графы передачи постов с каждым посылом между каналами сотни")
    PG = pd.DataFrame(rows).sort_values(["посыл", "pagerank"], ascending=[True, False])
    PG.to_csv(TAB / "12_узлы_графов_по_посылам.csv", index=False)
    register(SCRIPT, "файл", TAB / "12_узлы_графов_по_посылам.csv", "узлы графов по посылам: PageRank, веса, доля «+»")
    log("готово")


if __name__ == "__main__":
    main()
