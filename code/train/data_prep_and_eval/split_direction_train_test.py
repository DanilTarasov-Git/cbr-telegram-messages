"""Train/test сплит для задачи НАПРАВЛЕНИЯ (+/-) по 5 темам.

Вход:  cbr_direction_sonnet_clean/results/annotated_direct_revised.parquet (5257; ревизия t1/t4 учтена)
Берём только relevant=1 (3433 поста). У каждого поста — направления t1..t5_direction ∈ {'', '+', '-'},
непустые ровно для релевантных тем (нейтрального класса нет).

Стратификация по КОМБИНАЦИИ направлений (5-кортеж из {'', '+', '-'}). Это сохраняет одновременно:
  - какие темы релевантны (распределение тем),
  - баланс направлений +/- внутри каждой темы,
  - совместную встречаемость.
Из каждой комбинации в тест берём round(20%) (seed=42), остальное в train.

Выход: bert_direction_corpus/{direction_full,direction_train,direction_test}.parquet
"""
from __future__ import annotations
import pandas as pd, numpy as np, os
from pathlib import Path

DL = Path("work")
SRC = DL / "cbr_direction_sonnet_clean/results/annotated_direct_revised.parquet"
OUTDIR = DL / "bert_direction_corpus"
D = [f"t{i}_direction" for i in range(1, 6)]
T = [f"t{i}_relevant" for i in range(1, 6)]
SEED = 42
TEST_FRAC = 0.20
DROP = ["orig_row"]   # устаревший индекс из инструмента разметки


def main():
    OUTDIR.mkdir(exist_ok=True)
    raw = pd.read_parquet(SRC)
    df = raw[raw["relevant"] == 1].copy().reset_index(drop=True)
    df = df.drop(columns=[c for c in DROP if c in df.columns])
    n = len(df)
    for c in D:
        df[c] = df[c].astype(str)

    combo = df[D].agg("|".join, axis=1)
    test_idx = []
    for c, grp in df.groupby(combo):
        k = int(round(TEST_FRAC * len(grp)))
        if k > 0:
            test_idx.extend(grp.sample(n=k, random_state=SEED).index.tolist())
    test_idx = set(test_idx)

    df["_split"] = np.where(df.index.isin(test_idx), "test", "train")
    train = df[df["_split"] == "train"].drop(columns="_split").reset_index(drop=True)
    test = df[df["_split"] == "test"].drop(columns="_split").reset_index(drop=True)

    full_out = OUTDIR / "direction_full.parquet"
    tr_out = OUTDIR / "direction_train.parquet"
    te_out = OUTDIR / "direction_test.parquet"
    df.drop(columns="_split").to_parquet(full_out, index=False, compression="zstd")
    train.to_parquet(tr_out, index=False, compression="zstd")
    test.to_parquet(te_out, index=False, compression="zstd")

    # ── verification ──
    print(f"relevant=1 всего: {n:,}")
    print(f"{'set':<8}{'постов':>9}{'доля':>8}")
    for nm, d in [("FULL", df), ("train", train), ("test", test)]:
        print(f"{nm:<8}{len(d):>9,}{100*len(d)/n:>7.2f}%")

    print(f"\nБАЛАНС КЛАССОВ (направление по темам), % от всех постов:")
    print(f"{'класс':<16}{'full %':>9}{'train %':>9}{'test %':>9}{'full n':>8}{'test n':>8}")
    for i, d in enumerate(D, 1):
        for sign in ("+", "-"):
            f_ = 100*(df[d] == sign).mean(); tr = 100*(train[d] == sign).mean(); te = 100*(test[d] == sign).mean()
            fn = int((df[d] == sign).sum()); tn = int((test[d] == sign).sum())
            print(f"t{i}_{sign:<13}{f_:>8.3f}%{tr:>8.3f}%{te:>8.3f}%{fn:>8}{tn:>8}")

    print(f"\nдоля + среди релевантных по теме (направленность темы):")
    print(f"{'тема':<8}{'full':>8}{'train':>8}{'test':>8}")
    for i, d in enumerate(D, 1):
        def pshare(x):
            rel = x[d] != ""
            return 100*((x[d] == "+") & rel).sum()/max(1, rel.sum())
        print(f"t{i:<7}{pshare(df):>7.1f}%{pshare(train):>7.1f}%{pshare(test):>7.1f}%")

    print("\nintegrity:")
    print(f"  train+test = {len(train)+len(test):,} (== {n:,}: {len(train)+len(test)==n})")
    overlap = set(zip(train.channel_id, train.message_id)) & set(zip(test.channel_id, test.message_id))
    print(f"  пересечение train/test по ключу: {len(overlap)}")
    print(f"  все relevant=1: full={int((df['relevant']==1).all())} train={int((train['relevant']==1).all())} test={int((test['relevant']==1).all())}")
    print(f"  saved -> {OUTDIR}/")
    for p in (full_out, tr_out, te_out):
        print(f"    {p.name} ({os.path.getsize(p)/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
