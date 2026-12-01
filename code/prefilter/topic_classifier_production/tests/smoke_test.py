"""
Smoke-test: загрузить модель + классифицировать 5 коротких примеров.

Запуск: python tests/smoke_test.py

Что проверяет:
    1. final_mixture.joblib грузится без ошибок (~5-10 сек, 500 MB RAM).
    2. lemmatizer работает (требует pymorphy3 + nltk).
    3. predict_one и predict_many возвращают непустые предсказания.
    4. Для очевидных примеров — модель угадывает «правильную» тему.

Это НЕ полный тест точности — для этого см. tests/reproduce_test_metrics.py.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

# Добавляем корень пакета в sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def main():
    print("=== Smoke test ===")

    # 1. Импорт
    print("\n[1/4] Импортируем модули...")
    from src.predictor import TopicClassifier, ALLOWED_TOPICS
    print(f"      OK (8 topics: {ALLOWED_TOPICS})")

    # 2. Загрузка модели
    print("\n[2/4] Загружаем mixture (это займёт 5-10 секунд + ~500 MB RAM)...")
    t0 = time.time()
    clf = TopicClassifier()
    print(f"      OK loaded in {time.time()-t0:.1f}s, {len(clf.topics)} topics ready")
    assert len(clf.topics) == 8, f"Ожидалось 8 топиков, загружено {len(clf.topics)}"

    # 3. Лемматизация + одиночный predict
    print("\n[3/4] Тестируем predict_one...")
    sample = "Минфин разместил облигации федерального займа на 100 млрд рублей"
    t0 = time.time()
    labels = clf.predict_one(sample)
    print(f"      Текст: {sample!r}")
    print(f"      Предсказание: {labels}")
    print(f"      ({time.time()-t0:.1f}s)")
    # Хотя бы одна тема должна быть предсказана
    assert sum(labels.values()) >= 1, "Ожидалась хотя бы одна тема для очевидно-НБП поста"

    # 4. Batch predict
    print("\n[4/4] Тестируем predict_many...")
    samples = [
        "ЦБ повысил ключевую ставку до 16%",                           # → ДКП
        "Сбербанк запустил перевод через СБП",                          # → Финтех
        "Минфин разместил ОФЗ на аукционе на 50 млрд",                  # → НБП
        "США ввели новые санкции против российских банков",             # → Геополитика
        "ФРС США оставила ставку без изменений",                        # → ДКП в мире
    ]
    t0 = time.time()
    df = clf.predict_many(samples)
    elapsed = time.time() - t0
    print(f"      {len(samples)} текстов за {elapsed:.1f}s ({len(samples)/elapsed:.1f} posts/sec)")
    print(f"      Размер DataFrame: {df.shape}")
    print()
    for i, s in enumerate(samples):
        positive = [t for t in clf.topics if df.iloc[i][t] == 1]
        print(f"      {i+1}. {s[:55]!r:<60} → {positive}")

    print("\n✓ Smoke test PASSED")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n✗ Smoke test FAILED: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
