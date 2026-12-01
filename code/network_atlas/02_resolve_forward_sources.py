"""Шаг 2. Восстановление имён каналов-источников пересылок через открытый виджет t.me.

В заголовке пересылки Telethon даёт только числовой идентификатор канала-источника.
Для идентификаторов, которых нет в справочнике, открываем страницу-виджет одного из
постов-получателей: https://t.me/<username получателя>/<номер поста>?embed=1 —
там есть «Forwarded from <имя>» и ссылка на исходный пост https://t.me/<источник>/<номер>.
Это открытая страница без входа, один запрос на идентификатор (повтор на втором посте,
если первый удалён). Сырые страницы сохраняются в внешние_данные/tme_виджеты/.

Дополнительно: контрольная выборка из 60 идентификаторов, уже известных по справочнику, —
сверка username из виджета с username из справочника (проверка самого метода).

Выход: внешние_данные/tme_виджеты/источники_пересылок.csv
"""
from __future__ import annotations

import csv
import random
import re
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests
from bs4 import BeautifulSoup

from common import EXT, TMP, log, register, reset_registry_for

SCRIPT = "02_resolve_forward_sources.py"
OUTDIR = EXT / "tme_виджеты"
OUTDIR.mkdir(exist_ok=True)
OUT = OUTDIR / "источники_пересылок.csv"
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
     "Accept-Language": "ru,en;q=0.8"}
PAUSE = 1.1
MAX_IDS = int(sys.argv[1]) if len(sys.argv) > 1 else 10 ** 9


def parse_widget(html: str):
    s = BeautifulSoup(html, "html.parser")
    fw = s.select_one(".tgme_widget_message_forwarded_from_name")
    if fw is None:
        if "tgme_widget_message_error" in html or "Post not found" in html:
            return dict(status="post_not_found")
        if s.select_one(".tgme_widget_message_text") is None and s.select_one(".tgme_widget_message") is None:
            return dict(status="no_message")
        return dict(status="no_forward_header")
    href = fw.get("href") or ""
    m = re.search(r"t\.me/([A-Za-z0-9_]+)(?:/(\d+))?", href)
    return dict(status="ok", resolved_name=fw.get_text(" ", strip=True),
                resolved_username=m.group(1) if m else None, resolved_post=m.group(2) if m else None,
                has_link=bool(m))


def fetch(url, sess):
    for attempt in range(4):
        try:
            r = sess.get(url, headers=H, timeout=30)
        except Exception as e:
            log("ошибка сети", url, e)
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code == 429:
            log("429, пауза")
            time.sleep(30 * (attempt + 1))
            continue
        return r
    return None


def main():
    reset_registry_for(SCRIPT)
    f = pd.read_parquet(TMP / "поля_сырья.parquet", columns=["channel_id", "message_id", "source_file", "fwd", "fwd_from_id", "fwd_from_type", "views", "date"])
    ref = pd.read_parquet(TMP / "справочник_каналов.parquet")
    known = dict(zip(ref.channel_id, ref.username))
    fw = f[f.fwd & (f.fwd_from_type == "channel")].copy()
    fw["fwd_from_id"] = fw.fwd_from_id.astype("int64")
    cnt = fw.groupby("fwd_from_id").size().sort_values(ascending=False)
    unknown = [i for i in cnt.index if i not in known]
    log(f"источников всего {len(cnt)}, известных по справочнику {len(cnt) - len(unknown)}, неизвестных {len(unknown)}")

    done = {}
    if OUT.exists():
        prev = pd.read_csv(OUT)
        done = {int(r.fwd_from_id): r for r in prev.itertuples()}
        log(f"уже обработано {len(done)}")

    # контрольная выборка известных
    random.seed(7)
    check_ids = random.sample([i for i in cnt.index if i in known], min(60, len(cnt) - len(unknown)))
    todo = [(i, "неизвестный") for i in unknown if i not in done][:MAX_IDS] + [(i, "контроль") for i in check_ids if i not in done]

    sess = requests.Session()
    new_rows = []
    fieldnames = ["fwd_from_id", "role", "n_forwards_into_core", "via_channel", "via_post", "status", "resolved_username", "resolved_name", "resolved_post", "has_link", "known_username", "fetched_at"]
    write_header = not OUT.exists()
    with open(OUT, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        if write_header:
            w.writeheader()
        for k, (sid, role) in enumerate(todo):
            cands = fw[fw.fwd_from_id == sid].sort_values("date", ascending=False).head(3)
            rec = dict(fwd_from_id=sid, role=role, n_forwards_into_core=int(cnt[sid]), known_username=known.get(sid), status="not_tried")
            for c in cands.itertuples():
                user = c.source_file.replace(".json", "")
                url = f"https://t.me/{user}/{c.message_id}?embed=1"
                r = fetch(url, sess)
                time.sleep(PAUSE)
                if r is None:
                    rec.update(status="network_error", via_channel=user, via_post=c.message_id)
                    continue
                (OUTDIR / f"{sid}.html").write_text(r.text, encoding="utf-8")
                p = parse_widget(r.text)
                rec.update(p)
                rec.update(via_channel=user, via_post=c.message_id, fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
                if p["status"] == "ok":
                    break
            w.writerow(rec)
            fh.flush()
            if k % 25 == 0:
                log(f"[{k+1}/{len(todo)}] {sid} -> {rec.get('status')} {rec.get('resolved_username')} {rec.get('resolved_name')}")
    res = pd.read_csv(OUT)
    ok = res[res.status == "ok"]
    ctrl = res[res.role == "контроль"]
    agree = (ctrl.resolved_username.str.lower() == ctrl.known_username.str.lower()).sum()
    register(SCRIPT, "файл", OUT, "имена и username каналов-источников пересылок, восстановленные по виджету t.me")
    register(SCRIPT, "число", OUT, "неизвестных источников, по которым виджет дал имя", int((ok.role == "неизвестный").sum()))
    register(SCRIPT, "число", OUT, "неизвестных источников, по которым виджет дал username (ссылку)", int(((ok.role == "неизвестный") & ok.has_link.fillna(False).astype(bool)).sum()))
    register(SCRIPT, "число", OUT, "контрольных известных источников с совпавшим username", int(agree))
    register(SCRIPT, "число", OUT, "контрольных известных источников всего", int(len(ctrl)))
    log(f"итог: ok {len(ok)} из {len(res)}; контроль совпал {agree} из {len(ctrl)}")


if __name__ == "__main__":
    main()
