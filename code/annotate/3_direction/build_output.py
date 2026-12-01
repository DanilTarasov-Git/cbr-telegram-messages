#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Финальная сборка разметки НАПРАВЛЕНИЯ в parquet + CSV.

Читает:
  - source.parquet            (релевантные посты; pk = индекс строки)
  - chunks/manifest.json      (список чанков = источник правды)
  - results/raw/result_*.json (по одному файлу на чанк)

Пишет:
  - results/annotated.parquet
  - results/annotated.csv      (UTF-8 с BOM, для Excel)
  - results/stats.json

Релевантность по темам уже была дана во входе (t1_relevant..t5_relevant) и не меняется.
Добавляются колонки:
  tN_direction  ("+"/"-"/"" — пусто, если тема не была отмечена релевантной)
  direction_reasoning (str — одно общее рассуждение на пост)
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
VALID_DIR = {"+", "-"}


def norm_dir(d):
    d = str(d).strip()
    if d in ("−", "—", "–"):  # разные тире → минус
        return "-"
    return d if d in VALID_DIR else ""


def main():
    df = pd.read_parquet(SRC).reset_index(drop=True)
    n_src = len(df)

    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    chunk_files = sorted({f for files in manifest["batches"].values() for f in files})

    # ожидаемые pk и какие темы у каждого pk были отмечены релевантными
    expected_themes = {}
    for cf in chunk_files:
        for p in json.load(open(os.path.join(BASE, "chunks", cf), encoding="utf-8")):
            expected_themes[int(p["pk"])] = list(p["themes"])
    expected_pks = set(expected_themes)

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

    dir_cols = {f"{t}_direction": [] for t in THEMES}
    reasoning_col = []
    bad_cells = 0  # тема отмечена релевантной, но агент не дал валидного +/-

    for pk in range(n_src):
        o = by_pk.get(pk)
        flagged = set(expected_themes.get(pk, []))
        if o is None:
            # пост без единой темы (в разметку не попал)
            for t in THEMES:
                dir_cols[f"{t}_direction"].append("")
            reasoning_col.append("")
            continue
        reasoning_col.append(str(o.get("reasoning", "")))
        dirs = o.get("directions", {}) or {}
        for t in THEMES:
            if t in flagged:
                d = norm_dir(dirs.get(t, ""))
                if d == "":
                    bad_cells += 1
                dir_cols[f"{t}_direction"].append(d)
            else:
                dir_cols[f"{t}_direction"].append("")

    out = df.copy()
    out["direction_reasoning"] = reasoning_col
    for c, vals in dir_cols.items():
        out[c] = vals

    out.to_parquet(OUT_PARQUET, index=False)
    out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    stats = {"n_source_rows": n_src, "bad_cells_no_direction": bad_cells, "themes": {}}
    for t in THEMES:
        flagged_mask = out[f"{t}_relevant"] == True  # noqa: E712
        dirs = Counter(out.loc[flagged_mask, f"{t}_direction"])
        stats["themes"][t] = {
            "label": THEME_LABELS[t],
            "relevant": int(flagged_mask.sum()),
            "direction_plus": int(dirs.get("+", 0)),
            "direction_minus": int(dirs.get("-", 0)),
            "direction_empty": int(dirs.get("", 0)),
        }
    json.dump(stats, open(OUT_STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"OK. Постов в выходе: {n_src}")
    if bad_cells:
        print(f"[!] Ячеек 'тема релевантна, но направление пустое': {bad_cells}")
    print(f"  parquet: {OUT_PARQUET}")
    print(f"  csv:     {OUT_CSV}")
    print("По темам (relevant | + / -):")
    for t in THEMES:
        s = stats["themes"][t]
        print(f"  {t} {s['label']:<34} rel={s['relevant']:<5} "
              f"+{s['direction_plus']} -{s['direction_minus']} (пусто {s['direction_empty']})")


if __name__ == "__main__":
    main()
