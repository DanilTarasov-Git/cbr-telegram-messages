"""
CLI-обёртка для классификации файла с постами.

Использование:
    # CSV с колонкой 'text':
    python predict.py --input my_posts.csv --output labeled.csv

    # Указать имя текстовой колонки:
    python predict.py --input data.parquet --text-col message --output out.parquet

    # Сохранить также сырые scores (для анализа):
    python predict.py --input data.csv --output out.csv --save-scores

    # Если тексты УЖЕ лемматизированы (skip pymorphy3):
    python predict.py --input lemmas.csv --text-col lemmas --already-lemmatized

Поддерживаемые форматы: .csv, .parquet, .tsv, .xlsx (читается; пишется в .csv или .parquet).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

# Добавляем src/ в путь, чтобы import src.predictor работал когда запускаешь python predict.py
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.predictor import TopicClassifier, ALLOWED_TOPICS


def read_any(path: Path, text_col: str) -> pd.DataFrame:
    """Прочитать файл любого поддерживаемого формата."""
    s = path.suffix.lower()
    if s == ".csv":
        df = pd.read_csv(path)
    elif s == ".tsv":
        df = pd.read_csv(path, sep="\t")
    elif s == ".parquet":
        df = pd.read_parquet(path)
    elif s == ".xlsx":
        df = pd.read_excel(path)
    else:
        raise ValueError(f"Unsupported input format: {s}")
    if text_col not in df.columns:
        raise ValueError(
            f"Column '{text_col}' not found in {path}. "
            f"Available: {df.columns.tolist()}"
        )
    return df


def write_any(df: pd.DataFrame, path: Path) -> None:
    """Записать DataFrame в csv/parquet."""
    s = path.suffix.lower()
    if s == ".csv":
        df.to_csv(path, index=False)
    elif s == ".parquet":
        df.to_parquet(path, index=False)
    elif s == ".tsv":
        df.to_csv(path, index=False, sep="\t")
    else:
        raise ValueError(f"Unsupported output format: {s}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", "-i", required=True, type=Path, help="Файл с постами (.csv/.parquet/.tsv/.xlsx)")
    p.add_argument("--output", "-o", required=True, type=Path, help="Куда писать результат (.csv/.parquet)")
    p.add_argument("--text-col", "-c", default="text", help="Имя колонки с текстом (default: text)")
    p.add_argument(
        "--already-lemmatized", "-L", action="store_true",
        help="Пропустить лемматизацию (тексты уже прошли pymorphy3)"
    )
    p.add_argument(
        "--save-scores", "-s", action="store_true",
        help="Сохранить и сырые scores (8 дополнительных колонок score_<topic>)"
    )
    p.add_argument(
        "--model", "-m", default=None, type=Path,
        help="Путь к mixture (default: models/final_mixture.joblib)"
    )
    p.add_argument("--verbose", "-v", action="store_true", help="Подробный лог")
    args = p.parse_args()

    print(f"Reading {args.input} ...", flush=True)
    df = read_any(args.input, args.text_col)
    print(f"  {len(df)} rows loaded", flush=True)

    print("Loading classifier (this takes ~5-10 seconds and ~500 MB RAM)...", flush=True)
    t0 = time.time()
    clf = TopicClassifier(model_path=args.model)
    print(f"  loaded in {time.time()-t0:.1f}s, topics: {clf.topics}", flush=True)

    print("Predicting...", flush=True)
    t0 = time.time()
    preds = clf.predict_many(
        df[args.text_col].astype(str).tolist(),
        already_lemmatized=args.already_lemmatized,
        verbose=args.verbose,
    )
    print(f"  done in {time.time()-t0:.1f}s ({len(df)/max(time.time()-t0,0.001):.0f} posts/sec)", flush=True)

    # Объединить с исходным df
    out = df.copy().reset_index(drop=True)
    for topic in clf.topics:
        # Префиксуем колонки 'topic_' чтобы не конфликтовать с возможными существующими колонками
        out[f"topic_{topic}"] = preds[topic].values

    if args.save_scores:
        print("Computing decision scores...", flush=True)
        scores = clf.decision_scores(
            df[args.text_col].astype(str).tolist(),
            already_lemmatized=args.already_lemmatized,
        )
        for topic, sc in scores.items():
            out[f"score_{topic}"] = sc

    print(f"Writing {args.output} ...", flush=True)
    write_any(out, args.output)
    print(f"  saved {len(out)} rows × {len(out.columns)} cols", flush=True)

    # Краткая статистика по предсказаниям
    print("\nDistribution of predicted labels:")
    for topic in clf.topics:
        n_pos = int(out[f"topic_{topic}"].sum())
        pct = 100 * n_pos / len(out)
        print(f"  {topic:<33} {n_pos:>5}  ({pct:>5.1f}%)")


if __name__ == "__main__":
    main()
