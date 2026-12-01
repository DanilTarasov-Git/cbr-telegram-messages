"""
Полный repro-тест: загрузить модель, прогнать на 1093 test-постах из data/test_lemmas.parquet,
сравнить per-topic F1 с заявленными значениями.

Запуск:
    python tests/reproduce_test_metrics.py

Ожидаемый результат:
    Macro F1 = 0.6975 (±1e-3)
    NBP F1 = 0.6154
    Все 8 тем — в пределах ±1e-3 от ожидаемых.

Время: ~2 минуты на современном CPU (большая часть — CatBoost для ДКП и для НБП-стэкера).
"""
from __future__ import annotations

import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
warnings.filterwarnings("ignore")

# Ожидаемые числа из FINAL_REPORT_v2 + NBP_IMPROVEMENT_REPORT
EXPECTED_PER_TOPIC = {
    "Защита прав потребителей": 0.5714,
    "ДКП в мире": 0.8831,
    "ДКП": 0.7478,
    "Финансовый рынок": 0.7884,
    "НБП": 0.6154,         # обновлено в v3
    "Финтех": 0.5941,
    "Геополитика": 0.5800,
    "НДО": 0.8000,
}
EXPECTED_MACRO_F1 = 0.6975  # mean of EXPECTED_PER_TOPIC


# Маппинг каноническое имя → имя колонки в parquet (для бинарных меток)
TOPIC_COL_MAP = {
    "Защита прав потребителей": "ЗПП и ФГН",
    "ДКП в мире": "ДКП в мире",
    "ДКП": "ДКП",
    "Финансовый рынок": "Финрынки и банки",
    "НБП": "НБП",
    "Финтех": "Финтех",
    "Геополитика": "Геополитика",
    "НДО": "НДО",
}


def main():
    test_path = PROJECT_ROOT / "data" / "test_lemmas.parquet"
    if not test_path.exists():
        print(f"ERROR: {test_path} не найден. Положите test_lemmas.parquet в data/.")
        sys.exit(1)

    print(f"=== Reproducing test metrics ===")
    print(f"\n[1/3] Loading test data: {test_path}")
    df = pd.read_parquet(test_path)
    print(f"      {len(df)} test rows")
    # Убедимся, что все binary-колонки на месте
    for canonical, col in TOPIC_COL_MAP.items():
        if col not in df.columns:
            print(f"ERROR: Missing column '{col}' for topic '{canonical}'")
            sys.exit(1)

    print("\n[2/3] Loading classifier...")
    from src.predictor import TopicClassifier
    t0 = time.time()
    clf = TopicClassifier()
    print(f"      loaded in {time.time()-t0:.1f}s")

    print("\n[3/3] Predicting on test set (using already-lemmatized 'lemmas' column)...")
    t0 = time.time()
    # ВАЖНО: тесты лемматизированы тем же pipeline'ом — передаём already_lemmatized=True,
    # чтобы получить ровно те же предсказания, что были при оценке модели.
    preds = clf.predict_many(df["lemmas"].astype(str).tolist(), already_lemmatized=True)
    print(f"      done in {time.time()-t0:.1f}s")

    # Сравнение per-topic
    print(f"\n=== Per-topic F1 reproduction ===")
    print(f"{'Topic':<33} {'Recomputed':<12} {'Expected':<10} {'Δ':<8} {'Status'}")
    print("-" * 80)

    f1_recomputed = []
    all_match = True
    for canonical, col in TOPIC_COL_MAP.items():
        y_true = df[col].astype(int).values
        y_pred = preds[canonical].values
        f = f1_score(y_true, y_pred, zero_division=0)
        f1_recomputed.append(f)
        expected = EXPECTED_PER_TOPIC[canonical]
        delta = f - expected
        ok = abs(delta) < 1e-3
        if not ok:
            all_match = False
        status = "OK ✓" if ok else "MISMATCH ✗"
        print(f"{canonical:<33} {f:<12.4f} {expected:<10.4f} {delta:+.4f} {status}")

    print("-" * 80)
    macro = np.mean(f1_recomputed)
    macro_delta = macro - EXPECTED_MACRO_F1
    macro_ok = abs(macro_delta) < 1e-3
    print(f"{'Macro F1':<33} {macro:<12.4f} {EXPECTED_MACRO_F1:<10.4f} "
          f"{macro_delta:+.4f} {'OK ✓' if macro_ok else 'MISMATCH ✗'}")

    if all_match and macro_ok:
        print("\n✓ All metrics reproduced within ±1e-3. Production model is ready to use.")
        sys.exit(0)
    else:
        print("\n✗ Reproduction FAILED — model или test data расходятся с ожиданиями.")
        print("  Возможные причины: версия sklearn ≠ 1.6.1; CatBoost обновился; данные подменены.")
        sys.exit(1)


if __name__ == "__main__":
    main()
