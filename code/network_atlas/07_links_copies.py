"""Шаг 7. Таблица связей «дословное и близкое копирование текста».

Дословная копия: одинаковый нормализованный текст (скрипт 04) у постов разных каналов,
не короче 12 слов, разрыв во времени не больше 7 суток. Пост с заголовком пересылки
копией не считается (это пересылка). Направление: от более раннего к более позднему.

Близкая копия: совпадение по Жаккару на словесных триграммах не ниже 0,5 при длине
не короче 20 слов, найденное через MinHash LSH (128 перестановок), разрыв не больше 7 суток,
и пара не является дословной.

Отсев общего источника: если один и тот же текст появился у трёх и более каналов, и первые
два появления разделяют меньше 2 минут, помечаем кластер как «общий источник» (рассылка,
пресс-релиз, синхронная публикация), ребро сохраняется с флагом, но в основном графе
такие пары взвешиваются отдельно.

Выход:
  результаты/связи/копии_посты.parquet — пары (ранний пост, поздний пост) с типом и метаданными
  результаты/связи/копии_рёбра.csv — агрегат по парам каналов (ранний → поздний)
  результаты/связи/копии_кластеры.csv — кластеры одинаковых текстов: размер, первый канал, разброс
"""
from __future__ import annotations

import time
from collections import defaultdict

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from datasketch import MinHash, MinHashLSH

from common import FULL, LINKS, TMP, fmt, log, register, reset_registry_for

SCRIPT = "07_links_copies.py"
MIN_WORDS_EXACT = 12
MIN_WORDS_NEAR = 20
MAX_LAG_DAYS = 7
JACCARD = 0.5
NPERM = 128


def shingles(words, k=3):
    return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}


