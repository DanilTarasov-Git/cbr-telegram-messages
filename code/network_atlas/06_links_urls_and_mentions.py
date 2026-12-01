"""Шаг 6. Таблица связей «ссылка и упоминание»: кто на кого ссылается.

Из полей сырья: все цели t.me (в разметке, в тексте, в кнопках) и упоминания @username.
Исключаем: самоссылки (подпись канала), приглашения t.me/+…, служебные пути (t.me/c/…),
ботов (username оканчивается на bot), ссылки в сообщениях с заголовком пересылки
(там ссылка чаще всего принадлежит исходному автору, а не пересылающему каналу — такие
ссылки сохраняем отдельно с флагом `in_forward`).
Ребро: адресат → ссылающийся (направление влияния, как у пересылок).
Различаем ссылку на пост (с номером) и на канал; упоминание @ — отдельный вид.

Выход:
  результаты/связи/ссылки_посты.parquet — по одной строке на ссылку/упоминание
  результаты/связи/ссылки_рёбра.csv — агрегат по парам (адресат, ссылающийся) с видами ссылок
  результаты/связи/ссылки_адресаты.csv — сводка по адресатам
"""
from __future__ import annotations

import json

import pandas as pd
import pyarrow.parquet as pq

from common import EXT, FULL, LINKS, TMP, fmt, log, register, reset_registry_for

SCRIPT = "06_links_urls_and_mentions.py"


