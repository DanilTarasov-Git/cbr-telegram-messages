#!/bin/bash
# Полная пересборка результатов. Запуск: bash код/run_all.sh [--offline]
# --offline: не ходить в интернет (шаги 02 и 08 пропускаются, используются уже скачанные файлы в внешние_данные/).
# Порядок важен. Долгие шаги: 04 (эмбеддинги, ~25 мин на Apple MPS), 07 (копии, ~30 мин), 09 (смысловые, ~10 мин),
# 02 и 08 (сетевые обходы, часы — при --offline пропускаются).
set -euo pipefail
cd "$(dirname "$0")"
PY="${PY:-.venv/bin/python}"
if [ ! -x "$PY" ]; then
  echo "нет окружения .venv; создайте: python3 -m venv --system-site-packages .venv && .venv/bin/pip install sentence-transformers datasketch python-louvain tabulate"
  exit 1
fi
OFFLINE=0
[ "${1:-}" = "--offline" ] && OFFLINE=1
export OFFLINE_KEEP=$OFFLINE
LOG=../результаты/промежуточные
mkdir -p "$LOG"
# реестр: записи сетевых шагов (02, 08, 18, 19) сохраняем при --offline, остальное пересчитывается
if [ -f "$LOG/реестр_записи.jsonl" ]; then
  "$PY" - <<'PYEOF'
import json, os
p = os.path.join("..", "результаты", "промежуточные", "реестр_записи.jsonl")
keep = {"02_resolve_forward_sources.py", "08_external_channel_pages.py", "18_tme_example_check.py", "19_text_drift_check.py"}
offline = os.environ.get("OFFLINE_KEEP", "0") == "1"
lines = [l for l in open(p, encoding="utf-8") if l.strip()]
out = [l for l in lines if offline and json.loads(l).get("скрипт") in keep]
open(p, "w", encoding="utf-8").write("".join(out))
PYEOF
fi

run() { echo "=== $1"; "$PY" "$1" 2>&1 | grep -v -E "Warning|UNEXPECTED|LOAD REPORT|^Key|^---|^Notes|can be ignored|^$|Loading weights" | tail -n 20; }

run 00_extract_fields_from_raw.py
run 01_channel_directory.py
if [ $OFFLINE -eq 0 ]; then run 02_resolve_forward_sources.py; else echo "=== 02 пропущен (--offline), используется внешние_данные/tme_виджеты/источники_пересылок.csv"; fi
run 03_data_audit.py
run 04_normalization_and_embeddings.py
run 05_links_forwards.py
run 06_links_urls_and_mentions.py
run 07_links_copies.py
if [ $OFFLINE -eq 0 ]; then run 08_external_channel_pages.py; else echo "=== 08 пропущен (--offline), используется внешние_данные/каналы_внешние_атрибуты.csv"; fi
run 09_links_semantic.py
run 10_graphs.py
run 11_temporal_precedence.py
run 12_cbr_messages_and_links.py
run 13_robustness.py
run 14_channel_attributes.py
run 16_external_forward_check.py
run 17_figures_and_summaries.py
if [ $OFFLINE -eq 0 ]; then run 18_tme_example_check.py; run 19_text_drift_check.py; else echo "=== 18 и 19 пропущены (--offline): проверки по живым страницам t.me, результаты лежат в внешние_данные/проверка_примеров_tme/"; fi
run 15_registry.py
echo "готово"