def main():
    reset_registry_for(SCRIPT)
    t0 = time.time()
    T = pd.read_parquet(TMP / "тексты_норм.parquet")
    F = pd.read_parquet(TMP / "поля_сырья.parquet", columns=["channel_id", "message_id", "fwd"])
    T = T.merge(F, on=["channel_id", "message_id"], how="left")
    full = pq.read_table(FULL, columns=["channel_id", "message_id", "channel_name", "bert_topic_any", "bert_topic_labels"]).to_pandas()
    core = dict(zip(full.channel_id, full.channel_name))
    core[1059815658] = "Лентач (@lentachold)"
    core[1060302681] = "Лентач (@oldlentach)"
    lab = full.set_index(["channel_id", "message_id"])[["bert_topic_any", "bert_topic_labels"]]
    T["dt"] = pd.to_datetime(T.post_date, utc=True)
    T["ts"] = T.dt.astype("int64") // 10 ** 9

    # ---------- дословные
    E = T[(T.n_words >= MIN_WORDS_EXACT) & T.norm_hash.notna()]
    grp = E.groupby("norm_hash")
    multi = grp.channel_id.nunique()
    multi = set(multi[multi >= 2].index)
    E = E[E.norm_hash.isin(multi)].sort_values(["norm_hash", "ts"])
    pairs = []
    clusters = []
    for h, g in E.groupby("norm_hash", sort=False):
        g = g.sort_values("ts")
        rows = list(g.itertuples(index=False))
        chans = [r.channel_id for r in rows]
        first = rows[0]
        # общий источник: три и более каналов, первые два появления ближе 2 минут
        common_src = len(set(chans)) >= 3 and (rows[1].ts - rows[0].ts) < 120
        clusters.append(dict(norm_hash=h, n_posts=len(rows), n_channels=len(set(chans)), first_channel=core[first.channel_id],
                             first_time=first.dt, spread_hours=(rows[-1].ts - rows[0].ts) / 3600, n_words=first.n_words, common_source=common_src,
                             first_is_forward=bool(first.fwd), sample=first.norm[:160]))
        # пары: каждый более поздний пост другого канала — с первым появлением (ближайший предшественник другого канала)
        for j in range(1, len(rows)):
            rj = rows[j]
            if rj.fwd:
                continue  # это пересылка, а не копия
            # предшественник: последний более ранний пост другого канала
            pred = None
            for i in range(j - 1, -1, -1):
                if rows[i].channel_id != rj.channel_id:
                    pred = rows[i]
                    break
            if pred is None:
                continue
            lag = (rj.ts - pred.ts) / 3600
            if lag > MAX_LAG_DAYS * 24:
                continue
            pairs.append(dict(kind="дословно", src_id=pred.channel_id, src_message_id=pred.message_id, src_time=pred.dt,
                              dst_id=rj.channel_id, dst_message_id=rj.message_id, dst_time=rj.dt, lag_hours=lag, views=rj.views,
                              n_words=rj.n_words, jaccard=1.0, cluster=h, cluster_size=len(rows), common_source=common_src,
                              first_in_cluster=(pred.message_id == first.message_id and pred.channel_id == first.channel_id)))
    P = pd.DataFrame(pairs)
    C = pd.DataFrame(clusters)
    log(f"дословные: кластеров {fmt(len(C))}, пар {fmt(len(P))}, {time.time()-t0:.0f} с")

    # ---------- близкие (MinHash LSH по окнам в 7 суток с перекрытием)
    N = T[(T.n_words >= MIN_WORDS_NEAR) & (~T.fwd.fillna(False).astype(bool))].copy()
    N = N.sort_values("ts").reset_index(drop=True)
    exact_keys = set(zip(P.src_id, P.src_message_id, P.dst_id, P.dst_message_id)) if len(P) else set()
    near = []
    day = 86400
    t_start = int(N.ts.min())
    t_end = int(N.ts.max())
    step = 7 * day
    seen_pairs = set()
    win_i = 0
    for w0 in range(t_start, t_end + 1, step):
        w1 = w0 + 2 * step  # окно 14 суток, шаг 7 — любая пара с разрывом ≤ 7 суток попадёт в одно окно
        W = N[(N.ts >= w0) & (N.ts < w1)]
        if len(W) < 2:
            continue
        lsh = MinHashLSH(threshold=JACCARD, num_perm=NPERM)
        mhs = {}
        recs = list(W.itertuples(index=False))
        for k, r in enumerate(recs):
            m = MinHash(num_perm=NPERM)
            for s in shingles(r.norm.split()):
                m.update(s.encode())
            mhs[k] = m
            lsh.insert(str(k), m)
        for k, r in enumerate(recs):
            for key in lsh.query(mhs[k]):
                j = int(key)
                if j <= k:
                    continue
                rj = recs[j]
                if rj.channel_id == r.channel_id:
                    continue
                a, b = (r, rj) if r.ts <= rj.ts else (rj, r)
                lag = (b.ts - a.ts) / 3600
                if lag > MAX_LAG_DAYS * 24:
                    continue
                pk = (a.channel_id, a.message_id, b.channel_id, b.message_id)
                if pk in seen_pairs or pk in exact_keys or a.norm_hash == b.norm_hash:
                    continue
                jac = mhs[k].jaccard(mhs[j])
                if jac < JACCARD:
                    continue
                seen_pairs.add(pk)
                near.append(dict(kind="близко", src_id=a.channel_id, src_message_id=a.message_id, src_time=a.dt,
                                 dst_id=b.channel_id, dst_message_id=b.message_id, dst_time=b.dt, lag_hours=lag, views=b.views,
                                 n_words=b.n_words, jaccard=float(jac), cluster=None, cluster_size=None, common_source=False, first_in_cluster=None))
        win_i += 1
        if win_i % 10 == 0:
            log(f"  окно {win_i}: {fmt(len(W))} постов, близких пар всего {fmt(len(near))}, {time.time()-t0:.0f} с")
    Q = pd.DataFrame(near)
    log(f"близкие: пар {fmt(len(Q))}, {time.time()-t0:.0f} с")
    A = pd.concat([P, Q], ignore_index=True)
    A["src_name"] = A.src_id.map(core)
    A["dst_name"] = A.dst_id.map(core)
    for side in ("src", "dst"):
        key = list(zip(A[f"{side}_id"], A[f"{side}_message_id"]))
        A[f"{side}_cbr_topic"] = lab.bert_topic_any.reindex(key).values
        A[f"{side}_cbr_labels"] = lab.bert_topic_labels.reindex(key).values
    A["quarter"] = pd.to_datetime(A.dst_time, utc=True).dt.year.astype(str) + "Q" + pd.to_datetime(A.dst_time, utc=True).dt.quarter.astype(str)
    A.to_parquet(LINKS / "копии_посты.parquet", index=False)
    A.drop(columns=["cluster"]).to_csv(LINKS / "копии_посты.csv", index=False)
    C.to_csv(LINKS / "копии_кластеры.csv", index=False)
    g = A.groupby(["src_id", "src_name", "dst_id", "dst_name"])
    edges = g.agg(n=("dst_message_id", "size"), n_exact=("kind", lambda s: int((s == "дословно").sum())), n_near=("kind", lambda s: int((s == "близко").sum())),
                  n_common_source=("common_source", "sum"), views_sum=("views", "sum"), views_median=("views", "median"), lag_median_h=("lag_hours", "median"),
                  share_dst_cbr=("dst_cbr_topic", "mean"), n_quarters=("quarter", "nunique")).reset_index()
    q = A.groupby(["src_id", "dst_id", "quarter"]).size().unstack(fill_value=0)
    q.columns = ["n_" + c for c in q.columns]
    edges = edges.merge(q.reset_index(), on=["src_id", "dst_id"], how="left").sort_values("n", ascending=False)
    edges.to_csv(LINKS / "копии_рёбра.csv", index=False)
    register(SCRIPT, "файл", LINKS / "копии_посты.parquet", "пары постов разных каналов с дословно или близко совпадающим текстом")
    register(SCRIPT, "файл", LINKS / "копии_рёбра.csv", "рёбра «ранний канал → поздний канал» по копиям")
    register(SCRIPT, "файл", LINKS / "копии_кластеры.csv", "кластеры одинаковых текстов")
    register(SCRIPT, "число", LINKS / "копии_посты.parquet", "дословных пар", int(len(P)))
    register(SCRIPT, "число", LINKS / "копии_посты.parquet", "близких пар (Жаккар ≥ 0,5, не дословных)", int(len(Q)))
    register(SCRIPT, "число", LINKS / "копии_кластеры.csv", "кластеров одинаковых текстов в 2+ каналах (12+ слов)", int(len(C)))
    register(SCRIPT, "число", LINKS / "копии_кластеры.csv", "кластеров с признаком общего источника", int(C.common_source.sum()))
    register(SCRIPT, "число", LINKS / "копии_рёбра.csv", "рёбер", int(len(edges)))
    register(SCRIPT, "число", LINKS / "копии_посты.parquet", "медианное запаздывание дословной копии, часов", float(P.lag_hours.median()) if len(P) else None)
    log("готово", time.time() - t0)


if __name__ == "__main__":
    main()
