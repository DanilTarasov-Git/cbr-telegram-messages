"""Rehydrate post texts from Telegram by (channel_id, message_id).

The repository never contains post texts. This script fetches them for your own local use through the Telegram API
(Telethon) and writes data/rehydrated/texts.parquet with the columns
    channel_id, message_id, text, status, fetched_at_utc
where status is "ok" (message found), "empty" (found, no text: media without caption, service message) or
"missing" (deleted, or not accessible to your account). The analysis scripts that need texts read this file
(see code/analysis/common.py: TEXTS, read_corpus, load_texts). Do not commit or redistribute the output.

Credentials (never written to any file by this script):
    export TG_API_ID=...          # from https://my.telegram.org -> API development tools
    export TG_API_HASH=...
    export TG_SESSION_PATH=~/.cbr_rehydrate/telegram   # optional; Telethon keeps its login file here, OUTSIDE the repository
At the first run Telethon asks for your phone number and a login code in the terminal.

Usage (from the repository root):
    python code/rehydrate/rehydrate.py --subset relevant          # 32,573 relevant posts (enough for scripts 03, 08, 13)
    python code/rehydrate/rehydrate.py --subset reference         # 5,257 reference posts (relabelling with the LLM prompts)
    python code/rehydrate/rehydrate.py --subset all               # all 936,208 posts (slow: about 9,400 API calls)
    python code/rehydrate/rehydrate.py --subset relevant --limit 500   # a quick test
The script resumes: identifiers already in the output file are skipped. Telegram rate limits (FloodWait) are honoured.

Texts can differ from those the authors labelled in June 2026: posts may have been edited or deleted since.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"
OUT = DATA / "rehydrated" / "texts.parquet"
SUBSETS = {
    "relevant": DATA / "labels" / "relevant_posts_labels.parquet",
    "reference": DATA / "labels" / "reference_sample_labels.parquet",
    "topic_split": DATA / "labels" / "topic_model_split.parquet",
    "all": DATA / "corpus_index" / "corpus_index.parquet",
}
BATCH = 100  # Telegram returns at most 100 messages per get_messages call


def targets(subset: str, limit: int | None) -> pd.DataFrame:
    ids = pd.read_parquet(SUBSETS[subset], columns=["channel_id", "message_id"]).drop_duplicates()
    if OUT.exists():
        done = pd.read_parquet(OUT, columns=["channel_id", "message_id"])
        ids = ids.merge(done.assign(_d=1), on=["channel_id", "message_id"], how="left")
        ids = ids[ids._d.isna()].drop(columns="_d")
    ids = ids.sort_values(["channel_id", "message_id"])
    return ids.head(limit) if limit else ids


def usernames() -> dict[int, str]:
    ch = pd.read_csv(DATA / "channels.csv")
    ch = ch[ch.in_corpus & ch.username.notna()]
    return {int(i): str(u).split(";")[0].strip().lstrip("@") for i, u in zip(ch.channel_id, ch.username)}


def save(rows: list[dict]):
    if not rows:
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    new = pd.DataFrame(rows)
    if OUT.exists():
        new = pd.concat([pd.read_parquet(OUT), new], ignore_index=True).drop_duplicates(["channel_id", "message_id"], keep="last")
    new.to_parquet(OUT, index=False)


async def run(subset: str, limit: int | None):
    try:
        from telethon import TelegramClient, errors
    except ImportError:
        sys.exit("pip install telethon")
    app_id = os.environ.get("TG_API_ID")
    app_hash = os.environ.get("TG_API_HASH")
    if not app_id or not app_hash:
        sys.exit("set TG_API_ID and TG_API_HASH (see the docstring); credentials are read from the environment only")
    login = Path(os.path.expanduser(os.environ.get("TG_SESSION_PATH", "~/.cbr_rehydrate/telegram")))
    login.parent.mkdir(parents=True, exist_ok=True)
    if REPO in login.resolve().parents:
        sys.exit("TG_SESSION_PATH must point outside the repository")

    todo = targets(subset, limit)
    names = usernames()
    print(f"{len(todo):,} posts to fetch from {todo.channel_id.nunique()} channels -> {OUT}")
    client = TelegramClient(str(login), int(app_id), app_hash)
    await client.start()
    rows, t0 = [], time.time()
    for cid, grp in todo.groupby("channel_id"):
        uname = names.get(int(cid))
        if uname is None:
            print(f"channel {cid}: no username in data/channels.csv, skipped")
            continue
        try:
            entity = await client.get_entity(uname)
        except Exception as exc:  # renamed, deleted or private channel
            print(f"channel {cid} (@{uname}): not resolved ({exc.__class__.__name__}); its posts are marked missing")
            now = datetime.now(timezone.utc).isoformat()
            rows += [dict(channel_id=int(cid), message_id=int(m), text=None, status="missing", fetched_at_utc=now) for m in grp.message_id]
            continue
        mids = [int(m) for m in grp.message_id]
        for k in range(0, len(mids), BATCH):
            chunk = mids[k:k + BATCH]
            while True:
                try:
                    msgs = await client.get_messages(entity, ids=chunk)
                    break
                except errors.FloodWaitError as e:
                    print(f"FloodWait: sleeping {e.seconds} s"); await asyncio.sleep(e.seconds + 1)
            now = datetime.now(timezone.utc).isoformat()
            for mid, msg in zip(chunk, msgs):
                if msg is None:
                    rows.append(dict(channel_id=int(cid), message_id=mid, text=None, status="missing", fetched_at_utc=now))
                else:
                    txt = msg.message or ""
                    rows.append(dict(channel_id=int(cid), message_id=mid, text=txt, status="ok" if txt else "empty", fetched_at_utc=now))
            if len(rows) >= 5000:
                save(rows); rows = []
        print(f"channel {cid} (@{uname}): {len(mids):,} ids done, {time.time() - t0:.0f} s")
    save(rows)
    await client.disconnect()
    st = pd.read_parquet(OUT, columns=["status"]).status.value_counts()
    print("status counts in", OUT, ":", st.to_dict())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--subset", choices=sorted(SUBSETS), default="relevant")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    asyncio.run(run(a.subset, a.limit))
