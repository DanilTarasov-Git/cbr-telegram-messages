#!/bin/bash
# Rebuild everything that can be rebuilt from the released data, then compare with the released numbers.
#
#   bash code/run_all.sh            # levels 1 and 2 (about 15 minutes on a laptop)
#   bash code/run_all.sh figures    # level 1 only: the 15 figures of the paper from the released tables
#   bash code/run_all.sh analysis   # level 2 only: tables and numbers from the released labels and link metadata
#
# Steps that need data which is not redistributed run only when that data is present locally:
#   * 07_expectations_link, 09_awareness_infom: inFOM workbooks from cbr.ru in data/external/infom/
#   * 08_symbolic_good_eggs, 13_additional_checks and two blocks of 03: post texts in data/rehydrated/texts.parquet
#     (code/rehydrate/rehydrate.py)
# Set PY to choose the interpreter (default: python3 on PATH). Outputs go to outputs/ (never committed).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}
WHAT=${1:-all}
A=code/analysis

if [ "$WHAT" = "all" ] || [ "$WHAT" = "analysis" ]; then
  rm -rf outputs/tables outputs/registry outputs/tables_en outputs/registry_en
  echo "=== level 2: paper analysis scripts (labels and link metadata)"
  for s in 01_data_and_labels 02_echo_by_message 03_first_hours_window 04_response_volume 05_link_network 06_hawkes_and_network; do
    echo "--- $s"; $PY -I $A/$s.py > /dev/null
  done
  if ls data/external/infom/stat_Infl_exp_*.xlsx > /dev/null 2>&1; then
    for s in 07_expectations_link 09_awareness_infom; do echo "--- $s"; $PY -I $A/$s.py > /dev/null; done
  else
    echo "--- 07_expectations_link, 09_awareness_infom: skipped (inFOM workbooks not in data/external/infom/)"
  fi
  if [ -f data/rehydrated/texts.parquet ]; then
    for s in 08_symbolic_good_eggs 13_additional_checks; do echo "--- $s"; $PY -I $A/$s.py > /dev/null; done
  else
    echo "--- 08_symbolic_good_eggs, 13_additional_checks: skipped (need rehydrated post texts)"
  fi
  echo "--- 12_table_1"; $PY -I $A/12_table_1.py > /dev/null
  echo "--- 11_registry"; $PY -I $A/11_registry.py > /dev/null
  echo "=== level 2: checks added in the English working paper"
  for s in en_00_footnote_checks en_03_hourly_profile_from_release en_06a_hawkes_network_sensitivity \
           en_06b_hawkes_network_aligned en_A_train_test_text_overlap \
           en_07_t4_decomposition en_08_split_intersection en_10_first_day_share_base en_11_table_A1_f1_check \
           en_12_echo_by_phase en_09_metric_provenance en_15_network_group_matrix en_registry; do
    echo "--- $s"; $PY -I $A/$s.py > /dev/null
  done
  echo "=== comparison with the released numbers"
  $PY -I code/check_against_released.py
fi

if [ "$WHAT" = "all" ] || [ "$WHAT" = "figures" ]; then
  echo "=== level 1: figures of the paper from the released tables (outputs/figures_en; 15 figures, a few minutes)"
  $PY -I code/figures/figures_en.py all > /dev/null
  $PY -I code/figures/interactive_network.py > /dev/null
fi
echo "=== done"
