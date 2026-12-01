"""Шаг 5. Таблица связей «пересылка»: кто у кого берёт.

Из полей сырья берём все сообщения с заголовком пересылки от канала. Ребро: источник → получатель.
Имена источников: справочник проекта, затем восстановленные по виджету t.me, иначе «id …».
Для каждой пересылки сохраняем: получатель, его пост, источник, исходный пост, время исходного
поста и пересылки, запаздывание в часах, просмотры пересылки, попал ли исходный пост в наш корпус
(если источник в сотне), есть ли посылы ЦБ у исходного и у пересылки.

Выход:
  результаты/связи/пересылки_посты.parquet — по одной строке на пересылку (все 60 157)
  результаты/связи/пересылки_рёбра.csv — агрегат по парам (источник, получатель):
     число пересылок, сумма и медиана просмотров, медианное запаздывание, доля с посылами ЦБ,
     разбивка по кварталам
  результаты/связи/пересылки_источники.csv — сводка по источникам (всего пересылок в сотню, сколько получателей)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from common import EXT, FULL, LINKS, TAB, TMP, fmt, log, register, reset_registry_for

SCRIPT = "05_links_forwards.py"


def quarter(dt):
    return dt.dt.year.astype(str) + "Q" + dt.dt.quarter.astype(str)


def load_names():
    ref = pd.read_parquet(TMP / "справочник_каналов.parquet")
    names = {int(r.channel_id): (r.username, r.name) for r in ref.itertuples()}
    res_path = EXT / "tme_виджеты" / "источники_пересылок.csv"
    n_widget = 0
    if res_path.exists():
        w = pd.read_csv(res_path)
        for r in w[w.status == "ok"].itertuples():
            cid = int(r.fwd_from_id)
            if cid not in names or names[cid][0] is None:
                names[cid] = (r.resolved_username if isinstance(r.resolved_username, str) else None, r.resolved_name)
                n_widget += 1
    return ref, names, n_widget


def main():
    reset_registry_for(SCRIPT)
    f = pd.read_parquet(TMP / "поля_сырья.parquet", columns=["channel_id", "message_id", "source_file", "date", "views", "fwd", "fwd_from_type", "fwd_from_id", "fwd_channel_post", "fwd_date", "fwd_from_name"])
    full = pq.read_table(FULL, columns=["channel_id", "message_id", "channel_name", "bert_topic_any", "bert_topic_labels", "prefilter_pass"]).to_pandas()
    ref, names, n_widget = load_names()
    core = dict(zip(full.channel_id, full.channel_name))
    core[1059815658] = "Лентач (@lentachold)"
    core[1060302681] = "Лентач (@oldlentach)"
    fw = f[f.fwd & (f.fwd_from_type == "channel")].copy()
    fw["src_id"] = fw.fwd_from_id.astype("int64")
    fw["dst_id"] = fw.channel_id
    fw["dst_name"] = fw.dst_id.map(core)
    fw["src_in_core"] = fw.src_id.isin(core.keys())
    fw["src_username"] = fw.src_id.map(lambda i: names.get(i, (None, None))[0])
    fw["src_name"] = fw.src_id.map(lambda i: core.get(i) or names.get(i, (None, None))[1] or (("@" + names[i][0]) if i in names and names[i][0] else f"id {i}"))
    fw["dst_time"] = pd.to_datetime(fw.date, utc=True)
    fw["src_time"] = pd.to_datetime(fw.fwd_date, utc=True)
    fw["lag_hours"] = (fw.dst_time - fw.src_time).dt.total_seconds() / 3600
    fw["quarter"] = quarter(fw.dst_time)
    # посылы у пересылки (сам пост-получатель размечен в корпусе)
    lab = full.set_index(["channel_id", "message_id"])
    fw = fw.merge(full[["channel_id", "message_id", "bert_topic_any", "bert_topic_labels", "prefilter_pass"]], on=["channel_id", "message_id"], how="left")
    fw = fw.rename(columns={"bert_topic_any": "dst_cbr_topic", "bert_topic_labels": "dst_cbr_labels", "prefilter_pass": "dst_prefilter"})
    # исходный пост, если источник в сотне
    src = full.rename(columns={"channel_id": "src_id", "message_id": "fwd_channel_post", "bert_topic_any": "src_cbr_topic", "bert_topic_labels": "src_cbr_labels", "prefilter_pass": "src_prefilter"})[["src_id", "fwd_channel_post", "src_cbr_topic", "src_cbr_labels", "src_prefilter"]]
    fw["fwd_channel_post"] = fw.fwd_channel_post.astype("Int64")
    src["fwd_channel_post"] = src.fwd_channel_post.astype("Int64")
    fw = fw.merge(src, on=["src_id", "fwd_channel_post"], how="left")
    fw["src_post_in_corpus"] = fw.src_cbr_topic.notna()
    fw["self_forward"] = fw.src_id == fw.dst_id  # канал пересылает собственный старый пост
    cols = ["self_forward", "src_id", "src_username", "src_name", "src_in_core", "dst_id", "dst_name", "source_file", "message_id", "fwd_channel_post", "src_time", "dst_time", "lag_hours", "views", "quarter", "dst_prefilter", "dst_cbr_topic", "dst_cbr_labels", "src_post_in_corpus", "src_prefilter", "src_cbr_topic", "src_cbr_labels", "fwd_from_name"]
    fw = fw[cols].rename(columns={"source_file": "dst_username_file", "message_id": "dst_message_id", "fwd_channel_post": "src_message_id"})
    fw["dst_username_file"] = fw.dst_username_file.str.replace(".json", "", regex=False)
    fw.to_parquet(LINKS / "пересылки_посты.parquet", index=False)
    fw.drop(columns=["fwd_from_name"]).to_csv(LINKS / "пересылки_посты.csv", index=False)
    # все дальнейшие числа — без самопересылок

    # рёбра (без самопересылок)
    n_self = int(fw.self_forward.sum())
    fw_all = fw
    fw = fw[~fw.self_forward]
    g = fw.groupby(["src_id", "src_username", "src_name", "src_in_core", "dst_id", "dst_name"], dropna=False)
    edges = g.agg(n=("dst_message_id", "size"), views_sum=("views", "sum"), views_median=("views", "median"),
                  lag_median_h=("lag_hours", "median"), lag_p10_h=("lag_hours", lambda s: s.quantile(.1)),
                  share_dst_cbr=("dst_cbr_topic", "mean"), n_dst_cbr=("dst_cbr_topic", "sum"),
                  first=("dst_time", "min"), last=("dst_time", "max"), n_quarters=("quarter", "nunique")).reset_index()
    q = fw.groupby(["src_id", "dst_id", "quarter"]).size().unstack(fill_value=0)
    q.columns = ["n_" + c for c in q.columns]
    edges = edges.merge(q.reset_index(), on=["src_id", "dst_id"], how="left")
    edges = edges.sort_values("n", ascending=False)
    edges.to_csv(LINKS / "пересылки_рёбра.csv", index=False)
    # сводка по источникам
    srcs = fw.groupby(["src_id", "src_username", "src_name", "src_in_core"], dropna=False).agg(
        n_forwards=("dst_message_id", "size"), n_receivers=("dst_id", "nunique"), views_sum=("views", "sum"),
        share_cbr=("dst_cbr_topic", "mean")).reset_index().sort_values("n_forwards", ascending=False)
    srcs["subscribers_may2026"] = srcs.src_id.map(dict(zip(ref.channel_id, ref.subscribers)))
    srcs["category"] = srcs.src_id.map(dict(zip(ref.channel_id, ref.category)))
    srcs.to_csv(LINKS / "пересылки_источники.csv", index=False)

    n_named = int(fw.src_name.str.startswith("id ").eq(False).sum())
    register(SCRIPT, "файл", LINKS / "пересылки_посты.parquet", "все пересылки из каналов в сотню, по одной строке на пересылку")
    register(SCRIPT, "файл", LINKS / "пересылки_рёбра.csv", "рёбра «источник → получатель» по пересылкам с весами и разбивкой по кварталам")
    register(SCRIPT, "файл", LINKS / "пересылки_источники.csv", "сводка по каналам-источникам пересылок")
    register(SCRIPT, "число", LINKS / "пересылки_посты.parquet", "пересылок от каналов (включая самопересылки)", int(len(fw_all)))
    register(SCRIPT, "число", LINKS / "пересылки_посты.parquet", "самопересылок (канал пересылает свой пост), исключены из рёбер", n_self)
    register(SCRIPT, "число", LINKS / "пересылки_посты.parquet", "пересылок из других каналов", int(len(fw)))
    register(SCRIPT, "число", LINKS / "пересылки_посты.parquet", "пересылок с именованным источником", n_named)
    register(SCRIPT, "число", LINKS / "пересылки_посты.parquet", "источников, имя которых восстановлено по виджету t.me", n_widget)
    register(SCRIPT, "число", LINKS / "пересылки_рёбра.csv", "рёбер всего", int(len(edges)))
    register(SCRIPT, "число", LINKS / "пересылки_рёбра.csv", "рёбер внутри сотни", int(edges.src_in_core.sum()))
    register(SCRIPT, "число", LINKS / "пересылки_рёбра.csv", "рёбер с 5 и более пересылками", int((edges.n >= 5).sum()))
    register(SCRIPT, "число", LINKS / "пересылки_посты.parquet", "медианное запаздывание пересылки, часов", float(fw.lag_hours.median()))
    register(SCRIPT, "число", LINKS / "пересылки_посты.parquet", "доля пересылок, сделанных в первый час, %", float((fw.lag_hours <= 1).mean() * 100))
    register(SCRIPT, "число", LINKS / "пересылки_посты.parquet", "пересылок исходных постов, попавших в корпус (источник в сотне, пост в окне)", int(fw.src_post_in_corpus.sum()))
    log(f"пересылок {fmt(len(fw))}, с именем источника {fmt(n_named)} (виджет дал {n_widget}), рёбер {fmt(len(edges))}, внутри сотни {fmt(edges.src_in_core.sum())}; медианное запаздывание {fw.lag_hours.median():.2f} ч")


if __name__ == "__main__":
    main()
