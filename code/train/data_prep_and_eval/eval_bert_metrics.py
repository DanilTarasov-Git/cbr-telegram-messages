"""Метрики разметки BERT против LLM-эталона.

GT (эталон):  bert_candidates.parquet        — relevant + t1..t5_relevant (bool)
PRED (берт):  bert_candidates_topic_predictions.parquet — pred_t1..t5 (0/1) + prob_t* + bert_topic_any
Файлы выровнены по post_uid (одинаковый порядок, 4280 строк).
"""
from __future__ import annotations
import pandas as pd, numpy as np
from sklearn.metrics import (precision_score, recall_score, f1_score, accuracy_score,
                             confusion_matrix, roc_auc_score, average_precision_score,
                             matthews_corrcoef)

PR = "work/bert_candidates_topic_predictions.parquet"
THEMES = {
 "t1": "Ставка высокая надолго",
 "t2": "Таргет 4% без вариантов",
 "t3": "Сберегать сейчас выгодно",
 "t4": "Инфляция от перегретого спроса",
 "t5": "Конец массовой льготной ипотеки",
}


def block(name, y_true, y_pred, score=None):
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0,1]).ravel()
    P = precision_score(y_true, y_pred, zero_division=0)
    R = recall_score(y_true, y_pred, zero_division=0)
    F = f1_score(y_true, y_pred, zero_division=0)
    A = accuracy_score(y_true, y_pred)
    M = matthews_corrcoef(y_true, y_pred) if (tp+fp) and (tp+fn) else 0.0
    auc = ap = float("nan")
    if score is not None and len(set(y_true)) == 2:
        auc = roc_auc_score(y_true, score); ap = average_precision_score(y_true, score)
    return dict(name=name, sup=int(tp+fn), predP=int(tp+fp), TP=tp, FP=fp, FN=fn, TN=tn,
               P=P, R=R, F1=F, Acc=A, MCC=M, AUC=auc, AP=ap)


def main():
    df = pd.read_parquet(PR)
    n = len(df)
    print(f"строк: {n:,} | annotated=True: {int(df['annotated'].sum()):,} "
          f"(на всех {n:,}, 24 неразмеченных = чистые негативы)\n")

    rows = []
    # --- бинарная релевантность (≥1 тема) ---
    score_any = df[[f"prob_t{i}" for i in range(1,6)]].max(axis=1).values  # скор для AUC
    rows.append(block("РЕЛЕВАНТНОСТЬ (any)", df["relevant"].astype(int).values,
                      df["bert_topic_any"].astype(int).values, score_any))

    # --- по темам ---
    per = []
    for i in range(1,6):
        b = block(f"t{i}", df[f"t{i}_relevant"].astype(int).values,
                  df[f"pred_t{i}"].astype(int).values, df[f"prob_t{i}"].values)
        per.append(b); rows.append(b)

    # печать
    hdr = f"{'':<22}{'sup':>5}{'pred':>6}{'TP':>5}{'FP':>5}{'FN':>5}{'P':>7}{'R':>7}{'F1':>7}{'Acc':>7}{'MCC':>7}{'AUC':>7}{'AP':>7}"
    print(hdr); print("-"*len(hdr))
    def line(b, label):
        print(f"{label:<22}{b['sup']:>5}{b['predP']:>6}{b['TP']:>5}{b['FP']:>5}{b['FN']:>5}"
              f"{b['P']:>7.3f}{b['R']:>7.3f}{b['F1']:>7.3f}{b['Acc']:>7.3f}{b['MCC']:>7.3f}{b['AUC']:>7.3f}{b['AP']:>7.3f}")
    line(rows[0], rows[0]['name']); print()
    for i,b in enumerate(per,1):
        line(b, f"t{i}: {THEMES[f't{i}'][:16]}")

    # макро/микро по 5 темам
    macroF = np.mean([b["F1"] for b in per])
    macroP = np.mean([b["P"] for b in per]); macroR = np.mean([b["R"] for b in per])
    TP=sum(b["TP"] for b in per); FP=sum(b["FP"] for b in per); FN=sum(b["FN"] for b in per)
    microP = TP/(TP+FP) if TP+FP else 0; microR = TP/(TP+FN) if TP+FN else 0
    microF = 2*microP*microR/(microP+microR) if microP+microR else 0
    sup=[b["sup"] for b in per]; wF=np.average([b["F1"] for b in per], weights=sup)
    print("-"*len(hdr))
    print(f"{'MACRO (5 тем)':<22}{'':>5}{'':>6}{'':>5}{'':>5}{'':>5}{macroP:>7.3f}{macroR:>7.3f}{macroF:>7.3f}")
    print(f"{'MICRO (5 тем)':<22}{'':>5}{'':>6}{TP:>5}{FP:>5}{FN:>5}{microP:>7.3f}{microR:>7.3f}{microF:>7.3f}")
    print(f"{'WEIGHTED-F1':<22}{'':>5}{'':>6}{'':>5}{'':>5}{'':>5}{'':>7}{'':>7}{wF:>7.3f}")
    print(f"\nИтог по темам: macro-F1={macroF:.3f}  micro-F1={microF:.3f}  weighted-F1={wF:.3f}")
    print(f"Релевантность (any): F1={rows[0]['F1']:.3f}  P={rows[0]['P']:.3f}  R={rows[0]['R']:.3f}  AUC={rows[0]['AUC']:.3f}")


if __name__ == "__main__":
    main()
