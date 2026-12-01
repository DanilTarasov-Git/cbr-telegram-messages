#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Подготовка чанков для разметки восприятия постов по 5 темам заседания ЦБ 15.12.2023.

- Читает исходный parquet.
- pk = индекс строки в ИСХОДНОМ parquet (0..N-1). Это гарантирует точное обратное
  склеивание результата с оригиналом 1-в-1.
- Отбирает только посты с непустым текстом.
- Бьёт на 8 партий (batch) по 30 чанков, в каждом чанке по 25 постов.
  Последняя партия/чанк могут быть меньше.
- Пишет chunks/batch{B}_chunk{NNN}.json — список объектов {pk, message}.
- Пишет chunks/manifest.json — карта batch -> список чанков и счётчики.
"""
import json, os, sys
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "source.parquet")
CHUNKS_DIR = os.path.join(BASE, "chunks")

POSTS_PER_CHUNK = 25
CHUNKS_PER_BATCH = 30  # 30 агентов за прогон

def main():
    df = pd.read_parquet(SRC)
    df = df.reset_index(drop=True)
    df["__pk"] = df.index  # pk = позиция строки в исходном parquet

    t = df["text"].astype("string").fillna("")
    s = t.str.strip()
    has_text = s.ne("") & s.str.lower().ne("none") & s.str.lower().ne("nan")

    posts = [
        {"pk": int(r["__pk"]), "message": str(r["text"])}
        for _, r in df.loc[has_text, ["__pk", "text"]].iterrows()
    ]
    print(f"Всего строк в parquet: {len(df)}")
    print(f"Постов с текстом (размечаем): {len(posts)}")

    # чанкуем
    chunks = [posts[i:i+POSTS_PER_CHUNK] for i in range(0, len(posts), POSTS_PER_CHUNK)]
    print(f"Всего чанков (по {POSTS_PER_CHUNK}): {len(chunks)}")

    # бьём чанки на партии
    manifest = {
        "posts_per_chunk": POSTS_PER_CHUNK,
        "chunks_per_batch": CHUNKS_PER_BATCH,
        "n_posts": len(posts),
        "n_chunks": len(chunks),
        "n_batches": max(1, len(chunks) // CHUNKS_PER_BATCH),
        "batches": {},
    }

    n_batches_full = len(chunks) // CHUNKS_PER_BATCH  # сколько полных партий по 30
    for ci, chunk in enumerate(chunks):
        batch = ci // CHUNKS_PER_BATCH
        # хвостовые чанки (после последней полной партии) приклеиваем к последней партии,
        # чтобы прогонов было ровно n_batches_full, а не +1 крошечный
        if batch >= n_batches_full and n_batches_full > 0:
            batch = n_batches_full - 1
        fname = f"batch{batch}_chunk{ci:03d}.json"
        with open(os.path.join(CHUNKS_DIR, fname), "w", encoding="utf-8") as f:
            json.dump(chunk, f, ensure_ascii=False, indent=1)
        manifest["batches"].setdefault(str(batch), []).append(fname)

    with open(os.path.join(CHUNKS_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"Партий: {manifest['n_batches']}")
    for b in sorted(manifest["batches"], key=int):
        files = manifest["batches"][b]
        n = sum(len(json.load(open(os.path.join(CHUNKS_DIR, fn), encoding='utf-8'))) for fn in files)
        print(f"  batch {b}: чанков={len(files)}, постов={n}")

if __name__ == "__main__":
    main()
