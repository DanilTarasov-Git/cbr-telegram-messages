"""Шаг 9. Таблица связей «смысловая близость без дословного копирования».

Эмбеддинги rubert-tiny2 (скрипт 04). Для каждого поста ищем посты других каналов в
следующие 48 часов с косинусной близостью не ниже порога. Порог калибруется:
  - по дословным парам (скрипт 07) — распределение косинуса у заведомо одинаковых текстов;
  - по случайным парам постов разных каналов одного дня — 99,9-й процентиль задаёт порог
    (ожидаемая доля ложных пар среди случайных не больше 0,1 %).
Чтобы отсечь совпадения шаблонных рубрик (ежедневные сводки, прогнозы погоды и т. п.), пара
дополнительно должна делить не меньше 2 «редких» слов (документная частота ниже 0,2 % постов):
это гарантирует, что речь об одном событии, а не об одинаковом формате.
Из результата исключаются пары, уже найденные как дословные или близкие копии, и пары,
где поздний пост — пересылка. Направление: от раннего к позднему.

Выход:
  результаты/связи/смысловые_посты.parquet / .csv
  результаты/связи/смысловые_рёбра.csv
  результаты/рисунки/09_калибровка_порога.png
"""
from __future__ import annotations

import re
import time
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from common import FIG, FULL, LINKS, TMP, fmt, log, register, reset_registry_for

SCRIPT = "09_links_semantic.py"
WINDOW_H = 48
RARE_DF = 0.002
MIN_RARE_SHARED = 2
RNG = np.random.RandomState(11)


