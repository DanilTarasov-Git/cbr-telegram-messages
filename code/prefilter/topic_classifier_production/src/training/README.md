# Training pipeline (исследовательский код)

Эта папка содержит **полный код обучения**, использованный для построения моделей в `models/final_mixture.joblib`. Скопирован 1-в-1 из репозитория `svc_focused_v2/src/`.

## Зачем он здесь

Production-инференс (`src/predictor.py`) НЕ требует этих файлов — он только грузит готовый joblib и зовёт `.predict()`. Training-код полезен если вы хотите:

1. **Дообучить модели** на расширенном train-наборе.
2. **Воспроизвести** одну из 8 per-topic моделей с нуля (для прозрачности).
3. **Поэкспериментировать** с новой темой / новой моделью.

## Что в каждом файле

- `data_loader.py` — `load_train_binary(topic) → (X, y)`. **Важно**: ожидает данные в `work/svc_baseline/` (или `SVC_DATA_DIR` env). Используется бинарная загрузка (все 4371 train rows + binary 0/1 column для конкретной темы).
- `validation.py` — `cv_evaluate_binary_per_topic_loader_with_threshold()` — 5-fold CV с OOF threshold tuning. **Source of truth** для оценки эксперимента.
- `pipeline.py` — `run_per_topic_experiment_with_threshold()` (запуск эксперимента на 8 темах) и `build_mixture_pipeline_by_cv()` (отбор best-per-topic по CV F1, **НЕ** по test F1 — это критично).
- `model.py` — `make_logreg`, `make_svc`, `make_catboost` + `ThresholdedBinaryClassifier` (обёртка с фиксированным порогом τ).
- `registry.py` — `experiment_registry.json` управление: `publish_per_topic_experiment` + `update_per_topic_with_test`.
- `bootstrap_ci.py` — bootstrap 95% CI для macro F1 финальной mixture.

## Как запустить новый эксперимент

```python
from src.training.pipeline import run_per_topic_experiment_with_threshold, predict_test_per_topic
from src.training.model import make_logreg

def factory():
    return make_logreg(C=5.0, class_weight='balanced', solver='liblinear', max_iter=2000)

run_per_topic_experiment_with_threshold(
    exp_id='exp_my_test',
    family='logreg',
    model_factory=factory,
    feature_groups=['tfidf_word_12'],  # см. FEATURE_GROUPS в pipeline.py
    notes='описание эксперимента',
)
predict_test_per_topic('exp_my_test')  # для diagnostic, НЕ для отбора
```

## Как пересобрать финальную mixture

```python
from src.training.pipeline import build_mixture_pipeline_by_cv
build_mixture_pipeline_by_cv(exp_id='final_mixture_v_new')
# Перебирает все non-flagged эксперименты в registry, для каждой темы
# выбирает entry с максимальным cv_per_topic[topic]['f1_mean'].
```

## Важная методологическая заметка

**Не отбирать модели в mixture по test F1.** Это test-set fishing — приводит к переоценке итоговой метрики на ~+0.02. См. `docs/INDEPENDENT_AUDIT.md` (раздел 2). Используйте только `build_mixture_pipeline_by_cv`, никогда `build_mixture_pipeline_by_test`.

## Зависимости

Все обычные ML-зависимости + pymorphy3 + catboost + imbalanced-learn:

```
scikit-learn==1.6.1
catboost>=1.2
imbalanced-learn>=0.10
pymorphy3
nltk
pandas
numpy
joblib
```

См. корневой `requirements.txt`.
