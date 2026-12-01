# Preprint check (stage 2a, item 7): exact text repeats between the topic model's training and test sets and
# F1 on candidates without repeats (Appendix A). Runs on the released labels via the precomputed flag
# text_in_train. Original file: код/A_text_repeats_train_test.py
"""Этап 2а, пункт 7. Повторная проверка (на тех же файлах, что у Астры): сколько тестовых текстов тематической модели
дословно (после нормализации пробелов и регистра) встречаются в обучении, и как меняется F1 без них.
Файлы только читаются. Выход: результаты/A_text_repeats_and_F1.csv, реестр A_text_repeats_train_test.jsonl.
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("A_text_repeats_train_test")
# repository: texts are not released. The flag text_in_train (exact duplicate of a training text after lower-casing
# and collapsing whitespace, the same normalisation as below) was computed from the texts when the tables were built
# (code/dehydrate/build_release_data.py) and is read here instead of the texts.
sp = pd.read_parquet(prj.DATA / "labels" / "topic_model_split.parquet")
tr = sp[sp.split == "train"]; te = sp[sp.split == "test"]
norm = lambda s: re.sub(r"\s+", " ", str(s).lower()).strip()  # noqa: E731 (documentation of the normalisation)
overlap = te.text_in_train.fillna(False).astype(bool)
reg.num("обучение_строк", len(tr), "описательный факт", nd=0); reg.num("тест_строк", len(te), "описательный факт", nd=0)
reg.num("размечено_моделями_всего", int(tr.annotated.sum() + te.annotated.sum()), "описательный факт", nd=0)
reg.num("релевантных_всего", int(tr.relevant.sum() + te.relevant.sum()), "описательный факт", nd=0)
reg.num("ключей_пересечение_обучение_тест", len(set(zip(tr.channel_id, tr.message_id)) & set(zip(te.channel_id, te.message_id))), "описательный факт", nd=0)
reg.num("тест_точных_повторов_текста", int(overlap.sum()), "описательный факт", nd=0)
reg.num("тест_релевантных", int(te.relevant.sum()), "описательный факт", nd=0)
reg.num("тест_релевантных_с_повтором_текста", int((overlap & te.relevant.eq(1)).sum()), "описательный факт", nd=0)
can = pd.read_parquet(prj.DATA / "labels" / "topic_test_candidates_predictions.parquet")
reg.num("кандидатов_после_фильтра_в_тесте", len(can), "описательный факт", nd=0)
disjoint = ~can.text_in_train.astype(bool)
rows = []
for i, thr in enumerate([.80, .85, .90, .93, .95], 1):
    for label, mask in [("все кандидаты", pd.Series(True, index=can.index)), ("без повторов текста", disjoint)]:
        ss = can[mask]; gold = ss[f"t{i}_relevant"].eq(1); pred = ss[f"pred_t{i}"].eq(1)
        tp = int((gold & pred).sum()); fp = int((~gold & pred).sum()); fn = int((gold & ~pred).sum())
        rows.append(dict(посыл=f"t{i}", подмножество=label, строк=len(ss), положительных=int(gold.sum()), tp=tp, fp=fp, fn=fn,
                         точность=tp / (tp + fp) if tp + fp else 0, полнота=tp / (tp + fn), F1=2 * tp / (2 * tp + fp + fn)))
    # совпадает ли рабочий порог с сохранёнными метками
    same = (can[f"prob_t{i}"].ge(thr) == can[f"pred_t{i}"].eq(1)).all()
    reg.num(f"порог_{thr}_воспроизводит_метки_t{i}", int(same), "свойство меток", nd=0)
out = pd.DataFrame(rows)
t = save_tab(out, "A_text_repeats_and_F1.csv")
for i in range(1, 6):
    a = out[(out.посыл == f"t{i}") & (out.подмножество == "все кандидаты")].F1.iloc[0]
    b = out[(out.посыл == f"t{i}") & (out.подмножество == "без повторов текста")].F1.iloc[0]
    reg.num(f"F1_t{i}_все", a, "свойство меток", t, nd=2); reg.num(f"F1_t{i}_без_повторов", b, "свойство меток", t, nd=2)
    reg.num(f"F1_t{i}_сдвиг", b - a, "свойство меток", t, nd=3)
reg.num("F1_макс_сдвиг_без_повторов", float((out[out.подмножество == "без повторов текста"].F1.values - out[out.подмножество == "все кандидаты"].F1.values).__abs__().max()), "свойство меток", t, nd=2)
reg.save()
print(out.round(3).to_string(index=False))
