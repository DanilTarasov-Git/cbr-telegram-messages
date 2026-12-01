"""Шаг 18. Проверка извлечённых связей на примерах по живым страницам t.me.

Случайные примеры каждого типа (пересылки, ссылки на посты, дословные копии, смысловые пары)
открываются через открытый виджет https://t.me/<канал>/<пост>?embed=1 и сверяются:
  - пересылка: виджет показывает «Forwarded from» и ссылку на исходный пост того же канала и номера;
  - ссылка на пост: в тексте виджета есть ссылка t.me/<адресат>/<номер>;
  - копия и смысловая пара: оба поста существуют, у копии нормализованные тексты совпадают,
    у смысловой пары — оба текста доступны (сходство оценивается глазами, сохраняются оба текста).
Удалённые посты фиксируются как «пост недоступен» (это не ошибка извлечения: дамп сделан в июне 2026).

Выход: внешние_данные/проверка_примеров_tme/проверка_примеров.csv и сохранённые страницы.
"""
from __future__ import annotations

import csv
import re
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import pyarrow.parquet as pq
import requests
from bs4 import BeautifulSoup

from common import EXT, FULL, LINKS, TMP, log, register, reset_registry_for

SCRIPT = "18_tme_example_check.py"
OUTDIR = EXT / "проверка_примеров_tme"
OUTDIR.mkdir(exist_ok=True)
OUT = OUTDIR / "проверка_примеров.csv"
H = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept-Language": "ru,en;q=0.8"}
N = int(sys.argv[1]) if len(sys.argv) > 1 else 25
SEED = 42

sys.path.insert(0, str(TMP.parent.parent / "код"))
from importlib import import_module
norm_mod = import_module("04_normalization_and_embeddings")
normalize = norm_mod.normalize


def widget(sess, user, mid):
    url = f"https://t.me/{user}/{mid}?embed=1"
    for a in range(3):
        try:
            r = sess.get(url, headers=H, timeout=30)
            if r.status_code == 429:
                time.sleep(30)
                continue
            break
        except Exception:
            time.sleep(5)
    else:
        return None
    time.sleep(1.0)
    (OUTDIR / f"{user}_{mid}.html").write_text(r.text, encoding="utf-8")
    s = BeautifulSoup(r.text, "html.parser")
    t = s.select_one(".tgme_widget_message_text")
    fw = s.select_one(".tgme_widget_message_forwarded_from_name")
    links = [a.get("href") for a in (t.find_all("a") if t else []) if a.get("href")]
    return dict(found=t is not None or s.select_one(".tgme_widget_message") is not None, text=t.get_text(" ", strip=True) if t else "",
                fwd_href=fw.get("href") if fw else None, fwd_name=fw.get_text(" ", strip=True) if fw else None, links=links)


