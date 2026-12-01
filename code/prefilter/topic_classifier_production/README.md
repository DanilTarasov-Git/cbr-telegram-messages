# Topic Classifier — Production Kit

Production-инструмент для классификации русскоязычных Telegram-постов по 8 темам Банка России.

> **Что это и зачем** — читай `GOALS_AND_RESEARCH.md`. Там подробно про цели исследования, структуру модели, ограничения и интерпретацию метрик.

---

## Установка

```bash
cd topic_classifier_production
pip install -r requirements.txt
python -c "import nltk; nltk.download('stopwords')"  # один раз
```

Системные требования:
- Python 3.10+
- ~500 MB RAM (на загрузку модели; пик при инференсе ~1 GB)
- Интернет (только для первого запуска NLTK download)

---

## Быстрый старт — Python API

```python
from src.predictor import TopicClassifier

clf = TopicClassifier()  # автоматически грузит models/final_mixture.joblib

# Один пост:
labels = clf.predict_one("Минфин разместил ОФЗ-ПД на 100 млрд рублей")
# → {'НБП': 1, 'Финансовый рынок': 1, 'ДКП': 0, 'ДКП в мире': 0,
#    'Защита прав потребителей': 0, 'Финтех': 0, 'Геополитика': 0, 'НДО': 0}

# Batch:
texts = [
    "ЦБ повысил ключевую ставку до 16%",
    "Сбербанк запустил новый сервис в СБП",
    "США ввели новый пакет санкций против РФ",
]
df = clf.predict_many(texts)
# pd.DataFrame с 8 колонками (по одной на тему) и 3 строками
```

---

## Быстрый старт — CLI

```bash
# Базовый случай (CSV с колонкой 'text'):
python predict.py --input my_posts.csv --output labeled.csv

# Кастомное имя текстовой колонки:
python predict.py --input data.parquet --text-col message --output result.parquet

# С сохранением сырых scores (для калибровки):
python predict.py --input data.csv --output result.csv --save-scores

# Если тексты УЖЕ лемматизированы (skip pymorphy3):
python predict.py --input lemmas.csv --text-col lemmas --output out.csv --already-lemmatized
```

Поддерживаемые форматы: `.csv`, `.parquet`, `.tsv`, `.xlsx` (на вход); `.csv`, `.parquet`, `.tsv` (на выход).

В выходном файле появятся 8 колонок `topic_<тема>` с 0/1, плюс (опционально) `score_<тема>` с сырыми скорами.

Пример работы:
```
$ python predict.py -i examples/sample_input.csv -o examples/sample_output.csv -v
Reading examples/sample_input.csv ...
  10 rows loaded
Loading classifier (this takes ~5-10 seconds and ~500 MB RAM)...
  loaded in 6.2s, topics: ['Защита прав потребителей', 'ДКП в мире', ...]
Predicting...
  done in 2.3s (4 posts/sec)
Writing examples/sample_output.csv ...
  saved 10 rows × 9 cols

Distribution of predicted labels:
  Защита прав потребителей             2  ( 20.0%)
  ДКП в мире                           1  ( 10.0%)
  ДКП                                  3  ( 30.0%)
  ...
```

---

## Структура папки

```
topic_classifier_production/
├── README.md                       ← Вы здесь
├── GOALS_AND_RESEARCH.md           ← цели и контекст исследования
├── requirements.txt
├── predict.py                      ← CLI entry-point
│
├── src/
│   ├── __init__.py                 (8 ALLOWED_TOPICS, RANDOM_STATE)
│   ├── lemmatizer.py               pymorphy3 + стопслова (preprocessing)
│   ├── predictor.py                TopicClassifier (главный API)
│   ├── nbp_predictor.py            NBPStackedClassifier (нужен для unpickling)
│   └── training/                   код для retraining
│       ├── README.md               (как использовать)
│       ├── data_loader.py
│       ├── validation.py
│       ├── pipeline.py
│       ├── model.py
│       ├── registry.py
│       └── bootstrap_ci.py
│
├── models/
│   └── final_mixture.joblib        ← 8 бинарных моделей (97 MB)
│
├── data/
│   ├── train_lemmas.parquet        4371 строк (для retraining)
│   └── test_lemmas.parquet         1093 строк (для валидации точности)
│
├── examples/
│   ├── sample_input.csv            10 примеров для quick test
│   └── sample_output.csv           ожидаемый output
│
├── tests/
│   ├── reproduce_test_metrics.py   проверка что macro F1 = 0.6975
│   └── smoke_test.py               быстрая проверка работоспособности
│
└── docs/
    ├── FINAL_REPORT_v2.md          краткий отчёт по v2
    ├── NBP_IMPROVEMENT_REPORT.md   как был улучшен НБП
    ├── INDEPENDENT_AUDIT_v1.md     методологический аудит v1
    ├── INDEPENDENT_AUDIT_v2.md     методологический аудит v2
    ├── v1_vs_v2_comparison.md
    ├── appendix7_reproduction_v2.md
    └── article/
        ├── RJMF-84-3_статья.pdf    оригинальная статья
        └── RJMF-84-3_приложения.pdf приложения с авторскими таблицами
```

