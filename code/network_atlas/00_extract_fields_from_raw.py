"""Шаг 0. Потоковое извлечение полей связей из сырого дампа Telethon.

Вход: данные/корпус_100_каналов/extracted_messages_raw.parquet (936 208 строк, JSON в поле raw).
Читаем по группам строк (одна группа = один канал), ничего не грузим целиком.

Выход: результаты/промежуточные/поля_сырья.parquet — по одной строке на сообщение:
  ключи (channel_id, message_id, source_file), дата, заголовок пересылки
  (канал-источник, номер исходного поста, дата исходного поста, имя скрытого автора,
  сохранённый источник), ответ (на какое сообщение, в каком канале, верхнее сообщение треда),
  ссылки из entities и из текста (t.me, telegram.me, tg://resolve), упоминания @username,
  внешние ссылки (домены), превью веб-страницы, просмотры, число пересылок, комментарии,
  альбом, дата правки, автор поста, длина текста.
"""
from __future__ import annotations

import json
import re
import time
from urllib.parse import urlparse

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from common import (MENTION_RE, RAW, TG_RESOLVE_RE, TME_RE, TMP, log, register,
                    reset_registry_for)

SCRIPT = "00_extract_fields_from_raw.py"
OUT = TMP / "поля_сырья.parquet"

URL_RE = re.compile(r"https?://[^\s<>\"'()\[\]{}]+", re.I)
NOT_USERS = {"s", "c", "joinchat", "addstickers", "share", "proxy", "iv", "login", "socks", "bg", "addtheme", "setlanguage", "confirmphone", "invoice", "addemoji", "boost", "giftcode", "contact", "m"}


SCHEMA = pa.schema([
    ("channel_id", pa.int64()), ("message_id", pa.int64()), ("source_file", pa.string()),
    ("date", pa.string()), ("edit_date", pa.string()), ("post_author", pa.string()),
    ("grouped_id", pa.int64()), ("views", pa.int64()), ("forwards", pa.int64()),
    ("text_len", pa.int64()), ("has_media", pa.bool_()), ("media_type", pa.string()),
    ("noforwards", pa.bool_()), ("restriction", pa.bool_()),
    ("fwd", pa.bool_()), ("fwd_from_type", pa.string()), ("fwd_from_id", pa.int64()),
    ("fwd_from_name", pa.string()), ("fwd_channel_post", pa.int64()), ("fwd_date", pa.string()),
    ("fwd_post_author", pa.string()), ("fwd_saved_from_type", pa.string()), ("fwd_saved_from_id", pa.int64()),
    ("fwd_saved_from_msg_id", pa.int64()), ("fwd_imported", pa.bool_()),
    ("reply", pa.bool_()), ("reply_to_msg_id", pa.int64()), ("reply_to_peer_type", pa.string()),
    ("reply_to_peer_id", pa.int64()), ("reply_to_top_id", pa.int64()), ("reply_quote", pa.bool_()),
    ("reply_kind", pa.string()), ("replies_count", pa.int64()), ("replies_channel_id", pa.int64()),
    ("webpage_url", pa.string()), ("webpage_site", pa.string()),
    ("tme_links", pa.string()), ("n_tme_links", pa.int64()), ("mentions", pa.string()), ("n_mentions", pa.int64()),
    ("ext_domains", pa.string()), ("n_ext_links", pa.int64()), ("button_tme_links", pa.string()),
])


def peer_id(p):
    """PeerChannel/PeerUser/PeerChat -> (тип, id)."""
    if not p or not isinstance(p, dict):
        return None, None
    t = p.get("_")
    if t == "PeerChannel":
        return "channel", p.get("channel_id")
    if t == "PeerUser":
        return "user", p.get("user_id")
    if t == "PeerChat":
        return "chat", p.get("chat_id")
    return t, None


def tme_targets(s: str):
    """Все цели t.me в строке: список (username, post или None)."""
    out = []
    for m in TME_RE.finditer(s):
        u = m.group("user")
        if u.lower() in NOT_USERS or u.startswith("+"):
            # t.me/+hash — приглашение в приватный канал; t.me/c/… — приватные посты
            out.append(("+invite" if u.startswith("+") else "/" + u, m.group("post")))
            continue
        out.append((u, m.group("post")))
    for m in TG_RESOLVE_RE.finditer(s):
        out.append((m.group("user"), m.group("post")))
    return out


def u16slice(msg: str, off: int, ln: int) -> str:
    """Смещения entities в Telegram считаются в кодовых единицах UTF-16 (эмодзи = 2 единицы)."""
    b = msg.encode("utf-16-le", "surrogatepass")
    return b[off * 2:(off + ln) * 2].decode("utf-16-le", "ignore")


