"""Шаг 19. Проверка соответствия «номер поста ↔ текст» в дампе по живым виджетам t.me.

При проверке примеров обнаружилось: у канала BFM текст, записанный в дампе под номером m,
на сайте показывается под номером m+1 (даты при этом совпадают по номеру). Здесь для каждого
из 95 каналов берутся 4 случайных поста с текстом не короче 15 слов, открывается виджет
t.me/<канал>/<номер>?embed=1 и нормализованный текст сравнивается с текстом дампа под тем же
номером, а также под номерами m−1 и m+1. Каналы, виджет которых не показывает текст
(ограничение показа), помечаются отдельно.

Выход: внешние_данные/проверка_примеров_tme/сдвиг_текстов_по_каналам.csv
"""
from __future__ import annotations

import sys
import time

import pandas as pd
import pyarrow.parquet as pq
import requests
from bs4 import BeautifulSoup

from common import EXT, FULL, TMP, log, register, reset_registry_for

SCRIPT = "19_text_drift_check.py"
OUTDIR = EXT / "проверка_примеров_tme"
OUTDIR.mkdir(exist_ok=True)
OUT = OUTDIR / "сдвиг_текстов_по_каналам.csv"
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept-Language": "ru,en;q=0.8"}
K = int(sys.argv[1]) if len(sys.argv) > 1 else 4

sys.path.insert(0, str(TMP.parent.parent / "код"))
from importlib import import_module
normalize = import_module("04_normalization_and_embeddings").normalize


def widget_text(sess, user, mid):
    try:
        r = sess.get(f"https://t.me/{user}/{mid}?embed=1", headers=H, timeout=30)
    except Exception:
        return None, "сеть"
    time.sleep(0.8)
    s = BeautifulSoup(r.text, "html.parser")
    if "violated local laws" in r.text or "can’t be displayed" in r.text:
        return None, "показ ограничен"
    t = s.select_one(".tgme_widget_message_text")
    if t is None:
        return None, "нет текста или пост недоступен"
    return t.get_text(" ", strip=True), "ok"


def main():
    reset_registry_for(SCRIPT)
    full = pq.read_table(FULL, columns=["channel_id", "channel_name", "message_id", "source_file", "text"]).to_pandas()
    full["n_words"] = full.text.fillna("").str.split().str.len()
    sess = requests.Session()
    rows = []
    for (cid, name, sf), g in full.groupby(["channel_id", "channel_name", "source_file"]):
        user = sf[:-5]
        byid = dict(zip(g.message_id, g.text.fillna("")))
        cand = g[g.n_words >= 15]
        if len(cand) == 0:
            continue
        samp = cand.sample(min(K, len(cand)), random_state=7)
        res = {"same": 0, "prev": 0, "next": 0, "none": 0}
        status = "ok"
        for m in samp.message_id:
            wt, st = widget_text(sess, user, int(m))
            if wt is None:
                status = st
                continue
            nw = normalize(wt)
            def eq(mid):
                t = byid.get(mid)
                return t is not None and len(t) > 0 and normalize(t) == nw
            if eq(m):
                res["same"] += 1
            elif eq(m + 1):
                res["next"] += 1  # текст дампа под m+1 равен тексту сайта под m: в дампе текст сдвинут на −1
            elif eq(m - 1):
                res["prev"] += 1
            else:
                res["none"] += 1
        checked = sum(res.values())
        verdict = "нет проверяемых постов" if checked == 0 else ("совпадает" if res["same"] == checked else ("сдвиг: текст дампа под m — это текст сайта под m−1" if res["next"] == checked else ("сдвиг: текст дампа под m — это текст сайта под m+1" if res["prev"] == checked else "смешанно")))
        rows.append(dict(канал=name, username=user, channel_id=cid, проверено=checked, совпало=res["same"], текст_сайта_m_равен_дампу_m_плюс_1=res["next"], текст_сайта_m_равен_дампу_m_минус_1=res["prev"], не_совпало=res["none"], статус_виджета=status, вердикт=verdict))
        log(f"{name}: {verdict} ({res}, {status})")
    R = pd.DataFrame(rows)
    R.to_csv(OUT, index=False)
    register(SCRIPT, "файл", OUT, "проверка соответствия номера поста и текста в дампе по живым виджетам t.me, по каналам")
    register(SCRIPT, "число", OUT, "каналов проверено (виджет показывает текст)", int((R.проверено > 0).sum()))
    register(SCRIPT, "число", OUT, "каналов, где все проверенные посты совпали", int((R.вердикт == "совпадает").sum()))
    register(SCRIPT, "число", OUT, "каналов со сдвигом текста на один пост", int(R.вердикт.str.startswith("сдвиг").sum()))
    register(SCRIPT, "число", OUT, "каналов со смешанным результатом", int((R.вердикт == "смешанно").sum()))
    register(SCRIPT, "число", OUT, "каналов, виджет которых не показывает текст", int((R.проверено == 0).sum()))
    log(R.вердикт.value_counts().to_string())


if __name__ == "__main__":
    main()