---

## Темы и точность

| Тема | Test F1 | Test P | Test R | Что включает |
|---|---|---|---|---|
| ДКП в мире | 0.88 | 0.86 | 0.90 | ФРС, ЕЦБ, BoE, политика других ЦБ |
| ДКП | 0.75 | 0.75 | 0.74 | ставка ЦБ РФ, заявления Набиуллиной |
| Финансовый рынок | 0.79 | 0.76 | 0.82 | ОФЗ, акции, ипотека, банки |
| **НБП** (Налогово-Бюджетная Политика) | **0.62** | 0.55 | 0.70 | Минфин, бюджет, ФНБ, налоги, госдолг |
| НДО (Наличное Денежное Обращение) | 0.80 | 0.74 | 0.88 | банкноты, монеты, банкоматы |
| Финтех | 0.59 | 0.58 | 0.61 | СБП, цифровая валюта, крипта |
| Геополитика | 0.58 | 0.69 | 0.50 | санкции, военный контекст |
| Защита прав потребителей | 0.57 | 0.51 | 0.66 | мошенничество, ЧС банков |
| **Macro avg** | **0.70** | **0.68** | **0.73** | |

Bootstrap 95% CI для macro F1: **[0.6596, 0.7297]**.

Это test-метрики на frozen split авторов статьи (1093 поста). На совершенно новых данных точность может быть на 2–5 п.п. ниже из-за domain shift (см. `GOALS_AND_RESEARCH.md` §«Важные ограничения»).

---

## Воспроизводимость

Чтобы убедиться что модель работает корректно после установки:

```bash
python tests/smoke_test.py        # быстрая проверка (5 примеров, ~30 сек)
python tests/reproduce_test_metrics.py   # полная репро на 1093 test posts (~2 минуты)
```

Ожидаемый результат `reproduce_test_metrics.py`:
```
Macro F1 = 0.6975  (expected: 0.6975 ± 1e-3) ✓
```

---

## Полный сценарий использования

1. Положите файл с постами (CSV/Parquet) — обязательная колонка с текстом.
2. Запустите `python predict.py -i myfile.csv -o labeled.csv -v`.
3. Откройте `labeled.csv` — там оригинальные колонки + 8 новых `topic_<тема>` (0/1).
4. (Опционально) Если хотите изменить чувствительность — запустите с `--save-scores`, проанализируйте распределение `score_<тема>`, выберите свой порог и примените его вручную:
   ```python
   import pandas as pd
   df = pd.read_csv("labeled.csv")
   # custom threshold для НБП:
   df["topic_НБП_strict"] = (df["score_НБП"] > 4.0).astype(int)
   ```

---

## Известные ограничения (кратко — полное описание в GOALS_AND_RESEARCH.md)

- **Тематика обучения**: Telegram-каналы про ЦБ за 2018–2022. На контенте из других сфер (например, развлекательные каналы) точность не гарантирована.
- **Семантика тем нетривиальна**: НБП = «Налогово-Бюджетная Политика», НДО = «Наличное Денежное Обращение», ДКП в мире = ЦБ других стран.
- **Multi-label**: каждая тема предсказывается независимо. Возможны редкие странные комбинации.
- **Inherent label noise**: ~25% обучающих постов с почти идентичным текстом размечены противоречиво (одни как НБП, другие как ДКП). Поэтому пороговые F1 ≈ 0.6 на некоторых темах — это ceiling, а не баг.

---

## Контакты

Этот код — снимок результатов исследовательской работы. Если что-то не работает, начните с:
1. `tests/smoke_test.py` — проверить что модель загружается.
2. `docs/FINAL_REPORT_v2.md` — посмотреть, какие гарантии даём.
3. `docs/INDEPENDENT_AUDIT_v2.md` — что МЫ нашли как ограничения этого подхода.