def extract(d: dict) -> dict:
    msg = d.get("message") or ""
    row = {
        "message_id": d.get("id"),
        "date": d.get("date"),
        "edit_date": d.get("edit_date"),
        "post_author": d.get("post_author"),
        "grouped_id": d.get("grouped_id"),
        "views": d.get("views"),
        "forwards": d.get("forwards"),
        "text_len": len(msg),
        "has_media": d.get("media") is not None,
        "media_type": (d.get("media") or {}).get("_") if d.get("media") else None,
        "noforwards": d.get("noforwards"),
        "restriction": bool(d.get("restriction_reason")),
    }
    # пересылка
    fwd = d.get("fwd_from")
    if fwd:
        ptype, pid = peer_id(fwd.get("from_id"))
        stype, sid = peer_id(fwd.get("saved_from_peer"))
        row.update({
            "fwd": True,
            "fwd_from_type": ptype,
            "fwd_from_id": pid,
            "fwd_from_name": fwd.get("from_name"),
            "fwd_channel_post": fwd.get("channel_post"),
            "fwd_date": fwd.get("date"),
            "fwd_post_author": fwd.get("post_author"),
            "fwd_saved_from_type": stype,
            "fwd_saved_from_id": sid,
            "fwd_saved_from_msg_id": fwd.get("saved_from_msg_id"),
            "fwd_imported": fwd.get("imported"),
        })
    else:
        row["fwd"] = False
    # ответ
    rp = d.get("reply_to")
    if rp:
        rtype, rid = peer_id(rp.get("reply_to_peer_id"))
        row.update({
            "reply": True,
            "reply_to_msg_id": rp.get("reply_to_msg_id"),
            "reply_to_peer_type": rtype,
            "reply_to_peer_id": rid,
            "reply_to_top_id": rp.get("reply_to_top_id"),
            "reply_quote": bool(rp.get("quote_text")),
            "reply_kind": rp.get("_"),
        })
    else:
        row["reply"] = False
    # комментарии
    rr = d.get("replies")
    if rr:
        row["replies_count"] = rr.get("replies")
        row["replies_channel_id"] = rr.get("channel_id")
    # веб-превью
    media = d.get("media")
    if media and media.get("_") == "MessageMediaWebPage":
        wp = media.get("webpage") or {}
        row["webpage_url"] = wp.get("url")
        row["webpage_site"] = wp.get("site_name")
    # ссылки и упоминания
    ents = d.get("entities") or []
    tme = []  # (username, post, источник: entity_text/entity_url/text)
    ext_domains = []
    mentions = []
    for e in ents:
        t = e.get("_")
        if t == "MessageEntityTextUrl":
            u = e.get("url") or ""
            tg = tme_targets(u)
            if tg:
                tme += [(a, b, "entity_url") for a, b in tg]
            else:
                dom = urlparse(u).netloc.lower() if "://" in u else u.split("/")[0].lower()
                if dom:
                    ext_domains.append(dom)
        elif t == "MessageEntityUrl":
            u = u16slice(msg, e.get("offset", 0), e.get("length", 0))
            tg = tme_targets(u)
            if tg:
                tme += [(a, b, "entity_text") for a, b in tg]
            else:
                uu = u if "://" in u else "http://" + u
                dom = urlparse(uu).netloc.lower()
                if dom:
                    ext_domains.append(dom)
        elif t == "MessageEntityMention":
            mentions.append(u16slice(msg, e.get("offset", 0), e.get("length", 0)).lstrip("@"))
    # ссылки в тексте, которых нет в entities (например, в пересланных сообщениях без разметки)
    seen = {(a.lower(), b) for a, b, _ in tme}
    for a, b in tme_targets(msg):
        if (a.lower(), b) not in seen:
            tme.append((a, b, "text"))
            seen.add((a.lower(), b))
    seen_m = {m.lower() for m in mentions}
    for m in MENTION_RE.finditer(msg):
        if m.group("user").lower() not in seen_m:
            mentions.append(m.group("user"))
            seen_m.add(m.group("user").lower())
    row["tme_links"] = json.dumps(tme, ensure_ascii=False) if tme else None
    row["n_tme_links"] = len(tme)
    row["mentions"] = json.dumps(mentions, ensure_ascii=False) if mentions else None
    row["n_mentions"] = len(mentions)
    row["ext_domains"] = json.dumps(sorted(set(ext_domains)), ensure_ascii=False) if ext_domains else None
    row["n_ext_links"] = len(ext_domains)
    # кнопки под постом (ссылки в reply_markup)
    rm = d.get("reply_markup")
    btn_tme = []
    if rm and rm.get("rows"):
        for r in rm["rows"]:
            for b in r.get("buttons", []):
                if b.get("url"):
                    btn_tme += [(a, bb) for a, bb in tme_targets(b["url"])]
    row["button_tme_links"] = json.dumps(btn_tme, ensure_ascii=False) if btn_tme else None
    return row


def main():
    reset_registry_for(SCRIPT)
    pf = pq.ParquetFile(RAW)
    writer = None
    t0 = time.time()
    total = 0
    for g in range(pf.metadata.num_row_groups):
        tbl = pf.read_row_group(g).to_pandas()
        rows = []
        for cid, mid, sf, raw in zip(tbl.channel_id, tbl.message_id, tbl.source_file, tbl.raw):
            d = json.loads(raw)
            r = extract(d)
            r["channel_id"] = int(cid)
            r["source_file"] = sf
            if r["message_id"] != mid:
                r["message_id"] = int(mid)
            rows.append(r)
        df = pd.DataFrame(rows).reindex(columns=[f.name for f in SCHEMA])
        for f in SCHEMA:
            if pa.types.is_integer(f.type):
                df[f.name] = pd.to_numeric(df[f.name], errors="coerce").astype("Int64")
            elif pa.types.is_boolean(f.type):
                df[f.name] = df[f.name].astype("boolean")
            else:
                df[f.name] = df[f.name].astype(object).where(df[f.name].notna(), None)
        t = pa.Table.from_pandas(df, schema=SCHEMA, preserve_index=False)
        if writer is None:
            writer = pq.ParquetWriter(OUT, SCHEMA, compression="zstd")
        writer.write_table(t)
        total += len(df)
        log(f"[{g+1}/{pf.metadata.num_row_groups}] {tbl.source_file.iloc[0]} {len(df)} строк, всего {total}, {time.time()-t0:.0f} с")
    writer.close()
    register(SCRIPT, "файл", OUT, "поля связей, извлечённые из сырого JSON Telethon, по одной строке на сообщение")
    log("готово", OUT)


if __name__ == "__main__":
    main()
