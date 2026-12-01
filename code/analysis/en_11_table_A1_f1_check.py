# Preprint check (second version, closed computation 5). Runs on the released data of this repository. Original file: код/11_table_A1_F1_check.py
"""Закрытое вычисление 5 второй версии. Проверка столбца F1 таблицы A1 (согласие прогонов разметчиков с эталонным
прогоном Opus на срезе 15 декабря 2023, 6 007 постов) по исходным файлам прогонов в
ЦБ_Telegram/2_подготовка_данных/3_LLM_разметка/2_заседание_2023-12-15_сравнение_моделей/ (только чтение).
Сохранённый comparison_all.csv даёт P, R и F1 релевантности и F1 направления без указания агрегации; в трёх строках
F1 не равен 2PR/(P+R) от показанных P и R. Здесь для каждого прогона считаются несколько агрегаций и отмечается,
какая воспроизводит сохранённые числа:
  post: пост релевантен, если релевантен хотя бы по одному посылу (P, R, F1 на уровне постов);
  pair_micro: пары пост × посыл, микроусреднение;
  pair_macro: F1 по каждому посылу, среднее по пяти посылам (P и R тоже макро);
направление: на парах, релевантных в обоих прогонах, F1 класса «+», макро-F1 по классам (+, −, 0) и точность; и вариант,
  воспроизводящий сохранённый столбец (найден по файлам metrics_vs_opus.csv прогонов): для каждого посыла трёхклассовая
  макро-F1 (+, −, 0) на парах, релевантных в эталоне Opus, где нерелевантное предсказание считается классом 0, затем среднее по пяти посылам.
Выход: результаты/11_A1_F1_check.csv, реестр 11_table_A1_F1_check.jsonl.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("11_table_A1_F1_check")
BASE = prj.DATA / "labeler_runs"  # repository: NOT redistributed (the run files carry post texts); the output table is released in data/tables/preprint_en/11_A1_F1_check.csv
if not BASE.exists():
    print("[en_11] labeler run files are not in the repository (they contain post texts); skipping, released table: data/tables/preprint_en/11_A1_F1_check.csv")
    raise SystemExit(0)
RUNS = [("Sonnet", "cbr_dec15_perception_sonnet"), ("Sonnet, clean", "cbr_dec15_perception_sonnet_clean"),
        ("Haiku", "cbr_dec15_perception_haiku"), ("Haiku with reasoning", "cbr_dec15_perception_haiku_cot"),
        ("Haiku with reasoning, narrow", "cbr_dec15_perception_haiku_cot_narrow")]
stored = pd.read_csv(BASE / "cbr_dec15_perception_sonnet_clean" / "results" / "comparison_all.csv", encoding="utf-8-sig")
stored.index = [r[0] for r in RUNS]
keys = ["channel_id", "message_id"]
T = ["t1", "t2", "t3", "t4", "t5"]


def load(run):
    a = pd.read_parquet(BASE / run / "results" / "annotated.parquet")
    a = a[a.annotated == True]  # noqa: E712
    cols = keys + [f"{t}_relevant" for t in T] + [f"{t}_direction" for t in T]
    return a[cols].copy()


def prf(tp, fp, fn):
    P = tp / (tp + fp) if tp + fp else 0.0; R = tp / (tp + fn) if tp + fn else 0.0
    return P, R, (2 * P * R / (P + R) if P + R else 0.0)


bench = load("cbr_dec15_perception")
rows = []
for name, run in RUNS:
    x = load(run).merge(bench, on=keys, suffixes=("", "_b"), validate="one_to_one")
    rec = {"run": name, "n_posts": len(x)}
    # post level
    any_r = x[[f"{t}_relevant" for t in T]].any(axis=1); any_b = x[[f"{t}_relevant_b" for t in T]].any(axis=1)
    P, R, F = prf(int((any_r & any_b).sum()), int((any_r & ~any_b).sum()), int((~any_r & any_b).sum()))
    rec.update({"post_P": P, "post_R": R, "post_F1": F})
    # pair micro and macro
    tp = fp = fn = 0; f1s = []; ps = []; rs = []
    for t in T:
        r = x[f"{t}_relevant"].astype(bool); b = x[f"{t}_relevant_b"].astype(bool)
        a1, a2, a3 = int((r & b).sum()), int((r & ~b).sum()), int((~r & b).sum())
        tp += a1; fp += a2; fn += a3
        pp, rr, ff = prf(a1, a2, a3); f1s.append(ff); ps.append(pp); rs.append(rr)
    P, R, F = prf(tp, fp, fn)
    rec.update({"pair_micro_P": P, "pair_micro_R": R, "pair_micro_F1": F,
                "pair_macro_P": float(np.mean(ps)), "pair_macro_R": float(np.mean(rs)), "pair_macro_F1": float(np.mean(f1s))})
    # direction on pairs relevant in both runs
    yt = []; yp = []
    for t in T:
        m = x[f"{t}_relevant"].astype(bool) & x[f"{t}_relevant_b"].astype(bool)
        yt += list(x.loc[m, f"{t}_direction_b"].astype(str)); yp += list(x.loc[m, f"{t}_direction"].astype(str))
    yt = pd.Series(yt); yp = pd.Series(yp)
    rec["dir_pairs_both_relevant"] = int(len(yt))
    rec["dir_accuracy"] = float((yt == yp).mean()) if len(yt) else None
    f1c = {}
    for c in ["+", "-", "0"]:
        f1c[c] = prf(int(((yp == c) & (yt == c)).sum()), int(((yp == c) & (yt != c)).sum()), int(((yp != c) & (yt == c)).sum()))[2]
    rec["dir_F1_plus"] = f1c["+"]; rec["dir_F1_minus"] = f1c["-"]; rec["dir_macroF1_3cls"] = float(np.mean([f1c["+"], f1c["-"], f1c["0"]]))
    rec["dir_macroF1_2cls"] = float(np.mean([f1c["+"], f1c["-"]]))
    # direction on pairs relevant in the benchmark (missed pairs count as errors), 3-class macro
    yt2 = []; yp2 = []
    for t in T:
        m = x[f"{t}_relevant_b"].astype(bool)
        yt2 += list(x.loc[m, f"{t}_direction_b"].astype(str)); yp2 += list(np.where(x.loc[m, f"{t}_relevant"].astype(bool), x.loc[m, f"{t}_direction"].astype(str), "none"))
    yt2 = pd.Series(yt2); yp2 = pd.Series(yp2)
    f1b = [prf(int(((yp2 == c) & (yt2 == c)).sum()), int(((yp2 == c) & (yt2 != c)).sum()), int(((yp2 != c) & (yt2 == c)).sum()))[2] for c in ["+", "-", "0"]]
    rec["dir_macroF1_3cls_bench_pairs"] = float(np.mean(f1b))
    # the stored aggregation: per message, 3-class macro-F1 on benchmark-relevant pairs, non-relevant prediction = "0"; mean over messages
    per = []
    for t in T:
        mb = x[f"{t}_relevant_b"].astype(bool)
        yt3 = x.loc[mb, f"{t}_direction_b"].astype(str).str.strip().replace({"": "0"})
        yp3 = x.loc[mb, f"{t}_direction"].astype(str).str.strip().replace({"": "0"})
        f1s3 = [prf(int(((yp3 == c) & (yt3 == c)).sum()), int(((yp3 == c) & (yt3 != c)).sum()), int(((yp3 != c) & (yt3 == c)).sum()))[2] for c in ["+", "-", "0"]]
        per.append(float(np.mean(f1s3)))
    rec["dir_macroF1_3cls_bench_pairs_mean_over_messages"] = float(np.mean(per))
    s = stored.loc[name]
    rec.update({"stored_P": s.relevance_P, "stored_R": s.relevance_R, "stored_F1": s.relevance_F1, "stored_dir_F1": s.direction_F1,
                "F1_from_stored_PR": 2 * s.relevance_P * s.relevance_R / (s.relevance_P + s.relevance_R)})
    rows.append(rec)
out = pd.DataFrame(rows)
t = save_tab(out, "11_A1_F1_check.csv")
# which aggregation matches the stored columns (within 0.002)
def match(col_stored, cands):
    hits = []
    for c in cands:
        if (abs(out[c] - out[col_stored]) <= 0.002).all():
            hits.append(c)
    return hits
mP = match("stored_P", ["post_P", "pair_micro_P", "pair_macro_P"]); mR = match("stored_R", ["post_R", "pair_micro_R", "pair_macro_R"])
mF = match("stored_F1", ["post_F1", "pair_micro_F1", "pair_macro_F1"])
mD = match("stored_dir_F1", ["dir_F1_plus", "dir_macroF1_3cls", "dir_macroF1_2cls", "dir_accuracy", "dir_macroF1_3cls_bench_pairs", "dir_macroF1_3cls_bench_pairs_mean_over_messages"])
print("stored P matches:", mP, "| R:", mR, "| F1:", mF, "| direction F1:", mD)
E = "пересчёт по файлам прогонов разметки (срез 15.12.2023, эталон Opus)"
for r in rows:
    k = r["run"].replace(" ", "_").replace(",", "")
    for c in ["post_P", "post_R", "post_F1", "pair_micro_F1", "pair_macro_F1", "dir_F1_plus", "dir_macroF1_3cls", "dir_accuracy", "dir_macroF1_3cls_bench_pairs_mean_over_messages"]:
        reg.num(f"A1_{k}_{c}", r[c], E, t, nd=3)
reg.num("A1_агрегация_P_R", ",".join(mP) + " / " + ",".join(mR), E, t, note="какая агрегация воспроизводит сохранённые P и R")
reg.num("A1_агрегация_F1", ",".join(mF) if mF else "none", E, t, note="какая агрегация воспроизводит сохранённый F1 релевантности")
reg.num("A1_агрегация_direction_F1", ",".join(mD) if mD else "none", E, t, note="какая агрегация воспроизводит сохранённый F1 направления")
reg.save()
pd.set_option("display.width", 250)
print(out[["run", "n_posts", "post_P", "post_R", "post_F1", "pair_micro_P", "pair_micro_R", "pair_micro_F1", "pair_macro_F1", "stored_P", "stored_R", "stored_F1", "F1_from_stored_PR"]].round(3).to_string(index=False))
print(out[["run", "dir_pairs_both_relevant", "dir_accuracy", "dir_macroF1_3cls", "dir_macroF1_3cls_bench_pairs_mean_over_messages", "stored_dir_F1"]].round(3).to_string(index=False))
