"""Прогон econom-классификатора (TF-IDF + XGBoost 6-class) на 1.77M уникальных текстов.

Используем уже готовые pymorphy3-леммы из unique_lemmas.parquet (Mystem не нужен —
смок-чек показал хорошие результаты).

Препроцесс:
  - удалить стоп-слова (regex)
  - удалить trash phrases (regex)
  - оставить только русские/латинские/пробелы
  - схлопнуть пробелы

Выход: unique_econom_pred.parquet  (text_hash, econom_class 0-5, p_c0..p_c5, is_econom)
"""
from __future__ import annotations

import pickle
import re
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import xgboost as xgb_lib

warnings.simplefilter("ignore")

ROOT = Path("work/topic_classifier_production")
REPO = Path("/tmp/russian_news_database")
INPUT = ROOT / "unique_lemmas.parquet"
OUTPUT = ROOT / "unique_econom_pred.parquet"

BATCH = 50_000


def main() -> None:
    t_start = time.monotonic()
    print("loading models...")
    tfidf = pickle.load(open(REPO / "models/class_model/tfidf.pkl", "rb"))
    xgb_grid = pickle.load(open(REPO / "models/class_model/xgboost_6classes.pkl", "rb"))
    stop_re = pickle.load(open(REPO / "models/class_model/stop_words.pkl", "rb"))
    trash_re = pickle.load(open(REPO / "models/class_model/trash_phrases.pkl", "rb"))
    booster = xgb_grid.best_estimator_.get_booster()
    n_feat = booster.num_features()
    n_class = 6
    print(f"  loaded in {time.monotonic()-t_start:.1f}s. tfidf vocab={len(tfidf.vocabulary_)}, features={n_feat}, classes={n_class}")

    # компилируем regex один раз
    stop_pat = re.compile(stop_re)
    trash_pat = re.compile(trash_re)
    non_text_pat = re.compile(r'[^A-Za-zА-Яа-яё\s]')
    ws_pat = re.compile(r'\s+')

    def preproc(text):
        if not isinstance(text, str): return ""
        text = stop_pat.sub(" ", text)
        text = trash_pat.sub(" ", text)
        text = non_text_pat.sub("", text)
        return ws_pat.sub(" ", text).strip()

    # схема выхода
    fields = [
        pa.field("text_hash", pa.string()),
        pa.field("econom_class", pa.int8()),
        pa.field("is_econom", pa.int8()),
        pa.field("p_econom", pa.float32()),
    ]
    # сохраним все 6 вероятностей для дальнейших калибровок
    for i in range(n_class):
        fields.append(pa.field(f"p_c{i}", pa.float32()))
    out_schema = pa.schema(fields)

    pf = pq.ParquetFile(INPUT)
    n_total = pf.metadata.num_rows
    print(f"INPUT: {INPUT.name}  rows={n_total:,}  batches of {BATCH:,}")

    done = 0
    t_inf = time.monotonic()
    with pq.ParquetWriter(OUTPUT, out_schema, compression="zstd") as writer:
        for batch_idx, batch in enumerate(pf.iter_batches(batch_size=BATCH)):
            d = batch.to_pydict()
            n = len(d["lemmas"])
            texts = [preproc(l) for l in d["lemmas"]]
            X = tfidf.transform(texts)
            dm = xgb_lib.DMatrix(X)
            proba = booster.predict(dm)
            pred = proba.argmax(axis=1).astype("int8")
            is_econom = (pred == 0).astype("int8")
            cols = {
                "text_hash": d["text_hash"],
                "econom_class": pred,
                "is_econom": is_econom,
                "p_econom": proba[:, 0].astype("float32"),
            }
            for i in range(n_class):
                cols[f"p_c{i}"] = proba[:, i].astype("float32")

            tbl = pa.table(cols, schema=out_schema)
            writer.write_table(tbl)

            done += n
            elapsed = time.monotonic() - t_inf
            rate = done / elapsed if elapsed > 0 else 0
            eta_min = (n_total - done) / rate / 60 if rate > 0 else 0
            print(f"  batch {batch_idx:>3}: {done:>9,}/{n_total:,} ({100*done/n_total:5.2f}%) | "
                  f"{rate:>5,.0f} texts/s | eta {eta_min:5.1f} min | elapsed {elapsed/60:.1f} min", flush=True)

    print(f"\nDONE in {(time.monotonic()-t_start)/60:.1f} min")
    print(f"saved: {OUTPUT} ({OUTPUT.stat().st_size/1e6:.0f} MB)")


if __name__ == "__main__":
    main()
