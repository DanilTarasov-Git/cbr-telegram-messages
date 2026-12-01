"""Общие пути и помощники для всех скриптов проекта.

Правило: сырые данные в `данные/` только читаются. Всё, что считается,
кладётся в `результаты/` (итог) или `результаты/промежуточные/` (служебное).
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "данные"
EXT = ROOT / "внешние_данные"
RES = ROOT / "результаты"
TMP = RES / "промежуточные"
LINKS = RES / "связи"
FIG = RES / "рисунки"
TAB = RES / "таблицы"
LOG = ROOT / "журнал"

for p in (TMP, LINKS, FIG, TAB, EXT):
    p.mkdir(parents=True, exist_ok=True)

CORPUS = DATA / "корпус_100_каналов"
FULL = CORPUS / "ПОЛНЫЙ.parquet"
PREDS = CORPUS / "preds.parquet"
RAW = CORPUS / "extracted_messages_raw.parquet"
WIDE = DATA / "широкий_корпус_1091_канал" / "макротелеграм_2256680_постов.parquet"
LISTS = DATA / "каналы_списки_и_подписчики"
MANUAL = DATA / "ручные_экспорты_16_каналов" / "экспорты"
CBR = DATA / "банк_россии" / "заседания_2023-09_2025-04"

# Окно корпуса
WINDOW_START = "2023-06-01"
WINDOW_END = "2024-08-31"

# Реестр результатов: каждый скрипт регистрирует файлы и ключевые числа
REGISTRY = TMP / "реестр_записи.jsonl"


def register(script: str, kind: str, path: str | Path, what: str, value=None):
    """Запись в реестр: какой скрипт, что произвёл (файл/число/рисунок), описание."""
    rec = {
        "скрипт": script,
        "тип": kind,
        "путь": str(Path(path).relative_to(ROOT)) if str(path).startswith(str(ROOT)) else str(path),
        "что": what,
    }
    if value is not None:
        rec["значение"] = value
    with open(REGISTRY, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def reset_registry_for(script: str):
    """Убрать прошлые записи этого скрипта из реестра (при повторном запуске)."""
    if not REGISTRY.exists():
        return
    lines = [l for l in REGISTRY.read_text(encoding="utf-8").splitlines() if l.strip()]
    keep = [l for l in lines if json.loads(l).get("скрипт") != script]
    REGISTRY.write_text("\n".join(keep) + ("\n" if keep else ""), encoding="utf-8")


def fmt(n, digits=0):
    """Число по-русски: пробел между тысячами, запятая в дробях."""
    if n is None:
        return "—"
    if isinstance(n, float) and digits > 0:
        s = f"{n:,.{digits}f}".replace(",", " ").replace(".", ",")
        return s
    try:
        return f"{int(round(n)):,}".replace(",", " ")
    except Exception:
        return str(n)


def pct(a, b, digits=1):
    if not b:
        return "—"
    return fmt(100.0 * a / b, digits) + " %"


USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")

# ссылки t.me в любых формах: https://t.me/x/123, t.me/s/x, telegram.me/x, tg://resolve?domain=x
TME_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog|tele\.click)/(?:s/)?(?P<user>[A-Za-z0-9_+\-]+)(?:/(?P<post>\d+))?",
    re.I,
)
TG_RESOLVE_RE = re.compile(r"tg://resolve\?domain=(?P<user>[A-Za-z0-9_]+)(?:&post=(?P<post>\d+))?", re.I)
MENTION_RE = re.compile(r"(?<![A-Za-z0-9_/@])@(?P<user>[A-Za-z][A-Za-z0-9_]{3,31})")


def log(*a):
    print(*a, file=sys.stderr, flush=True)
