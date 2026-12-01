#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Сборка rel-only разметки в parquet + CSV (скилл corpus-markup, N тем).

Число и ключи тем берёт из chunks/manifest.json (поле "themes": ["t1", ..., "tN"]).
Схема результата подагента: [{pk, reasoning, t1..tN (bool)}]
Выход: исходные колонки + tK_relevant (bool) + reasoning + annotated.
"""
import json, os, sys
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "source.parquet")
MANIFEST = os.path.join(BASE, "chunks", "manifest.json")
RAW = os.path.join(BASE, "results", "raw")
OUT_PARQUET = os.path.join(BASE, "results", "annotated.parquet")
OUT_CSV = os.path.join(BASE, "results", "annotated.csv")
OUT_STATS = os.path.join(BASE, "results", "stats.json")


def main():
    df = pd.read_parquet(SRC).reset_index(drop=True)
    n_src = len(df)
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    themes = manifest["themes"]
    chunk_files = sorted({f for files in manifest["batches"].values() for f in files})

    expected_pks = set()
    for cf in chunk_files:
        for p in json.load(open(os.path.join(BASE, "chunks", cf), encoding="utf-8")):
            expected_pks.add(int(p["pk"]))

    by_pk = {}
    missing_files, dup = [], []
    for cf in chunk_files:
        rf = os.path.join(RAW, f"result_{cf}")
        if not os.path.exists(rf):
            missing_files.append(cf); continue
        for o in json.load(open(rf, encoding="utf-8")):
            pk = int(o["pk"])
            if pk in by_pk: dup.append(pk)
            by_pk[pk] = o

    missing_pks = expected_pks - set(by_pk)
    if missing_files:
        print(f"[!] нет result-файлов: {len(missing_files)} {missing_files[:8]}")
    if missing_pks:
        print(f"[!] не хватает разметки для {len(missing_pks)} постов: {sorted(missing_pks)[:15]}")
    if dup:
        print(f"[!] дубли pk: {len(set(dup))}")
    if missing_files or missing_pks:
        sys.exit("ОШИБКА: разметка неполная.")

    cols = {f"{t}_relevant": [] for t in themes}
    cols["reasoning"] = []
    annotated = []
    for pk in range(n_src):
        o = by_pk.get(pk)
        if o is None:
            annotated.append(False)
            for t in themes: cols[f"{t}_relevant"].append(pd.NA)
            cols["reasoning"].append("")
            continue
        annotated.append(True)
        for t in themes:
            cols[f"{t}_relevant"].append(bool(o.get(t, False)))
        cols["reasoning"].append(str(o.get("reasoning", "")))

    out = df.copy()
    out["annotated"] = annotated
    for t in themes:
        out[f"{t}_relevant"] = cols[f"{t}_relevant"]
    out["reasoning"] = cols["reasoning"]

    out.to_parquet(OUT_PARQUET, index=False)
    out.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    stats = {"n_source_rows": n_src, "n_annotated": int(sum(annotated)), "themes": {}}
    for t in themes:
        stats["themes"][t] = {"relevant": int((out[f"{t}_relevant"] == True).sum())}
    json.dump(stats, open(OUT_STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(f"OK. размечено {stats['n_annotated']} / {n_src}")
    for t in themes:
        print(f"  {t} relevant={stats['themes'][t]['relevant']}")


if __name__ == "__main__":
    main()
