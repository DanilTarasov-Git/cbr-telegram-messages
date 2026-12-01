"""Шаг 4. Нормализованные тексты и эмбеддинги всех постов.

Нормализация (для дословных и близких копий): убраны ссылки, упоминания, хэштеги, эмодзи,
пунктуация, регистр, лишние пробелы, цифры сохранены. Считаем хеш нормализованного текста
и число слов.

Эмбеддинги: модель cointegrated/rubert-tiny2 (312 измерений), для всех постов с текстом
не короче 8 слов после нормализации; текст перед кодированием обрезан до 1 000 символов.
Выход:
  результаты/промежуточные/тексты_норм.parquet — ключи, нормализованный текст, хеш, слова
  результаты/промежуточные/эмбеддинги.npy (float16) + эмбеддинги_индекс.parquet
"""
from __future__ import annotations

import hashlib
import re
import sys
import time

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from common import FULL, TMP, fmt, log, register, reset_registry_for

SCRIPT = "04_normalization_and_embeddings.py"
ONLY_NORM = "--only-norm" in sys.argv

URL = re.compile(r"(https?://\S+|www\.\S+|t\.me/\S+|telegram\.me/\S+)", re.I)
MENT = re.compile(r"@[A-Za-z0-9_]+")
HASH = re.compile(r"#\w+")
EMOJI = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F900-\U0001F9FF⬀-⯿️‍⌀-⏿←-⇿■-◿✀-➿⤀-⥿〰〽㊗㊙©®™ℹ‼⁉]")
PUNCT = re.compile(r"[^\w\s]", re.U)
WS = re.compile(r"\s+")


def normalize(t: str) -> str:
    if not t:
        return ""
    t = URL.sub(" ", t)
    t = MENT.sub(" ", t)
    t = HASH.sub(" ", t)
    t = EMOJI.sub(" ", t)
    t = t.replace("ё", "е").replace("Ё", "Е").lower()
    t = PUNCT.sub(" ", t)
    t = t.replace("_", " ")
    return WS.sub(" ", t).strip()


def main():
    reset_registry_for(SCRIPT)
    t0 = time.time()
    full = pq.read_table(FULL, columns=["channel_id", "message_id", "source_file", "post_date", "text", "views"]).to_pandas()
    full["norm"] = full.text.fillna("").map(normalize)
    full["n_words"] = full.norm.str.count(" ") + (full.norm.str.len() > 0).astype(int)
    full["norm_hash"] = full.norm.map(lambda s: hashlib.md5(s.encode()).hexdigest() if s else None)
    out = full[["channel_id", "message_id", "source_file", "post_date", "views", "n_words", "norm_hash", "norm"]]
    out.to_parquet(TMP / "тексты_норм.parquet", index=False)
    register(SCRIPT, "файл", TMP / "тексты_норм.parquet", "нормализованные тексты, их хеши и число слов")
    log(f"нормализация: {fmt(len(out))} постов, с 8+ словами {fmt(int((out.n_words >= 8).sum()))}, {time.time()-t0:.0f} с")
    if ONLY_NORM:
        return

    import torch
    from sentence_transformers import SentenceTransformer
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    model = SentenceTransformer("cointegrated/rubert-tiny2", device=dev)
    model.max_seq_length = 256
    mask = out.n_words >= 8
    texts = full.loc[mask, "text"].fillna("").map(lambda s: URL.sub(" ", s)[:1000]).tolist()
    idx = out.loc[mask, ["channel_id", "message_id", "source_file", "post_date"]].reset_index(drop=True)
    log(f"эмбеддинги: {fmt(len(texts))} текстов на {dev}")
    embs = np.zeros((len(texts), 312), dtype=np.float16)
    B = 4096
    t0 = time.time()
    for i in range(0, len(texts), B):
        e = model.encode(texts[i:i + B], batch_size=256, show_progress_bar=False, normalize_embeddings=True, convert_to_numpy=True)
        embs[i:i + B] = e.astype(np.float16)
        if (i // B) % 10 == 0:
            log(f"  {fmt(i)} / {fmt(len(texts))}, {time.time()-t0:.0f} с")
    np.save(TMP / "эмбеддинги.npy", embs)
    idx.to_parquet(TMP / "эмбеддинги_индекс.parquet", index=False)
    register(SCRIPT, "файл", TMP / "эмбеддинги.npy", "эмбеддинги rubert-tiny2 (нормированные, float16) постов с 8+ словами")
    register(SCRIPT, "число", TMP / "эмбеддинги.npy", "постов с эмбеддингом", int(len(idx)))
    log("готово", time.time() - t0)


if __name__ == "__main__":
    main()
