"""Шаг 1. Справочник каналов: идентификатор ↔ username ↔ имя ↔ категория ↔ подписчики.

Собирается из всех списков в данных (без внешних запросов):
  - ПОЛНЫЙ.parquet — 95 каналов корпуса (channel_id, channel_name, source_file = username.json);
  - tg-channels (1).xlsx — 1 477 каналов широкого контура: id, username (в колонке channel_name), категория, подписчики;
  - channel_subscribers.csv, 100subs.xlsx — подписчики (май 2026) и имена;
  - широкий корпус — 1 093 канала: id, имя, source_file (username.json);
  - экспорт 582 каналов (Telegram Desktop) — имя файла = username, внутри id и имя;
  - ручные экспорты 16 каналов — id и имя;
  - статус загрузки — id, имя, ссылка TGStat, категория.

Выход: результаты/промежуточные/справочник_каналов.parquet (+ csv) и флаг «в сотне».
"""
from __future__ import annotations

import glob
import json
import os
import re

import pandas as pd
import pyarrow.parquet as pq

from common import DATA, EXT, FULL, LISTS, MANUAL, TMP, WIDE, fmt, log, register, reset_registry_for

SCRIPT = "01_channel_directory.py"
OUT = TMP / "справочник_каналов.parquet"


def username_from_link(s):
    if not isinstance(s, str):
        return None
    m = re.search(r"@([A-Za-z0-9_]+)", s)
    return m.group(1) if m else None