def main():
    reset_registry_for(SCRIPT)
    full = pq.read_table(FULL, columns=["channel_id", "source_file"]).to_pandas().drop_duplicates()
    user = {int(c): s[:-5] for c, s in zip(full.channel_id, full.source_file)}
    sess = requests.Session()
    rows = []
    # пересылки
    F = pd.read_parquet(LINKS / "пересылки_посты.parquet")
    for r in F.sample(N, random_state=SEED).itertuples():
        w = widget(sess, r.dst_username_file, r.dst_message_id)
        ok = None
        detail = ""
        if w is None:
            status = "сеть"
        elif not w["found"]:
            status = "пост недоступен"
        elif w["fwd_href"] is None:
            status = "нет заголовка пересылки"
            ok = False
        else:
            m = re.search(r"t\.me/([A-Za-z0-9_]+)/(\d+)", w["fwd_href"] or "")
            if m:
                ok = (m.group(1).lower() == str(r.src_username).lower()) and int(m.group(2)) == int(r.src_message_id)
                detail = f"виджет: {m.group(1)}/{m.group(2)}; у нас: {r.src_username}/{r.src_message_id}"
                status = "совпало" if ok else "расхождение"
            else:
                ok = (w["fwd_name"] or "").strip() == str(r.src_name).strip()
                detail = f"виджет без ссылки: {w['fwd_name']}; у нас: {r.src_name}"
                status = "совпало имя (источник без ссылки)" if ok else "источник без ссылки, имя не совпало"
        rows.append(dict(тип="пересылка", канал=r.dst_username_file, пост=r.dst_message_id, url=f"https://t.me/{r.dst_username_file}/{r.dst_message_id}", статус=status, совпало=ok, детали=detail))
    # ссылки на посты каналов сотни
    L = pd.read_parquet(LINKS / "ссылки_посты.parquet")
    L = L[(~L.in_forward) & (L.kind == "пост") & L.src_in_core]
    for r in L.sample(N, random_state=SEED).itertuples():
        u = user[int(r.dst_id)]
        w = widget(sess, u, r.dst_message_id)
        if w is None:
            status, ok = "сеть", None
        elif not w["found"]:
            status, ok = "пост недоступен", None
        else:
            tgt = f"t.me/{r.target_username}/{int(r.target_post)}".lower()
            ok = any(tgt in (h or "").lower() for h in w["links"]) or tgt in w["text"].lower()
            status = "совпало" if ok else "ссылка не найдена в виджете"
        rows.append(dict(тип="ссылка на пост", канал=u, пост=r.dst_message_id, url=f"https://t.me/{u}/{r.dst_message_id}", статус=status, совпало=ok, детали=f"адресат {r.target_username}/{int(r.target_post)}"))
    # копии
    cp = LINKS / "копии_посты.parquet"
    if cp.exists():
        C = pd.read_parquet(cp)
        C = C[C.kind == "дословно"]
        for r in C.sample(N, random_state=SEED).itertuples():
            ua, ub = user[int(r.src_id)], user[int(r.dst_id)]
            wa = widget(sess, ua, r.src_message_id)
            wb = widget(sess, ub, r.dst_message_id)
            if wa is None or wb is None:
                status, ok = "сеть", None
            elif not wa["found"] or not wb["found"]:
                status, ok = "один из постов недоступен", None
            else:
                na, nb = normalize(wa["text"]), normalize(wb["text"])
                ok = na == nb or (len(na) > 50 and (na in nb or nb in na))
                status = "тексты совпали" if ok else "тексты различаются"
            rows.append(dict(тип="дословная копия", канал=f"{ua} → {ub}", пост=f"{r.src_message_id} → {r.dst_message_id}", url=f"https://t.me/{ua}/{r.src_message_id} ; https://t.me/{ub}/{r.dst_message_id}", статус=status, совпало=ok, детали=f"запаздывание {r.lag_hours:.2f} ч"))
    sm = LINKS / "смысловые_посты.parquet"
    if sm.exists():
        S = pd.read_parquet(sm)
        for r in S.sample(min(N, len(S)), random_state=SEED).itertuples():
            ua, ub = user[int(r.src_id)], user[int(r.dst_id)]
            wa = widget(sess, ua, r.src_message_id)
            wb = widget(sess, ub, r.dst_message_id)
            if wa is None or wb is None:
                status, ok = "сеть", None
            elif not wa["found"] or not wb["found"]:
                status, ok = "один из постов недоступен", None
            else:
                status, ok = "оба поста доступны", True
            rows.append(dict(тип="смысловая пара", канал=f"{ua} → {ub}", пост=f"{r.src_message_id} → {r.dst_message_id}", url=f"https://t.me/{ua}/{r.src_message_id} ; https://t.me/{ub}/{r.dst_message_id}", статус=status, совпало=ok,
                             детали=f"косинус {r.cosine:.3f}; А: {(wa or {}).get('text', '')[:200]} | Б: {(wb or {}).get('text', '')[:200]}"))
    R = pd.DataFrame(rows)
    R["проверено"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    R.to_csv(OUT, index=False)
    register(SCRIPT, "файл", OUT, "проверка случайных примеров связей по живым страницам t.me")
    for t, g in R.groupby("тип"):
        avail = g[g.совпало.notna()]
        register(SCRIPT, "число", OUT, f"{t}: проверено примеров", int(len(g)))
        register(SCRIPT, "число", OUT, f"{t}: постов доступно", int(len(avail)))
        register(SCRIPT, "число", OUT, f"{t}: из доступных совпало", int(avail.совпало.astype(bool).sum()))
    log(R.groupby(["тип", "статус"]).size().to_string())


if __name__ == "__main__":
    main()
