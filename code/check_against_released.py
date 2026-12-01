"""Compare what the scripts regenerated (outputs/) with the released numbers and tables (data/).

For every registry entry (one number of the paper, keyed by script and key) and every regenerated table that has a
released counterpart, report whether it matches. Numbers match if equal up to 1e-6 (relative) or 1e-9 (absolute);
strings must be identical. Entries that were not regenerated (for example because a step needs post texts or the
inFOM workbooks) are listed as "not regenerated".

Run from the repository root:  python -I code/check_against_released.py
Writes outputs/check_against_released.csv and prints a summary.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "outputs"
PAIRS = [(REPO / "data" / "registry" / "paper", OUT / "registry", REPO / "data" / "tables" / "paper", OUT / "tables"),
         (REPO / "data" / "registry" / "preprint_en", OUT / "registry_en", REPO / "data" / "tables" / "preprint_en", OUT / "tables_en")]


def same(a, b) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if a is None or b is None:
            return a is b
        if math.isnan(a) and math.isnan(b):
            return True
        return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)
    return a == b


def load(f: Path) -> dict:
    out = {}
    if f.exists():
        for line in open(f, encoding="utf-8"):
            it = json.loads(line)
            if it.get("kind") != "рисунок":
                out[it["key"]] = it["value"]
    return out


rows = []
for ref_reg, new_reg, ref_tab, new_tab in PAIRS:
    for f in sorted(ref_reg.glob("*.jsonl")):
        ref, new = load(f), load(new_reg / f.name)
        for k, v in ref.items():
            if not new:
                st = "not regenerated"
            elif k not in new:
                st = "key not regenerated"
            else:
                st = "match" if same(v, new[k]) else "DIFFERS"
            rows.append({"kind": "number", "source": f.stem, "item": k, "released": v, "regenerated": new.get(k), "status": st})
    for f in sorted(ref_tab.glob("*.csv")):
        g = new_tab / f.name
        if not g.exists():
            rows.append({"kind": "table", "source": ref_tab.name, "item": f.name, "released": "", "regenerated": "", "status": "not regenerated"})
            continue
        a, b = pd.read_csv(f), pd.read_csv(g)
        if a.shape != b.shape or list(a.columns) != list(b.columns):
            st = f"DIFFERS (shape {a.shape} vs {b.shape})"
        else:
            num = a.select_dtypes("number").columns
            d = float(np.nanmax(np.abs(a[num].to_numpy(float) - b[num].to_numpy(float)))) if len(num) else 0.0
            obj = [c for c in a.columns if c not in num]
            eq_obj = all((a[c].astype(str) == b[c].astype(str)).all() for c in obj)
            st = "match" if (d <= 1e-6 and eq_obj) else f"DIFFERS (max abs numeric diff {d:.3g}; text columns equal: {eq_obj})"
        rows.append({"kind": "table", "source": ref_tab.name, "item": f.name, "released": "", "regenerated": "", "status": st})

df = pd.DataFrame(rows)
OUT.mkdir(exist_ok=True)
df.to_csv(OUT / "check_against_released.csv", index=False)
summary = df.assign(status=df.status.str.split(" ").str[0]).groupby(["kind", "source", "status"]).size().unstack(fill_value=0)
print(summary.to_string())
bad = df[df.status.str.startswith("DIFFERS")]
if len(bad):
    print("\nDifferences:")
    print(bad.head(40).to_string(index=False))
print(f"\n{(df.status == 'match').sum()} of {len(df)} released items reproduced exactly; details in outputs/check_against_released.csv")