def main():
    reset_registry_for(SCRIPT)
    f = pd.read_parquet(TMP / "поля_сырья.parquet", columns=["channel_id", "message_id", "source_file", "date", "views", "fwd", "fwd_from_id", "tme_links", "mentions", "button_tme_links", "webpage_url"])
    full = pq.read_table(FULL, columns=["channel_id", "message_id", "channel_name", "bert_topic_any", "bert_topic_labels"]).to_pandas()
    core = dict(zip(full.channel_id, full.channel_name))
    core[1059815658] = "Лентач (@lentachold)"
    core[1060302681] = "Лентач (@oldlentach)"
    ref = pd.read_parquet(TMP / "справочник_каналов.parquet")
    # username (нижний регистр) -> id, имя; учитываем все известные username
    u2id = {}
    for r in ref.itertuples():
        for u in str(r.usernames_all or "").split(";"):
            if u:
                u2id.setdefault(u.lower(), int(r.channel_id))
        if isinstance(r.username, str):
            u2id.setdefault(r.username.lower(), int(r.channel_id))
    res_path = EXT / "tme_виджеты" / "источники_пересылок.csv"
    widget_names = {}
    if res_path.exists():
        w = pd.read_csv(res_path)
        for r in w[(w.status == "ok") & w.resolved_username.notna()].itertuples():
            u2id.setdefault(str(r.resolved_username).lower(), int(r.fwd_from_id))
            widget_names[int(r.fwd_from_id)] = r.resolved_name
    id2name = {int(r.channel_id): (core.get(int(r.channel_id)) or r.name or ("@" + r.username if isinstance(r.username, str) else None)) for r in ref.itertuples()}
    id2name.update({k: v for k, v in widget_names.items() if k not in id2name})
    sf = f.drop_duplicates("channel_id")[["channel_id", "source_file"]]
    core_users = {str(s)[:-5].lower(): int(c) for c, s in zip(sf.channel_id, sf.source_file)}
    # все известные username каждого канала сотни (файл дампа, справочник, история TGStat) — для отсева самоссылок
    own_aliases = {int(c): {str(s)[:-5].lower()} for c, s in zip(sf.channel_id, sf.source_file)}
    for r in ref[ref.in_core].itertuples():
        for u in str(r.usernames_all or "").split(";"):
            if u:
                own_aliases[int(r.channel_id)].add(u.lower())
    attr_path = EXT / "каналы_внешние_атрибуты.csv"
    if attr_path.exists():
        at = pd.read_csv(attr_path)
        for r in at[at.in_core == True].itertuples():
            cid = int(r.channel_id)
            for u in str(r.history_usernames if isinstance(r.history_usernames, str) else "").split(";"):
                if u and u != "приватный" and cid in own_aliases:
                    own_aliases[cid].add(u.lower())
            if isinstance(r.tgstat_category, str) and r.tgstat_category.startswith("@") and cid in own_aliases:
                own_aliases[cid].add(r.tgstat_category[1:].lower())
    for cid, al in own_aliases.items():
        for u in al:
            core_users.setdefault(u, cid)

    rows = []
    sub = f[(f.tme_links.notna()) | (f.mentions.notna()) | (f.button_tme_links.notna())]
    n_self_alias = 0
    for r in sub.itertuples():
        own = r.source_file[:-5].lower()
        aliases = own_aliases.get(int(r.channel_id), {own})
        seen = set()
        if r.tme_links:
            for u, p, src in json.loads(r.tme_links):
                ul = u.lower()
                if ul in aliases or ul.startswith("/") or ul == "+invite" or ul.endswith("bot"):
                    n_self_alias += ul in aliases and ul != own
                    continue
                key = (ul, p)
                if key in seen:
                    continue
                seen.add(key)
                rows.append((r.channel_id, r.message_id, r.date, r.views, bool(r.fwd), ul, p, "пост" if p else "канал", src))
        if r.button_tme_links:
            for u, p in json.loads(r.button_tme_links):
                ul = u.lower()
                if ul in aliases or ul.startswith("/") or ul == "+invite" or ul.endswith("bot") or (ul, p) in seen:
                    continue
                seen.add((ul, p))
                rows.append((r.channel_id, r.message_id, r.date, r.views, bool(r.fwd), ul, p, "кнопка", "button"))
        if r.mentions:
            for u in json.loads(r.mentions):
                ul = u.lower()
                if ul in aliases or ul.endswith("bot") or len(ul) < 4 or (ul, None) in seen:
                    n_self_alias += ul in aliases and ul != own
                    continue
                seen.add((ul, None))
                rows.append((r.channel_id, r.message_id, r.date, r.views, bool(r.fwd), ul, None, "упоминание", "mention"))
    L = pd.DataFrame(rows, columns=["dst_id", "dst_message_id", "dst_time", "views", "in_forward", "target_username", "target_post", "kind", "where"])
    L["dst_name"] = L.dst_id.map(core)
    L["src_id"] = L.target_username.map(u2id).astype("Int64")
    L["src_in_core"] = L.target_username.isin(core_users.keys())
    L.loc[L.src_in_core, "src_id"] = L.loc[L.src_in_core, "target_username"].map(core_users)
    L["src_name"] = L.src_id.map(lambda i: id2name.get(int(i)) if pd.notna(i) else None)
    L["src_name"] = L.src_name.fillna("@" + L.target_username)
    L["dst_time"] = pd.to_datetime(L.dst_time, utc=True)
    L["quarter"] = L.dst_time.dt.year.astype(str) + "Q" + L.dst_time.dt.quarter.astype(str)
    L = L.merge(full[["channel_id", "message_id", "bert_topic_any", "bert_topic_labels"]].rename(columns={"channel_id": "dst_id", "message_id": "dst_message_id", "bert_topic_any": "dst_cbr_topic", "bert_topic_labels": "dst_cbr_labels"}), on=["dst_id", "dst_message_id"], how="left")
    # исходный пост (если ссылка на пост канала сотни)
    L["target_post"] = pd.to_numeric(L.target_post, errors="coerce").astype("Int64")
    src = full.rename(columns={"channel_id": "src_id", "message_id": "target_post", "bert_topic_any": "src_cbr_topic", "bert_topic_labels": "src_cbr_labels"})[["src_id", "target_post", "src_cbr_topic", "src_cbr_labels"]]
    src["src_id"] = src.src_id.astype("Int64")
    src["target_post"] = src.target_post.astype("Int64")
    L = L.merge(src, on=["src_id", "target_post"], how="left")
    L["src_post_in_corpus"] = L.src_cbr_topic.notna()
    L.to_parquet(LINKS / "ссылки_посты.parquet", index=False)
    L.to_csv(LINKS / "ссылки_посты.csv", index=False)

    Lc = L[~L.in_forward]  # ссылки в собственных постах
    g = Lc.groupby(["target_username", "src_id", "src_name", "src_in_core", "dst_id", "dst_name"], dropna=False)
    edges = g.agg(n=("dst_message_id", "size"), n_posts=("dst_message_id", "nunique"), views_sum=("views", "sum"), views_median=("views", "median"),
                  n_post_links=("kind", lambda s: int((s == "пост").sum())), n_channel_links=("kind", lambda s: int((s == "канал").sum())),
                  n_mentions=("kind", lambda s: int((s == "упоминание").sum())), share_dst_cbr=("dst_cbr_topic", "mean"),
                  n_quarters=("quarter", "nunique"), first=("dst_time", "min"), last=("dst_time", "max")).reset_index()
    q = Lc.groupby(["target_username", "dst_id", "quarter"]).size().unstack(fill_value=0)
    q.columns = ["n_" + c for c in q.columns]
    edges = edges.merge(q.reset_index(), on=["target_username", "dst_id"], how="left").sort_values("n", ascending=False)
    edges.to_csv(LINKS / "ссылки_рёбра.csv", index=False)
    tg = Lc.groupby(["target_username", "src_id", "src_name", "src_in_core"], dropna=False).agg(n=("dst_message_id", "size"), n_linkers=("dst_id", "nunique"), views_sum=("views", "sum"), share_cbr=("dst_cbr_topic", "mean")).reset_index().sort_values("n", ascending=False)
    tg["subscribers_may2026"] = tg.src_id.map(dict(zip(ref.channel_id, ref.subscribers)))
    tg["category"] = tg.src_id.map(dict(zip(ref.channel_id, ref.category)))
    tg.to_csv(LINKS / "ссылки_адресаты.csv", index=False)

    register(SCRIPT, "файл", LINKS / "ссылки_посты.parquet", "все ссылки t.me и упоминания @ на другие каналы, по одной строке на ссылку")
    register(SCRIPT, "файл", LINKS / "ссылки_рёбра.csv", "рёбра «адресат → ссылающийся» (без ссылок внутри пересланных сообщений)")
    register(SCRIPT, "файл", LINKS / "ссылки_адресаты.csv", "сводка по адресатам ссылок")
    register(SCRIPT, "число", LINKS / "ссылки_посты.parquet", "ссылок и упоминаний на другие каналы всего", int(len(L)))
    register(SCRIPT, "число", LINKS / "ссылки_посты.parquet", "отсеяно самоссылок по прежним или текущим username канала (не совпадающим с именем файла)", int(n_self_alias))
    register(SCRIPT, "число", LINKS / "ссылки_посты.parquet", "из них внутри пересланных сообщений", int(L.in_forward.sum()))
    register(SCRIPT, "число", LINKS / "ссылки_посты.parquet", "ссылок в собственных постах", int(len(Lc)))
    register(SCRIPT, "число", LINKS / "ссылки_посты.parquet", "ссылок в собственных постах на каналы сотни", int(Lc.src_in_core.sum()))
    register(SCRIPT, "число", LINKS / "ссылки_посты.parquet", "ссылок на конкретный пост (в собственных постах)", int((Lc.kind == "пост").sum()))
    register(SCRIPT, "число", LINKS / "ссылки_посты.parquet", "упоминаний @ (в собственных постах)", int((Lc.kind == "упоминание").sum()))
    register(SCRIPT, "число", LINKS / "ссылки_рёбра.csv", "рёбер всего", int(len(edges)))
    register(SCRIPT, "число", LINKS / "ссылки_рёбра.csv", "рёбер внутри сотни", int(edges.src_in_core.sum()))
    register(SCRIPT, "число", LINKS / "ссылки_рёбра.csv", "уникальных адресатов", int(edges.target_username.nunique()))
    register(SCRIPT, "число", LINKS / "ссылки_посты.parquet", "ссылок, у которых канал-адресат известен (справочник или виджет)", int(Lc.src_id.notna().sum()))
    log(f"ссылок/упоминаний {fmt(len(L))}, в собственных постах {fmt(len(Lc))}, на сотню {fmt(Lc.src_in_core.sum())}, рёбер {fmt(len(edges))}, внутри сотни {fmt(edges.src_in_core.sum())}")


if __name__ == "__main__":
    main()
