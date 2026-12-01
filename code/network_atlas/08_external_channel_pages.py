"""Шаг 8. Открытые страницы каналов: TGStat (без входа) и t.me.

Для каждого канала из списка (95 каналов сотни + каналы-источники пересылок и адресаты ссылок
с 20 и более связями) скачиваем:
  - https://tgstat.ru/channel/@<username> — категория, гео и язык, подписчики, описание,
    и всплывающее окно «История канала» (/history): смены username, названия, описания с датами;
  - https://t.me/<username> — название, описание, подписчики (публичная страница-превью).
Закрытые без входа части (статистика, индекс цитирования, похожие каналы) не трогаем.
Сырые страницы сохраняются в внешние_данные/tgstat_страницы/ и внешние_данные/tme_страницы/.
Выход: внешние_данные/каналы_внешние_атрибуты.csv, внешние_данные/tgstat_история_каналов.csv
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests
from bs4 import BeautifulSoup

from common import EXT, LINKS, TMP, log, register, reset_registry_for

SCRIPT = "08_external_channel_pages.py"
TG_DIR = EXT / "tgstat_страницы"
TME_DIR = EXT / "tme_страницы"
TG_DIR.mkdir(exist_ok=True)
TME_DIR.mkdir(exist_ok=True)
OUT = EXT / "каналы_внешние_атрибуты.csv"
OUT_HIST = EXT / "tgstat_история_каналов.csv"
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept-Language": "ru,en;q=0.8"}
PAUSE = 1.5
MIN_LINKS = 20
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 10 ** 9


def get(sess, url, **kw):
    for a in range(3):
        try:
            r = sess.get(url, headers={**H, **kw.get("headers", {})}, timeout=30)
            if r.status_code == 429:
                time.sleep(30)
                continue
            return r
        except Exception as e:
            log("сеть", url, e)
            time.sleep(5)
    return None


def parse_tgstat(html):
    s = BeautifulSoup(html, "html.parser")
    d = {}
    if "Канал не найден" in html or (s.title and "404" in s.title.get_text()):
        d["tgstat_status"] = "not_found"
        return d
    d["tgstat_status"] = "ok"
    txt = s.get_text(" ", strip=True)
    cat = None
    for b_ in s.find_all("b"):
        if b_.get_text(strip=True).startswith("Категория"):
            a_ = b_.find_next("a")
            if a_ is not None:
                cat = a_.get_text(" ", strip=True)
                d["tgstat_category_slug"] = a_.get("href")
            break
    d["tgstat_category"] = cat
    mg = re.search(r"Гео и язык канала:\s*([^,]+),\s*([А-Яа-яA-Za-z]+)", txt)
    if mg:
        d["tgstat_geo"], d["tgstat_lang"] = mg.group(1).strip(), mg.group(2).strip()
    ms = re.search(r'<h2 class="mb-1 text-dark">([\d\s]+)</h2>\s*<div class="text-uppercase font-12">\s*подписчик', html)
    d["tgstat_subscribers"] = int(ms.group(1).replace(" ", "")) if ms else None
    d["tgstat_rkn"] = "Зарегистрирован в РКН" in txt
    desc = s.select_one("p.card-text")
    d["tgstat_description_text"] = desc.get_text(" ", strip=True)[:1000] if desc else None
    return d


def parse_history(js):
    try:
        d = json.loads(js)
    except Exception:
        return []
    if d.get("status") != "ok":
        return []
    s = BeautifulSoup(d.get("html", ""), "html.parser")
    rows = []
    for pane_id, section in (("h-username", "Username"), ("h-title", "Название"), ("h-about", "Описание")):
        pane = s.select_one(f"#{pane_id}")
        if pane is None:
            continue
        for li in pane.select("li"):
            t = li.get_text(" ", strip=True)
            m = re.search(r"(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2})", t)
            val = li.select_one(".text-break")
            rows.append(dict(section=section, date=m.group(1) if m else None, value=val.get_text(" ", strip=True)[:1000] if val else None))
    return rows


def parse_tme(html):
    s = BeautifulSoup(html, "html.parser")
    d = {}
    t = s.select_one(".tgme_page_title")
    d["tme_title"] = t.get_text(" ", strip=True) if t else None
    e = s.select_one(".tgme_page_extra")
    d["tme_subscribers_text"] = e.get_text(" ", strip=True) if e else None
    m = re.search(r"([\d\s]+)\s*(?:subscribers|подписчик)", d["tme_subscribers_text"] or "")
    d["tme_subscribers"] = int(m.group(1).replace(" ", "")) if m else None
    desc = s.select_one(".tgme_page_description")
    d["tme_description"] = desc.get_text(" ", strip=True) if desc else None
    d["tme_description_links"] = ";".join(sorted({a.get("href") for a in (desc.find_all("a") if desc else []) if a.get("href")}))
    d["tme_status"] = "ok" if t else ("not_found" if "tgme_page_title" not in html else "unknown")
    return d


def main():
    reset_registry_for(SCRIPT)
    ref = pd.read_parquet(TMP / "справочник_каналов.parquet")
    core = ref[ref.in_core]
    todo = {r.username: int(r.channel_id) for r in core.itertuples()}
    # крупные внешние источники пересылок и адресаты ссылок
    src = pd.read_csv(LINKS / "пересылки_источники.csv")
    for r in src[(src.n_forwards >= MIN_LINKS) & src.src_username.notna()].itertuples():
        todo.setdefault(r.src_username, int(r.src_id))
    tg = pd.read_csv(LINKS / "ссылки_адресаты.csv")
    for r in tg[(tg.n >= MIN_LINKS)].itertuples():
        todo.setdefault(r.target_username, int(r.src_id) if pd.notna(r.src_id) else None)
    log(f"каналов к обходу: {len(todo)}")
    done = set()
    if OUT.exists():
        done = set(pd.read_csv(OUT).username.astype(str))
    sess = requests.Session()
    fields = ["username", "channel_id", "in_core", "fetched_at", "tgstat_status", "tgstat_category", "tgstat_category_slug", "tgstat_geo", "tgstat_lang", "tgstat_subscribers", "tgstat_rkn", "tgstat_description_text", "tme_status", "tme_title", "tme_subscribers", "tme_subscribers_text", "tme_description", "tme_description_links", "history_n_usernames", "history_n_titles", "history_first_username_date", "history_usernames"]
    newfile = not OUT.exists()
    hist_rows = []
    with open(OUT, "a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        if newfile:
            w.writeheader()
        n = 0
        for u, cid in todo.items():
            if u in done or n >= LIMIT:
                continue
            n += 1
            rec = dict(username=u, channel_id=cid, in_core=cid in set(core.channel_id), fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            r = get(sess, f"https://tgstat.ru/channel/@{u}")
            time.sleep(PAUSE)
            if r is not None:
                (TG_DIR / f"{u}.html").write_text(r.text, encoding="utf-8")
                rec.update(parse_tgstat(r.text))
                if rec.get("tgstat_status") == "ok":
                    rh = get(sess, f"https://tgstat.ru/channel/@{u}/history", headers={"X-Requested-With": "XMLHttpRequest", "Referer": f"https://tgstat.ru/channel/@{u}"})
                    time.sleep(PAUSE)
                    if rh is not None:
                        (TG_DIR / f"{u}.history.json").write_text(rh.text, encoding="utf-8")
                        hist = parse_history(rh.text)
                        for hrow in hist:
                            hist_rows.append(dict(username=u, channel_id=cid, **hrow))
                        us = [x for x in hist if x["section"] == "Username"]
                        rec["history_n_usernames"] = len(us)
                        rec["history_n_titles"] = len([x for x in hist if x["section"] == "Название"])
                        rec["history_first_username_date"] = min((x["date"] for x in us if x["date"]), default=None, key=lambda s: datetime.strptime(s, "%d.%m.%Y %H:%M"))
                        rec["history_usernames"] = ";".join(sorted({(x["value"] or "").lstrip("@") for x in us if x["value"]}))
            r2 = get(sess, f"https://t.me/{u}")
            time.sleep(PAUSE)
            if r2 is not None:
                (TME_DIR / f"{u}.html").write_text(r2.text, encoding="utf-8")
                rec.update(parse_tme(r2.text))
            w.writerow({k: rec.get(k) for k in fields})
            fh.flush()
            if n % 10 == 0:
                log(f"[{n}] {u}: {rec.get('tgstat_category')} | {rec.get('tgstat_subscribers')} | {rec.get('tme_subscribers')} | usernames {rec.get('history_usernames')}")
    if hist_rows:
        prev = pd.read_csv(OUT_HIST) if OUT_HIST.exists() else pd.DataFrame()
        pd.concat([prev, pd.DataFrame(hist_rows)], ignore_index=True).drop_duplicates().to_csv(OUT_HIST, index=False)
    res = pd.read_csv(OUT)
    register(SCRIPT, "файл", OUT, "открытые атрибуты каналов с TGStat и t.me: категория, подписчики, описание, история username")
    register(SCRIPT, "файл", OUT_HIST, "история смен username, названия и описания каналов по TGStat")
    register(SCRIPT, "число", OUT, "каналов, по которым получена страница TGStat", int((res.tgstat_status == "ok").sum()))
    register(SCRIPT, "число", OUT, "каналов, по которым получена страница t.me", int((res.tme_status == "ok").sum()))
    register(SCRIPT, "число", OUT, "каналов всего в обходе", int(len(res)))
    log("готово", len(res))


if __name__ == "__main__":
    main()
