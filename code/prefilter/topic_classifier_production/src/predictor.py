"""
Высокоуровневый API для предсказания тем.

Главный класс — TopicClassifier. Использование:

    from src.predictor import TopicClassifier
    clf = TopicClassifier()  # автоматически грузит models/final_mixture.joblib

    # Один пост:
    labels = clf.predict_one("Минфин разместил облигации на 500 млрд")
    # → {"НБП": 1, "Финансовый рынок": 1, ...}  — 8 ключей, 0/1

    # Batch:
    result = clf.predict_many(["...", "...", "..."])
    # → pd.DataFrame с 8 колонками-темами и одной строкой на пост

    # Со scores (для калибровки порога):
    scores = clf.decision_scores(["...", "..."])
    # → dict[topic, np.array] — сырые decision_function/probability

ВНИМАНИЕ: модель содержит CatBoost (~70 MB) — потребуется ~500 MB RAM на загрузку.
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path
from typing import Iterable, Union

import joblib
import numpy as np
import pandas as pd

from . import ALLOWED_TOPICS
from .lemmatizer import lemmatize_batch, lemmatize_text


# Корень пакета (где лежит models/, src/, и т.д.)
PACKAGE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = PACKAGE_ROOT / "models" / "final_mixture.joblib"


def _ensure_path() -> None:
    """Добавить src/ в sys.path как top-level, чтобы pickle мог найти nbp_predictor.

    Mixture сериализован с импортом `nbp_predictor` (без префикса src.).
    Чтобы joblib.load() сработал — папка src/ должна быть в sys.path.
    """
    src_dir = str(PACKAGE_ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)


class TopicClassifier:
    """Production-классификатор русских постов по 8 темам.

    Под капотом:
        - 8 независимых бинарных моделей (по одной на тему).
        - 7 из 8 — sklearn Pipeline'ы с TF-IDF/char-features + LogReg/CatBoost,
          обёрнутые в ThresholdedBinaryClassifier (с пороговой калибровкой).
        - 1 (НБП) — кастомный stacker (3 базовые модели + 8 групп regex-правил
          + meta-LogReg). См. nbp_predictor.NBPStackedClassifier.

    Все модели работают на ЛЕММАТИЗИРОВАННЫХ текстах (pymorphy3 + стопслова).
    Лемматизация делается автоматически в predict_one / predict_many.
    """

    def __init__(
        self,
        model_path: Path | str | None = None,
        warn_unknown_topics: bool = True,
    ):
        """Загрузить mixture из joblib.

        Args:
            model_path: путь к final_mixture.joblib. По умолчанию — models/final_mixture.joblib.
            warn_unknown_topics: проверять что в mixture ровно 8 ALLOWED_TOPICS и
                                 предупреждать если нет.
        """
        _ensure_path()  # регистрируем nbp_predictor для unpickling
        path = Path(model_path) if model_path else DEFAULT_MODEL_PATH
        if not path.exists():
            raise FileNotFoundError(
                f"Mixture model not found at {path}. "
                "Скачайте models/final_mixture.joblib или укажите верный путь."
            )

        # Подавляем sklearn version warnings — мы знаем, что модели сохранены другой
        # версией; intent — обратная совместимость.
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore")
            self.models = joblib.load(path)

        if not isinstance(self.models, dict):
            raise ValueError(
                f"Loaded mixture has type {type(self.models)}, expected dict[topic, model]."
            )

        if warn_unknown_topics:
            loaded = set(self.models.keys())
            expected = set(ALLOWED_TOPICS)
            missing = expected - loaded
            extra = loaded - expected
            if missing:
                warnings.warn(f"Mixture не содержит модели для тем: {missing}")
            if extra:
                warnings.warn(f"Mixture содержит лишние темы (будут игнорироваться): {extra}")

        # Только разрешённые темы — в нужном порядке.
        self.topics = [t for t in ALLOWED_TOPICS if t in self.models]

    # ------------------------------------------------------------------
    # API
    # ------------------------------------------------------------------

    def predict_one(self, raw_text: str) -> dict[str, int]:
        """Классифицировать один сырой текст.

        Returns:
            dict {topic: 0 или 1} для всех 8 тем.

        Example:
            >>> clf = TopicClassifier()
            >>> clf.predict_one("Минфин разместил ОФЗ-ПД на 100 млрд рублей")
            {'НБП': 1, 'Финансовый рынок': 1, 'ДКП': 0, ...}
        """
        # Lemmatize → predict
        lemmas = lemmatize_text(raw_text)
        return self._predict_lemmas([lemmas]).iloc[0].to_dict()

    def predict_many(
        self,
        raw_texts: Iterable[str],
        already_lemmatized: bool = False,
        verbose: bool = False,
    ) -> pd.DataFrame:
        """Batch-классификация.

        Args:
            raw_texts: iterable строк (по умолчанию — сырые тексты).
            already_lemmatized: если True, считаем что тексты уже лемматизированы
                                (pymorphy3 + стопслова в формате strings of lemmas).
            verbose: печатать прогресс лемматизации.

        Returns:
            pd.DataFrame длины N с 8 колонками-темами и значениями 0/1.
        """
        texts_list = list(raw_texts)
        if already_lemmatized:
            lemmas_list = [str(t) if t is not None else "" for t in texts_list]
        else:
            lemmas_list = lemmatize_batch(texts_list, verbose=verbose)
        return self._predict_lemmas(lemmas_list)

    def decision_scores(
        self,
        raw_texts: Iterable[str],
        already_lemmatized: bool = False,
    ) -> dict[str, np.ndarray]:
        """Сырые decision_function / probability scores для каждой темы.

        Полезно для:
            - калибровки кастомного порога (если default τ-tuning не подходит);
            - анализа уверенности модели на конкретных постах;
            - построения ROC/PR-кривых.

        Returns:
            dict {topic: np.array of shape (n_texts,)}.
            Знак score (≥0 vs <0) НЕ совпадает с predict() — используются
            калиброванные пороги внутри ThresholdedBinaryClassifier.
            Для НБП score — это decision_function мета-LogReg.
        """
        texts_list = list(raw_texts)
        if already_lemmatized:
            lemmas = [str(t) if t is not None else "" for t in texts_list]
        else:
            lemmas = lemmatize_batch(texts_list, verbose=False)
        X = pd.Series(lemmas)
        out = {}
        for topic in self.topics:
            m = self.models[topic]
            if hasattr(m, "decision_function"):
                out[topic] = np.asarray(m.decision_function(X))
            elif hasattr(m, "predict_proba"):
                out[topic] = np.asarray(m.predict_proba(X)[:, 1])
            else:
                # Crude fallback — predict_proba unavailable, no decision_function.
                # For stacker that doesn't expose either, we'd have to predict() and
                # return 0/1 values.
                out[topic] = np.asarray(m.predict(X), dtype=float)
        return out

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _predict_lemmas(self, lemmas: list[str]) -> pd.DataFrame:
        """Внутренний метод: принимает уже лемматизированные строки, возвращает DataFrame."""
        X = pd.Series(lemmas)
        result = {}
        for topic in self.topics:
            m = self.models[topic]
            yhat = m.predict(X)
            result[topic] = np.asarray(yhat, dtype=int)
        return pd.DataFrame(result)


__all__ = ["TopicClassifier", "ALLOWED_TOPICS"]
