"""Shim для загрузки legacy-пиклов.

При обучении model.py лежал в src/, потом его переместили в src/training/.
joblib-артефакт хранит путь src.model — поэтому реэкспортируем оттуда.
"""
from src.training.model import *  # noqa: F401,F403
from src.training.model import ThresholdedBinaryClassifier  # noqa: F401
