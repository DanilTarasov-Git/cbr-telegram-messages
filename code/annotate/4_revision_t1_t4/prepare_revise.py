#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Подготовка чанков для РЕВИЗИИ релевантности t1/t4 поверх готовой разметки.

- Читает source.parquet (готовая разметка: t1_relevant..t5_relevant, *_direction, reasoning).
- pk = индекс строки исходного parquet.
- Отбирает посты, где t1_relevant==True ИЛИ t4_relevant==True (только подозрительные).
- В каждый объект чанка кладёт:
    pk, message, check: ["t1"]/["t4"]/["t1","t4"] — какие темы модель пометила и надо проверить.
- Чанки по 20, партии по 50 чанков (хвост<половины приклеивается). Пишет manifest.
"""
import json, os
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "source.parquet")
CHUNKS = os.path.join(BASE, "chunks")
POSTS_PER_CHUNK = 20
CHUNKS_PER_BATCH = 50
REVISE = ["t1", "t4"]

def main():
    df = pd.read_parquet(SRC).reset_index(drop=True)
    posts = []
    for i, r in df.iterrows():
        check = [t for t in REVISE if r.get(f"{t}_relevant") == True]
        if not check:
            continue
        posts.append({"pk": int(i), "message": str(r["text"]), "check": check})
    print(f"Всего строк: {len(df)}")
    print(f"Постов на ревизию (t1 или t4): {len(posts)}")
    print(f"  из них с t1: {sum('t1' in p['check'] for p in posts)}")
    print(f"  из них с t4: {sum('t4' in p['check'] for p in posts)}")

    chunks = [posts[i:i+POSTS_PER_CHUNK] for i in range(0, len(posts), POSTS_PER_CHUNK)]
    manifest = {"posts_per_chunk": POSTS_PER_CHUNK, "chunks_per_batch": CHUNKS_PER_BATCH,
                "n_posts": len(posts), "n_chunks": len(chunks), "revise": REVISE,
                "n_batches": 0, "batches": {}}
    n_full = len(chunks)//CHUNKS_PER_BATCH
    rem = len(chunks)-n_full*CHUNKS_PER_BATCH
    glue = 0 < rem < CHUNKS_PER_BATCH//2
    for ci, ch in enumerate(chunks):
        b = ci//CHUNKS_PER_BATCH
        if glue and b >= n_full and n_full > 0: b = n_full-1
        fn = f"batch{b}_chunk{ci:03d}.json"
        json.dump(ch, open(os.path.join(CHUNKS, fn), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        manifest["batches"].setdefault(str(b), []).append(fn)
    manifest["n_batches"] = len(manifest["batches"])
    json.dump(manifest, open(os.path.join(CHUNKS, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Чанков: {len(chunks)} | партий: {manifest['n_batches']}")
    for b in sorted(manifest["batches"], key=int):
        print(f"  batch {b}: {len(manifest['batches'][b])} чанков")

if __name__ == "__main__":
    main()