def main():
    reset_registry_for(SCRIPT)
    rows = []  # (channel_id, username, name, category, subscribers, source, priority)

    # 1. Сотня
    full = pq.read_table(FULL, columns=["channel_id", "channel_name", "source_file"]).to_pandas().drop_duplicates()
    for r in full.itertuples():
        rows.append(dict(channel_id=int(r.channel_id), username=r.source_file.replace(".json", ""), name=r.channel_name,
                         category=None, subscribers=None, source="корпус_100", prio=0))
    core_ids = set(full.channel_id)

    # 2. Список 1 477 каналов TGStat с подписчиками
    x = pd.read_excel(LISTS / "tg-channels (1).xlsx", sheet_name="Общий")
    for r in x.itertuples():
        u = username_from_link(r.link) or (r.channel_name if isinstance(r.channel_name, str) else None)
        rows.append(dict(channel_id=int(r.channel_id), username=u, name=None, category=r.type,
                         subscribers=r.subscribers if pd.notna(r.subscribers) else None, source="tg-channels(1).xlsx", prio=3))

    # 3. Подписчики 1 158 каналов (май 2026) и топ-100
    cs = pd.read_csv(LISTS / "channel_subscribers.csv")
    for r in cs.itertuples():
        if pd.isna(r.channel_id):
            continue
        rows.append(dict(channel_id=int(r.channel_id), username=str(r.channel_username).lstrip("@"), name=r.channel_name,
                         category=None, subscribers=r.subscriber_count if pd.notna(r.subscriber_count) else None,
                         source="channel_subscribers.csv", prio=2))
    top = pd.read_excel(LISTS / "100subs.xlsx", sheet_name="ТОП 100", header=1)
    for r in top.itertuples():
        if pd.isna(r.channel_id):
            # channel_1036240821: no id in the TGStat sheet, but a username and subscribers
            u = str(r.channel_username).lstrip("@")
            m = full[full.source_file == u + ".json"]
            cid = int(m.channel_id.iloc[0]) if len(m) else None
        else:
            cid = int(r.channel_id)
            u = str(r.channel_username).lstrip("@")
        if cid is None:
            continue
        rows.append(dict(channel_id=cid, username=u, name=r.channel_name if isinstance(r.channel_name, str) else None,
                         category=None, subscribers=r.subscriber_count if pd.notna(r.subscriber_count) else None,
                         source="100subs.xlsx", prio=1))

    # 4. Статус загрузки (id, имя, ссылка, категория)
    st = pd.read_csv(LISTS / "статус_загрузки_май" / "channels_with_download_status.csv")
    for r in st.itertuples():
        rows.append(dict(channel_id=int(r.channel_id), username=username_from_link(r.link), name=r.channel_name,
                         category=r.type, subscribers=None, source="channels_with_download_status.csv", prio=4))

    # 5. Широкий корпус
    w = pq.read_table(WIDE, columns=["channel_id", "channel_name", "source_file"]).to_pandas().drop_duplicates()
    for r in w.itertuples():
        rows.append(dict(channel_id=int(r.channel_id), username=str(r.source_file).replace(".json", ""), name=r.channel_name,
                         category=None, subscribers=None, source="широкий_корпус", prio=5))

    # 6. Экспорт 582 каналов: имя файла = username; внутри id/name (читаем только начало файла)
    n582 = 0
    for f in sorted(glob.glob(str(DATA / "выгрузка_582_каналов_json" / "json_по_каналам" / "*.json"))):
        u = os.path.basename(f)[:-5]
        try:
            with open(f, "r", encoding="utf-8") as fh:
                head = fh.read(4000)
        except Exception:
            continue
        mid = re.search(r'"id"\s*:\s*(\d+)', head)
        mname = re.search(r'"name"\s*:\s*"((?:[^"\\]|\\.)*)"', head)
        if mid:
            rows.append(dict(channel_id=int(mid.group(1)), username=u, name=json.loads('"' + mname.group(1) + '"') if mname else None,
                             category=None, subscribers=None, source="выгрузка_582", prio=6))
            n582 += 1

    # 7. Ручные экспорты
    nman = 0
    for f in sorted(glob.glob(str(MANUAL / "*" / "result.json"))):
        with open(f, "r", encoding="utf-8") as fh:
            head = fh.read(2000)
        mid = re.search(r'"id"\s*:\s*(\d+)', head)
        mname = re.search(r'"name"\s*:\s*"((?:[^"\\]|\\.)*)"', head)
        if mid:
            rows.append(dict(channel_id=int(mid.group(1)), username=None, name=json.loads('"' + mname.group(1) + '"') if mname else None,
                             category=None, subscribers=None, source="ручные_экспорты", prio=7))
            nman += 1

    # 8. Открытый датасет Kyrychenko (2025), Zenodo 16949193: 66 260 каналов с id, username, названием, датой создания
    kpath = EXT / "zenodo_kyrychenko_2025" / "channels.csv"
    nk = 0
    if kpath.exists():
        k = pd.read_csv(kpath, low_memory=False)
        for r in k.itertuples():
            if pd.isna(r.id):
                continue
            rows.append(dict(channel_id=int(r.id), username=r.username if isinstance(r.username, str) and r.username else None,
                             name=r.title if isinstance(r.title, str) else None, category=None,
                             subscribers=None, source="zenodo_kyrychenko", prio=8))
            nk += 1
    df = pd.DataFrame(rows)
    df["username"] = df.username.where(df.username.notna() & (df.username.astype(str).str.len() > 0), None)
    df = df.sort_values(["channel_id", "prio"])

    def first_valid(s):
        s = s.dropna()
        return s.iloc[0] if len(s) else None

    ref = df.groupby("channel_id").agg(
        username=("username", first_valid),
        name=("name", first_valid),
        category=("category", first_valid),
        subscribers=("subscribers", first_valid),
        sources=("source", lambda s: ";".join(sorted(set(s)))),
    ).reset_index()
    ref["in_core"] = ref.channel_id.isin(core_ids)
    # все известные username для id (могут отличаться регистром или меняться)
    alt = df.dropna(subset=["username"]).groupby("channel_id").username.agg(lambda s: ";".join(sorted(set(x.lower() for x in s))))
    ref["usernames_all"] = ref.channel_id.map(alt)
    ref.to_parquet(OUT, index=False)
    ref.to_csv(TMP / "справочник_каналов.csv", index=False)
    register(SCRIPT, "файл", OUT, "справочник каналов: id, username, имя, категория, подписчики, источники")
    register(SCRIPT, "число", OUT, "каналов в справочнике", int(len(ref)))
    register(SCRIPT, "число", OUT, "каналов с известным username", int(ref.username.notna().sum()))
    register(SCRIPT, "число", OUT, "каналов из экспорта 582 с id", n582)
    register(SCRIPT, "число", OUT, "каналов из открытого датасета Kyrychenko (Zenodo)", nk)
    # дата создания и чат обсуждения из датасета Kyrychenko
    if kpath.exists():
        kk = k.drop_duplicates("id").set_index("id")
        ref["created_date_kyrychenko"] = ref.channel_id.map(kk["date"])
        ref["linked_chat_id_kyrychenko"] = ref.channel_id.map(kk["linked_chat_id"])
        ref["subscribers_kyrychenko"] = ref.channel_id.map(kk["participants_count"])
        ref.to_parquet(OUT, index=False)
        ref.to_csv(TMP / "справочник_каналов.csv", index=False)
    log(f"справочник: {fmt(len(ref))} каналов, с username {fmt(ref.username.notna().sum())}, с категорией {fmt(ref.category.notna().sum())}, с подписчиками {fmt(ref.subscribers.notna().sum())}; экспорт 582 дал {n582} id, ручные — {nman}")
    log("сотня без username:", ref[ref.in_core & ref.username.isna()].to_string())


if __name__ == "__main__":
    main()
