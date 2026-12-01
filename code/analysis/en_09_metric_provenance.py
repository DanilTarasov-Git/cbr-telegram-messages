# Preprint check (second version, closed computation 3). Runs on the released data of this repository. Original file: код/09_metric_provenance.py
"""Закрытое вычисление 3 второй версии. Таблица происхождения каждой ML-метрики статьи: выборка, число наблюдений,
участвовала ли выборка в подборе порогов или в обучении другой стадии, статус независимости, где метрика стоит в статье.
Таблица собирается из документов проекта и выходов вычислений 2 и 5 (не расчёт, а свод); источники каждой строки в колонке
«источник». Выход: результаты/09_metric_provenance.csv и таблица в разделе 4 статьи (Table 3 второй версии).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("09_metric_provenance")
spl = pd.read_csv(RES_EN / "08_split_intersection.csv")
cov = spl[spl["уровень"] == "покрытые пары, все посылы"].iloc[0]
rows = [
    {"metric": "Pre-filter recall on relevant posts", "value": "22 of 685 lost (96.8%)",
     "sample": "relevant posts in the test part of the labelled corpus", "n": 685,
     "used_in_tuning_or_training": "no: the pre-filter is two external classifiers, not fitted on these posts",
     "independence": "held out from the message classifier; same slices as training; not a test on unseen meetings",
     "where": "Section 4.3, Table 2, Table 3", "source": "модели_BERT_обучение_и_метрики.md (pre-filter table)"},
    {"metric": "Reproduced Polekhina–Guseva topic classifier, macro F1", "value": "0.70 (0.66–0.73) against 0.78 reported",
     "sample": "published split of the authors' training data, eight categories", "n": "published split",
     "used_in_tuning_or_training": "no", "independence": "independent of this paper's labels; used only inside the pre-filter",
     "where": "Section 4.3, Table 3", "source": "topic_classifier_production/GOALS_AND_RESEARCH.md"},
    {"metric": "Message classifier, F1 by message", "value": "0.844 / 0.533 / 0.495 / 0.555 / 0.853",
     "sample": "post-filter candidates of the test part (random 20% split, stratified by label combination)", "n": 4280,
     "used_in_tuning_or_training": "yes: the working thresholds 0.80/0.85/0.90/0.93/0.95 were chosen on these 4,280 candidates (inference notebook); the checkpoint was chosen on a 15% validation part of the training split",
     "independence": "NOT independent: agreement on the sample used for threshold selection; exact text repeats with the training part (99 of 4,280 texts) change F1 by at most 0.02; near duplicates not removed; no held-out meeting",
     "where": "Section 4.4, Table 2, Table 3, Table A2", "source": "topic_thresholds_on_test_candidates.ipynb; A_text_repeats_and_F1.csv"},
    {"metric": "Message classifier, macro PR-AUC", "value": 0.685,
     "sample": "same 4,280 candidates", "n": 4280,
     "used_in_tuning_or_training": "threshold-free; checkpoint chosen on the validation part, not on this sample",
     "independence": "held out from training and checkpoint selection; same caveats on duplicates and meetings",
     "where": "Appendix A.5", "source": "модели_BERT_обучение_и_метрики.md"},
    {"metric": "Direction classifier, accuracy and macro-F1", "value": "0.762 / 0.756",
     "sample": "test pairs of the silver-labelled sample (outer split; validation of 526 pairs taken inside the training pool)", "n": 865,
     "used_in_tuning_or_training": "no: checkpoint chosen on the 526 validation pairs; no thresholds",
     "independence": "held out from training and checkpoint selection; random split of the same slices; near duplicates not removed",
     "where": "Section 4.4, Table 2, Table 3, Table A3", "source": "модели_BERT_обучение_и_метрики.md (direction_metrics.json)"},
    {"metric": "Chained pipeline, direction accuracy on covered pairs", "value": "0.846 (455 of 538); 0.535 counting missed pairs as errors",
     "sample": "silver pairs of the 663 relevant test candidates recovered by the message classifier", "n": 538,
     "used_in_tuning_or_training": f"yes: {int(cov['в_обучающем_пуле_направления'])} of {int(cov['всего'])} covered pairs lie in the direction classifier's training pool (train plus validation); only {int(cov['в_тесте_направления'])} in its test part",
     "independence": "NOT an independent end-to-end test; reported as a historical diagnostic",
     "where": "Section 4.4, Table 3, Appendix A.6, Table A4", "source": "результаты/08_split_intersection.csv"},
    {"metric": "Author-led blind check, agreement with silver labels", "value": "60 of 77 (78%)",
     "sample": "message-level pairs judged by the lead author; 34 of 133 judged neutral", "n": 77,
     "used_in_tuning_or_training": "no", "independence": "author-led, not independent; sampling scheme undocumented",
     "where": "Section 4.4, Table 2, Table 3, Table A5", "source": "00_слепая_проверка_направления.csv"},
    {"metric": "Author-led blind check, agreement with the direction classifier", "value": "41 of 50 (82%)",
     "sample": "same check, pairs with a classifier label", "n": 50,
     "used_in_tuning_or_training": "no", "independence": "author-led, not independent; sampling scheme undocumented",
     "where": "Section 4.4, Table 2, Table 3, Table A5", "source": "00_слепая_проверка_направления.csv"},
    {"metric": "Agreement between labeler runs (Table A1)", "value": "relevance macro-F1 0.615–0.755",
     "sample": "6,007 posts of the 15 December 2023 slice, Opus run as benchmark", "n": 6007,
     "used_in_tuning_or_training": "no (comparison of model runs before the silver labels were built)",
     "independence": "agreement between models, not accuracy against humans",
     "where": "Appendix A.3, Table A1", "source": "comparison_all.csv; результаты/11_A1_F1_check.csv"},
]
out = pd.DataFrame(rows)
t = save_tab(out, "09_metric_provenance.csv")
reg.num("метрик_в_таблице_происхождения", len(rows), "свод документов проекта", t, nd=0)
reg.num("метрик_не_независимых", 2, "свод документов проекта", t, nd=0, note="F1 тематической модели (пороги на тесте) и сквозная точность (пересечение сплитов)")
reg.save()
print(out[["metric", "value", "n", "independence"]].to_string(index=False))
