#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Подготовка чанков для разметки НАПРАВЛЕНИЯ (+/-) постов по 5 темам ЦБ.

Особенность этого прогона:
- На вход идут ТОЛЬКО релевантные посты (relevant==1) из исходного корпуса.
- Для каждого поста релевантность ПО ТЕМАМ уже известна (флаги t1_relevant..t5_relevant).
- Агент НЕ переопределяет релевантность: он только ставит направление (+/-) для тех тем,
  что отмечены флагом. Темы передаются ему в самом чанке (поле "themes").

- pk = индекс строки в source.parquet (0..N-1) — гарантирует склейку 1-в-1.
- Бьём на партии по 50 чанков, в каждом чанке по 20 постов (последние меньше).
- Пишет chunks/batch{B}_chunk{NNN}.json — список {pk, message, themes:[...]}.
- Пишет chunks/manifest.json.
"""
import json, os
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "source.parquet")
CHUNKS_DIR = os.path.join(BASE, "chunks")

POSTS_PER_CHUNK = 20
CHUNKS_PER_BATCH = 50
THEMES = ["t1", "t2", "t3", "t4", "t5"]


def main():
    df = pd.read_parquet(SRC).reset_index(drop=True)
    df["__pk"] = df.index

    posts = []
    for _, r in df.iterrows():
        themes = [t for t in THEMES if bool(r[f"{t}_relevant"])]
        if not themes:
            # релевантный пост без единого флага темы — пропускаем (нечего размечать)
            continue
        posts.append({
            "pk": int(r["__pk"]),
            "message": str(r["text"]),
            "themes": themes,
        })

    print(f"Строк в source.parquet: {len(df)}")
    print(f"Постов с хотя бы одной отмеченной темой (размечаем): {len(posts)}")

    chunks = [posts[i:i + POSTS_PER_CHUNK] for i in range(0, len(posts), POSTS_PER_CHUNK)]
    print(f"Всего чанков (по {POSTS_PER_CHUNK}): {len(chunks)}")

    manifest = {
        "posts_per_chunk": POSTS_PER_CHUNK,
        "chunks_per_batch": CHUNKS_PER_BATCH,
        "n_posts": len(posts),
        "n_chunks": len(chunks),
        "n_batches": 0,
        "batches": {},
    }

    n_full = len(chunks) // CHUNKS_PER_BATCH
    remainder = len(chunks) - n_full * CHUNKS_PER_BATCH
    glue_tail = 0 < remainder < (CHUNKS_PER_BATCH // 2)
    for ci, chunk in enumerate(chunks):
        batch = ci // CHUNKS_PER_BATCH
        if glue_tail and batch >= n_full:
            batch = n_full - 1
        fname = f"batch{batch}_chunk{ci:03d}.json"
        with open(os.path.join(CHUNKS_DIR, fname), "w", encoding="utf-8") as f:
            json.dump(chunk, f, ensure_ascii=False, indent=1)
        manifest["batches"].setdefault(str(batch), []).append(fname)

    manifest["n_batches"] = len(manifest["batches"])
    with open(os.path.join(CHUNKS_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"Партий: {manifest['n_batches']}")
    for b in sorted(manifest["batches"], key=int):
        files = manifest["batches"][b]
        n = sum(len(json.load(open(os.path.join(CHUNKS_DIR, fn), encoding="utf-8"))) for fn in files)
        print(f"  batch {b}: чанков={len(files)}, постов={n}")


if __name__ == "__main__":
    main()
