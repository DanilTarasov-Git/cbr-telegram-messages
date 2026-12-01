"""topic_classifier_production — production inference for 8-topic Russian Telegram classification.

Воспроизводит pipeline исследования (RJMF-84-3, Bank Rossii Telegram).
Финальная модель — mixture из 8 бинарных классификаторов, отобранных по CV F1
без test-fishing (см. docs/INDEPENDENT_AUDIT.md).
"""
RANDOM_STATE = 42
ALLOWED_TOPICS = [
    "Защита прав потребителей",
    "ДКП в мире",
    "ДКП",
    "Финансовый рынок",
    "НБП",
    "Финтех",
    "Геополитика",
    "НДО",
]
