#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Универсальный чанкинг корпуса для разметки релевантности (скилл corpus-markup).

- Читает source.parquet из текущей рабочей папки.
- Автоопределение колонки с текстом: text → message → content → body → строковая колонка
  с самым длинным средним текстом. Печатает, какую выбрал.
- pk = индекс строки в ИСХОДНОМ parquet (точная обратная склейка).
- Отбирает посты с непустым текстом.
- Чанки по POSTS_PER_CHUNK, партии по CHUNKS_PER_BATCH (хвост < половины партии приклеивается
  к последней, иначе отдельной партией).
- Пишет chunks/batch{B}_chunk{NNN}.json и chunks/manifest.json.
- Число тем N берёт из аргумента: python3 prepare_chunks.py --themes N (по умолчанию 5).
  Список ключей флагов t1..tN кладёт в manifest (нужен проверке партий и сборке).
"""
import json, os, sys, argparse
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "source.parquet")
CHUNKS_DIR = os.path.join(BASE, "chunks")

POSTS_PER_CHUNK = 20
CHUNKS_PER_BATCH = 50

TEXT_CANDIDATES = ["text", "message", "content", "body"]


def pick_text_column(df: pd.DataFrame) -> str:
    for c in TEXT_CANDIDATES:
        if c in df.columns:
            return c
    # fallback: строковая колонка с самым длинным средним текстом
    best, best_len = None, -1.0
    for c in df.columns:
        s = df[c]
        if s.dtype == object or str(s.dtype).startswith("string"):
            avg = s.astype("string").fillna("").str.len().mean()
            if avg > best_len:
                best, best_len = c, avg
    if best is None:
        sys.exit("ОШИБКА: не нашёл текстовую колонку в parquet.")
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--themes", type=int, default=5, help="число тем N (флаги t1..tN)")
    args = ap.parse_args()
    n_themes = args.themes
    theme_keys = [f"t{i}" for i in range(1, n_themes + 1)]

    os.makedirs(CHUNKS_DIR, exist_ok=True)
    df = pd.read_parquet(SRC).reset_index(drop=True)
    df["__pk"] = df.index

    text_col = pick_text_column(df)
    print(f"Колонка с текстом: '{text_col}'")

    t = df[text_col].astype("string").fillna("")
    s = t.str.strip()
    has_text = s.ne("") & s.str.lower().ne("none") & s.str.lower().ne("nan")

    posts = [
        {"pk": int(r["__pk"]), "message": str(r[text_col])}
        for _, r in df.loc[has_text, ["__pk", text_col]].iterrows()
    ]
    print(f"Всего строк в parquet: {len(df)}")
    print(f"Постов с текстом (размечаем): {len(posts)}")

    chunks = [posts[i:i + POSTS_PER_CHUNK] for i in range(0, len(posts), POSTS_PER_CHUNK)]
    print(f"Всего чанков (по {POSTS_PER_CHUNK}): {len(chunks)}")

    manifest = {
        "posts_per_chunk": POSTS_PER_CHUNK,
        "chunks_per_batch": CHUNKS_PER_BATCH,
        "n_posts": len(posts),
        "n_chunks": len(chunks),
        "n_batches": 0,
        "n_themes": n_themes,
        "themes": theme_keys,
        "text_column": text_col,
        "batches": {},
    }

    n_full = len(chunks) // CHUNKS_PER_BATCH
    remainder = len(chunks) - n_full * CHUNKS_PER_BATCH
    glue_tail = 0 < remainder < (CHUNKS_PER_BATCH // 2)
    for ci, chunk in enumerate(chunks):
        batch = ci // CHUNKS_PER_BATCH
        if glue_tail and batch >= n_full and n_full > 0:
            batch = n_full - 1
        fname = f"batch{batch}_chunk{ci:03d}.json"
        with open(os.path.join(CHUNKS_DIR, fname), "w", encoding="utf-8") as f:
            json.dump(chunk, f, ensure_ascii=False, indent=1)
        manifest["batches"].setdefault(str(batch), []).append(fname)

    manifest["n_batches"] = len(manifest["batches"])
    with open(os.path.join(CHUNKS_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"Партий: {manifest['n_batches']} | тем: {n_themes} ({', '.join(theme_keys)})")
    for b in sorted(manifest["batches"], key=int):
        files = manifest["batches"][b]
        n = sum(len(json.load(open(os.path.join(CHUNKS_DIR, fn), encoding="utf-8"))) for fn in files)
        print(f"  batch {b}: чанков={len(files)}, постов={n}")


if __name__ == "__main__":
    main()
