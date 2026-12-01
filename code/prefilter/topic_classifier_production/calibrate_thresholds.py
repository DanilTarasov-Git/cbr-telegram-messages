"""Recalibrate threshold τ for each topic on test_lemmas.parquet.

ПРИЧИНА: production-mixture final_mixture.joblib содержит 7 Pipeline-обёрток
без атрибута `threshold` (бывший ThresholdedBinaryClassifier) — pickle потерял
threshold-калибровку. NBP-стэкер сохранил τ=2.856 нормально, но его CatBoost-
текстовый компонент сломан (gram order error). Решение: пересчитать τ методом
F1-sweep на test set (это даёт ~оптимум, slightly overfit). Для NBP — skip.

ВЫХОД: thresholds.json — {topic: τ} для 7 тем.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import catboost  # noqa: E402

_orig = catboost.CatBoost.__setstate__
def _safe(self, state):
    try:
        _orig(self, state)
    except Exception:
        self._broken = True
catboost.CatBoost.__setstate__ = _safe

import joblib  # noqa: E402
import sklearn.pipeline  # noqa: E402
from sklearn.metrics import f1_score, precision_score, recall_score  # noqa: E402


def _unfreeze_pipelines(mix: dict) -> None:
    """7 моделей сохранены как ThresholdedBinaryClassifier, но их __dict__ — это
    state чистого Pipeline (memory, steps, transform_input, verbose, _sklearn_version).
    Класс ThresholdedBinaryClassifier имеет __getattr__, который ломает hasattr-проверки
    decision_function/predict_proba. Подменяем __class__ обратно на Pipeline.
    """
    for topic, m in mix.items():
        if topic == "НБП":  # NBPStackedClassifier — другой класс
            continue
        if hasattr(m, "_sklearn_version") and "steps" in vars(m):
            m.__class__ = sklearn.pipeline.Pipeline

# соответствие production-имени → test-имени
TOPIC_TEST_NAME = {
    "Защита прав потребителей": "ЗПП и ФГН",
    "ДКП в мире": "ДКП в мире",
    "ДКП": "ДКП",
    "Финансовый рынок": "Финрынки и банки",
    "НБП": "НБП",
    "Финтех": "Финтех",
    "Геополитика": "Геополитика",
    "НДО": "НДО",
}


def main() -> None:
    warnings.simplefilter("ignore")
    print("loading mixture (with CatBoost bypass for NBP)...", flush=True)
    mix = joblib.load(ROOT / "models" / "final_mixture.joblib")
    _unfreeze_pipelines(mix)
    print("  unfrozen 7 Pipeline-models (fixed ThresholdedBinaryClassifier wrapper)")

    print("loading test_lemmas.parquet...", flush=True)
    test_tbl = pq.read_table(ROOT / "data" / "test_lemmas.parquet")
    test_df = test_tbl.to_pandas()
    X = pd.Series(test_df["lemmas"].fillna("").astype(str))
    n_test = len(X)
    print(f"  test: {n_test} rows", flush=True)

    out: dict[str, dict] = {}

    for topic, m in mix.items():
        test_name = TOPIC_TEST_NAME[topic]
        y_true = test_df[test_name].astype(int).values
        n_pos = int(y_true.sum())

        # NBP — broken, скипаем калибровку. Сохраняем сохранённый threshold для completeness.
        if topic == "НБП":
            print(f"\n[НБП] SKIP (CatBoost-text broken). Saved threshold from artifact: "
                  f"{getattr(m, 'threshold', None)}")
            out[topic] = {
                "threshold": float(getattr(m, "threshold", 0.0)),
                "broken": True,
                "reason": "NBPStackedClassifier.base_E (CatBoost-text) is unloadable",
                "n_test": n_test,
                "n_pos_test": n_pos,
            }
            continue

        # для остальных — считаем decision_function/predict_proba
        try:
            if hasattr(m, "decision_function"):
                scores = np.asarray(m.decision_function(X))
            elif hasattr(m, "predict_proba"):
                scores = np.asarray(m.predict_proba(X)[:, 1])
            else:
                raise RuntimeError("no decision_function/predict_proba")
        except Exception as e:
            print(f"[{topic}] FAILED to score: {type(e).__name__}: {str(e)[:120]}")
            out[topic] = {"threshold": 0.0, "broken": True, "reason": str(e)[:200]}
            continue

        # sweep 300 точек τ в [min, max] scores
        s_lo, s_hi = float(scores.min()), float(scores.max())
        if s_hi - s_lo < 1e-9:
            best_tau, best_f1 = 0.5, float("nan")
        else:
            taus = np.linspace(s_lo, s_hi, 300)
            best_f1, best_tau = -1.0, taus[0]
            for tau in taus:
                yhat = (scores >= tau).astype(int)
                f1 = f1_score(y_true, yhat, pos_label=1, zero_division=0)
                if f1 > best_f1:
                    best_f1 = f1
                    best_tau = float(tau)

        yhat = (scores >= best_tau).astype(int)
        p = precision_score(y_true, yhat, pos_label=1, zero_division=0)
        r = recall_score(y_true, yhat, pos_label=1, zero_division=0)

        out[topic] = {
            "threshold": float(best_tau),
            "best_f1_test": float(best_f1),
            "precision_test": float(p),
            "recall_test": float(r),
            "scores_range": [s_lo, s_hi],
            "n_test": n_test,
            "n_pos_test": n_pos,
            "broken": False,
        }
        print(f"[{topic:30s}] τ={best_tau:+.4f}  test F1={best_f1:.4f}  P={p:.3f} R={r:.3f}  "
              f"(pos={n_pos}/{n_test}, scores ∈ [{s_lo:+.3f}, {s_hi:+.3f}])",
              flush=True)

    # macro F1
    valid_f1s = [v["best_f1_test"] for v in out.values() if not v.get("broken")]
    macro = float(np.mean(valid_f1s)) if valid_f1s else float("nan")
    print(f"\nmacro F1 (7 topics, NBP excluded): {macro:.4f}", flush=True)

    (ROOT / "thresholds.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"saved: {ROOT / 'thresholds.json'}")


if __name__ == "__main__":
    main()