def main():
    reset_registry_for(SCRIPT)
    t0 = time.time()
    E = np.load(TMP / "эмбеддинги.npy")
    idx = pd.read_parquet(TMP / "эмбеддинги_индекс.parquet")
    idx["ts"] = (pd.to_datetime(idx.post_date, utc=True).astype("int64") // 10 ** 9).astype(np.int64)
    order = np.argsort(idx.ts.values, kind="stable")
    idx = idx.iloc[order].reset_index(drop=True)
    E = E[order]
    ts = idx.ts.values
    ch = idx.channel_id.values
    F = pd.read_parquet(TMP / "поля_сырья.parquet", columns=["channel_id", "message_id", "fwd", "views"])
    fwd_set = set(zip(F.channel_id[F.fwd], F.message_id[F.fwd]))
    views = dict(zip(zip(F.channel_id, F.message_id), F.views))
    T = pd.read_parquet(TMP / "тексты_норм.parquet", columns=["channel_id", "message_id", "norm"])
    norm = dict(zip(zip(T.channel_id, T.message_id), T.norm))
    # документная частота слов
    df = Counter()
    for s in T.norm:
        df.update(set(s.split()))
    n_docs = len(T)
    rare = {w for w, c in df.items() if c / n_docs < RARE_DF}
    del T
    log(f"загружено {fmt(len(idx))} эмбеддингов, редких слов {fmt(len(rare))}, {time.time()-t0:.0f} с")

    # --- калибровка
    C = pd.read_parquet(LINKS / "копии_посты.parquet", columns=["kind", "src_id", "src_message_id", "dst_id", "dst_message_id"])
    pos = {}
    for i, (c, m) in enumerate(zip(idx.channel_id, idx.message_id)):
        pos[(c, m)] = i
    ex = C[C.kind == "дословно"]
    a = [pos.get((r.src_id, r.src_message_id)) for r in ex.itertuples()]
    b = [pos.get((r.dst_id, r.dst_message_id)) for r in ex.itertuples()]
    ab = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    ab = ab[:20000]
    cos_exact = np.einsum("ij,ij->i", E[[x for x, _ in ab]].astype(np.float32), E[[y for _, y in ab]].astype(np.float32))
    # случайные пары одного дня, разные каналы
    days = ts // 86400
    rnd = []
    uniq_days = np.unique(days)
    starts = np.searchsorted(days, uniq_days)
    ends = np.searchsorted(days, uniq_days, side="right")
    for _ in range(60000):
        d = RNG.randint(len(uniq_days))
        s, e = starts[d], ends[d]
        if e - s < 2:
            continue
        i, j = RNG.randint(s, e, 2)
        if ch[i] != ch[j]:
            rnd.append((i, j))
    cos_rnd = np.einsum("ij,ij->i", E[[x for x, _ in rnd]].astype(np.float32), E[[y for _, y in rnd]].astype(np.float32))
    thr = float(np.quantile(cos_rnd, 0.999))
    thr = max(thr, 0.80)
    log(f"калибровка: дословные пары медиана {np.median(cos_exact):.3f}, 5-й проц. {np.quantile(cos_exact, .05):.3f}; случайные 99-й {np.quantile(cos_rnd, .99):.3f}, 99,9-й {np.quantile(cos_rnd, .999):.3f}; порог {thr:.3f}")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(cos_rnd, bins=80, alpha=.6, density=True, label="случайные пары одного дня")
    ax.hist(cos_exact, bins=80, alpha=.6, density=True, label="дословные копии")
    ax.axvline(thr, color="k", ls="--", label=f"порог {thr:.2f}")
    ax.set_xlabel("косинусная близость эмбеддингов")
    ax.set_ylabel("плотность")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "09_калибровка_порога.png", dpi=150)
    register(SCRIPT, "рисунок", FIG / "09_калибровка_порога.png", "распределение косинусной близости: случайные пары против дословных копий, порог")
    register(SCRIPT, "число", LINKS / "смысловые_посты.parquet", "порог косинусной близости", thr)
    register(SCRIPT, "число", LINKS / "смысловые_посты.parquet", "99,9-й процентиль близости случайных пар одного дня", float(np.quantile(cos_rnd, 0.999)))
    register(SCRIPT, "число", LINKS / "смысловые_посты.parquet", "медиана близости у дословных копий", float(np.median(cos_exact)))
    register(SCRIPT, "число", LINKS / "смысловые_посты.parquet", "доля дословных копий выше порога, %", float((cos_exact >= thr).mean() * 100))

    # --- поиск пар по дням
    known = set(zip(C.src_id, C.src_message_id, C.dst_id, C.dst_message_id))
    out = []
    n_cand = n_rare_fail = 0
    W = WINDOW_H * 3600
    for k, d in enumerate(uniq_days):
        s, e = starts[k], ends[k]
        e2 = np.searchsorted(ts, ts[e - 1] + W, side="right")
        A = E[s:e].astype(np.float32)
        B = E[s:e2].astype(np.float32)
        S = A @ B.T
        ii, jj = np.where(S >= thr)
        for i, j in zip(ii, jj):
            gi, gj = s + i, s + j
            if gj <= gi or ch[gi] == ch[gj]:
                continue
            if ts[gj] - ts[gi] > W:
                continue
            n_cand += 1
            ka, kb = (ch[gi], idx.message_id.iat[gi]), (ch[gj], idx.message_id.iat[gj])
            if kb in fwd_set:
                continue
            if (ka[0], ka[1], kb[0], kb[1]) in known:
                continue
            wa = set(norm.get(ka, "").split()) & rare
            wb = set(norm.get(kb, "").split()) & rare
            shared = wa & wb
            if len(shared) < MIN_RARE_SHARED:
                n_rare_fail += 1
                continue
            out.append((ka[0], ka[1], kb[0], kb[1], ts[gi], ts[gj], float(S[i, j]), len(shared), views.get(kb)))
        if k % 50 == 0:
            log(f"  день {k}/{len(uniq_days)}: пар {fmt(len(out))}, кандидатов {fmt(n_cand)}, отсеяно по редким словам {fmt(n_rare_fail)}, {time.time()-t0:.0f} с")
    P = pd.DataFrame(out, columns=["src_id", "src_message_id", "dst_id", "dst_message_id", "src_ts", "dst_ts", "cosine", "n_rare_shared", "views"])
    P["src_time"] = pd.to_datetime(P.src_ts, unit="s", utc=True)
    P["dst_time"] = pd.to_datetime(P.dst_ts, unit="s", utc=True)
    P["lag_hours"] = (P.dst_ts - P.src_ts) / 3600
    full = pq.read_table(FULL, columns=["channel_id", "message_id", "channel_name", "bert_topic_any", "bert_topic_labels"]).to_pandas()
    core = dict(zip(full.channel_id, full.channel_name))
    core[1059815658] = "Лентач (@lentachold)"
    core[1060302681] = "Лентач (@oldlentach)"
    lab = full.set_index(["channel_id", "message_id"])[["bert_topic_any", "bert_topic_labels"]]
    P["src_name"] = P.src_id.map(core)
    P["dst_name"] = P.dst_id.map(core)
    for side in ("src", "dst"):
        key = list(zip(P[f"{side}_id"], P[f"{side}_message_id"]))
        P[f"{side}_cbr_topic"] = lab.bert_topic_any.reindex(key).values
        P[f"{side}_cbr_labels"] = lab.bert_topic_labels.reindex(key).values
    P["quarter"] = P.dst_time.dt.year.astype(str) + "Q" + P.dst_time.dt.quarter.astype(str)
    P = P.drop(columns=["src_ts", "dst_ts"])
    P.to_parquet(LINKS / "смысловые_посты.parquet", index=False)
    P.to_csv(LINKS / "смысловые_посты.csv", index=False)
    g = P.groupby(["src_id", "src_name", "dst_id", "dst_name"])
    edges = g.agg(n=("dst_message_id", "size"), cosine_median=("cosine", "median"), views_sum=("views", "sum"), views_median=("views", "median"),
                  lag_median_h=("lag_hours", "median"), share_dst_cbr=("dst_cbr_topic", "mean"), n_quarters=("quarter", "nunique")).reset_index()
    q = P.groupby(["src_id", "dst_id", "quarter"]).size().unstack(fill_value=0)
    q.columns = ["n_" + c for c in q.columns]
    edges = edges.merge(q.reset_index(), on=["src_id", "dst_id"], how="left").sort_values("n", ascending=False)
    edges.to_csv(LINKS / "смысловые_рёбра.csv", index=False)
    register(SCRIPT, "файл", LINKS / "смысловые_посты.parquet", "пары смыслово близких постов разных каналов (не дословные), ранний → поздний")
    register(SCRIPT, "файл", LINKS / "смысловые_рёбра.csv", "рёбра по смысловой близости")
    register(SCRIPT, "число", LINKS / "смысловые_посты.parquet", "смысловых пар", int(len(P)))
    register(SCRIPT, "число", LINKS / "смысловые_посты.parquet", "кандидатов выше порога до отсева", int(n_cand))
    register(SCRIPT, "число", LINKS / "смысловые_посты.parquet", "отсеяно как шаблонные (меньше 2 общих редких слов)", int(n_rare_fail))
    register(SCRIPT, "число", LINKS / "смысловые_рёбра.csv", "рёбер", int(len(edges)))
    register(SCRIPT, "число", LINKS / "смысловые_посты.parquet", "медианное запаздывание, часов", float(P.lag_hours.median()) if len(P) else None)
    log(f"готово: пар {fmt(len(P))}, рёбер {fmt(len(edges))}, {time.time()-t0:.0f} с")


if __name__ == "__main__":
    main()
