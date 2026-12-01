#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Применение вердиктов ревизии t1/t4 к разметке.

- Читает source.parquet и все results/raw/result_*.json (вердикты keep/drop по t1/t4).
- drop → tK_relevant=False и tK_direction='' (направление по отменённой теме обнуляется).
- keep → без изменений.
- t2/t3/t5 и их направления не трогаются.
- Пишет results/annotated_revised.parquet (+ CSV) и results/revise_stats.json.
"""
import json, os, sys
from collections import Counter
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "source.parquet")
MANIFEST = os.path.join(BASE, "chunks", "manifest.json")
RAW = os.path.join(BASE, "results", "raw")
OUT_P = os.path.join(BASE, "results", "annotated_revised.parquet")
OUT_C = os.path.join(BASE, "results", "annotated_revised.csv")
OUT_S = os.path.join(BASE, "results", "revise_stats.json")

def main():
    df = pd.read_parquet(SRC).reset_index(drop=True)
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    REV = manifest["revise"]  # ["t1","t4"]
    chunk_files = sorted({f for fs in manifest["batches"].values() for f in fs})

    # ожидаемые (pk, тема) к ревизии
    expected = set()
    for cf in chunk_files:
        for p in json.load(open(os.path.join(BASE, "chunks", cf), encoding="utf-8")):
            for t in p["check"]:
                expected.add((int(p["pk"]), t))

    verdicts = {}
    missing_files = []
    for cf in chunk_files:
        rf = os.path.join(RAW, f"result_{cf}")
        if not os.path.exists(rf):
            missing_files.append(cf); continue
        for o in json.load(open(rf, encoding="utf-8")):
            pk = int(o["pk"])
            for t in REV:
                if t in o and isinstance(o[t], dict) and "verdict" in o[t]:
                    verdicts[(pk, t)] = o[t]["verdict"]

    missing = expected - set(verdicts)
    if missing_files:
        print(f"[!] нет result-файлов: {len(missing_files)} {missing_files[:6]}")
    if missing:
        print(f"[!] нет вердикта для {len(missing)} (pk,тема): {sorted(missing)[:15]}")
    if missing_files or missing:
        sys.exit("ОШИБКА: ревизия неполная. Добей недостающие чанки и запусти снова.")

    out = df.copy()
    stats = {"revise": REV, "themes": {}}
    for t in REV:
        keep = drop = 0
        for pk in range(len(out)):
            if (pk, t) not in verdicts:
                continue
            if verdicts[(pk, t)] == "drop":
                out.at[pk, f"{t}_relevant"] = False
                if f"{t}_direction" in out.columns:
                    out.at[pk, f"{t}_direction"] = ""
                drop += 1
            else:
                keep += 1
        before = int((df[f"{t}_relevant"] == True).sum())
        after = int((out[f"{t}_relevant"] == True).sum())
        stats["themes"][t] = {"было_relevant": before, "стало_relevant": after,
                              "keep": keep, "drop": drop,
                              "drop_rate": round(drop/(keep+drop), 3) if keep+drop else 0}

    out.to_parquet(OUT_P, index=False)
    out.to_csv(OUT_C, index=False, encoding="utf-8-sig")
    json.dump(stats, open(OUT_S, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print("OK. Ревизия применена.")
    for t in REV:
        s = stats["themes"][t]
        print(f"  {t}: было {s['было_relevant']} → стало {s['стало_relevant']} "
              f"(keep {s['keep']}, drop {s['drop']}, отсев {s['drop_rate']*100:.0f}%)")
    print(f"  parquet: {OUT_P}")

if __name__ == "__main__":
    main()
