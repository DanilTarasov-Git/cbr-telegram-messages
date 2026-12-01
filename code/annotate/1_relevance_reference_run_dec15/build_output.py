#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Финальная сборка разметки в parquet + CSV.

Читает:
  - source.parquet            (исходный корпус; pk = индекс строки)
  - chunks/manifest.json      (список чанков = источник правды)
  - results/raw/result_*.json (по одному файлу на чанк)

Пишет:
  - results/annotated.parquet
  - results/annotated.csv      (UTF-8 с BOM, для Excel)
  - results/stats.json

Каждая из 5 тем добавляет 3 колонки:
  tN_relevant  (bool), tN_direction ("+"/"-"/"0"), tN_reasoning (str)
"""
import json, os, sys
from collections import Counter
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "source.parquet")
MANIFEST = os.path.join(BASE, "chunks", "manifest.json")
RAW = os.path.join(BASE, "results", "raw")
OUT_PARQUET = os.path.join(BASE, "results", "annotated.parquet")
OUT_CSV = os.path.join(BASE, "results", "annotated.csv")
OUT_STATS = os.path.join(BASE, "results", "stats.json")

THEMES = ["t1", "t2", "t3", "t4", "t5"]
THEME_LABELS = {
    "t1": "Ставка высокая надолго",
    "t2": "Таргет 4% без вариантов",
    "t3": "Сберегать сейчас выгодно",
    "t4": "Инфляция от перегретого спроса",
    "t5": "Конец массовой льготной ипотеки",
}
VALID_DIR = {"+", "-", "0"}


def norm_dir(d):
    d = str(d).strip()
    if d in ("−", "—", "–"):  # разные тире → минус
        return "-"
    return d if d in VALID_DIR else "0"


def main():
    df = pd.read_parquet(SRC).reset_index(drop=True)
    n_src = len(df)

    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    chunk_files = [f for files in manifest["batches"].values() for f in files]
    # дедуп по имени (на случай артефактов)
    chunk_files = sorted(set(chunk_files))

    expected_pks = set()
    for cf in chunk_files:
        for p in json.load(open(os.path.join(BASE, "chunks", cf), encoding="utf-8")):
            expected_pks.add(int(p["pk"]))

    # читаем результаты строго по manifest
    by_pk = {}
    missing_files, dup_pks = [], []
    for cf in chunk_files:
        rf = os.path.join(RAW, f"result_{cf}")
        if not os.path.exists(rf):
            missing_files.append(cf)
            continue
        for o in json.load(open(rf, encoding="utf-8")):
            pk = int(o["pk"])
            if pk in by_pk:
                dup_pks.append(pk)
            by_pk[pk] = o

    got = set(by_pk)
    missing_pks = expected_pks - got

    if missing_files:
        print(f"[!] Нет result-файлов для чанков ({len(missing_files)}): {missing_files[:10]}...")
    if missing_pks:
        print(f"[!] Не хватает разметки для {len(missing_pks)} постов (pk): "
              f"{sorted(missing_pks)[:20]}...")
    if dup_pks:
        print(f"[!] Дубли pk в результатах ({len(set(dup_pks))} уникальных): "
              f"{sorted(set(dup_pks))[:20]}...")
    if missing_files or missing_pks:
        sys.exit("ОШИБКА: разметка неполная. Добейте недостающие чанки и запустите снова.")

    # строим колонки
    cols = {}
    for t in THEMES:
        cols[f"{t}_relevant"] = []
        cols[f"{t}_direction"] = []
        cols[f"{t}_reasoning"] = []

    annotated_flag = []
    for pk in range(n_src):
        o = by_pk.get(pk)
        if o is None:
            # пост без текста (не размечался) — пустые значения
            annotated_flag.append(False)
            for t in THEMES:
                cols[f"{t}_relevant"].append(pd.NA)
                cols[f"{t}_direction"].append("")
                cols[f"{t}_reasoning"].append("")
            continue
        annotated_flag.append(True)
        for t in THEMES:
            cell = o.get(t, {}) or {}
            rel = bool(cell.get("relevant", False))
            cols[f"{t}_relevant"].append(rel)
            cols[f"{t}_direction"].append(norm_dir(cell.get("direction", "0")) if rel else "0")
            cols[f"{t}_reasoning"].append(str(cell.get("reasoning", "")) if rel else "")

    out = df.copy()
    out["annotated"] = annotated_flag
    for c, vals in cols.items():
        out[c] = vals

    out.to_parquet(OUT_PARQUET, index=False)
    out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    # статистика
    stats = {"n_source_rows": n_src, "n_annotated": int(sum(annotated_flag)), "themes": {}}
    for t in THEMES:
        rel_mask = out[f"{t}_relevant"] == True  # noqa: E712
        dirs = Counter(out.loc[rel_mask, f"{t}_direction"])
        stats["themes"][t] = {
            "label": THEME_LABELS[t],
            "relevant": int(rel_mask.sum()),
            "direction_plus": int(dirs.get("+", 0)),
            "direction_minus": int(dirs.get("-", 0)),
            "direction_zero": int(dirs.get("0", 0)),
        }
    json.dump(stats, open(OUT_STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"OK. Размечено постов: {stats['n_annotated']} / {n_src}")
    print(f"  parquet: {OUT_PARQUET}")
    print(f"  csv:     {OUT_CSV}")
    print("По темам (relevant | + / - / 0):")
    for t in THEMES:
        s = stats["themes"][t]
        print(f"  {t} {s['label']:<34} rel={s['relevant']:<5} "
              f"+{s['direction_plus']} -{s['direction_minus']} 0{s['direction_zero']}")


if __name__ == "__main__":
    main()
