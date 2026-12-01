# Preprint check (second version, closed computation 2). Runs on the released data of this repository. Original file: код/08_split_intersection.py
"""Закрытое вычисление 2 второй версии. Пересечение тестовых кандидатов тематической модели (4 280 постов после
префильтра из тестовой части разбиения) с внешним разбиением модели направления по ключу (канал, сообщение).
Вопрос: сколько из 538 пар, на которых считана сквозная точность двух моделей (0,846), лежат в обучающем пуле
модели направления (train, внутри которого выделялась валидация), а сколько в её тесте.
Входы: репозиторий/data/labels/topic_test_candidates_predictions.parquet, direction_model_split.parquet.
Выход: результаты/08_split_intersection.csv, реестр 08_split_intersection.jsonl.
Ожидаемое для сверки (11_РЕШЕНИЯ, evidence Астры): 433 из 538 покрытых пар в обучающем пуле направления; 542 из 663 релевантных постов.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("08_split_intersection")
REPO = prj.DATA / "labels"  # repository: released labels
c = pd.read_parquet(REPO / "topic_test_candidates_predictions.parquet")
d = pd.read_parquet(REPO / "direction_model_split.parquet")
keys = ["channel_id", "message_id"]
q = c.merge(d[keys + ["split"]].rename(columns={"split": "direction_split"}), on=keys, how="left", validate="one_to_one")
rel = q[q.relevant == 1]
posts = rel.direction_split.value_counts(dropna=False)
rows = [{"уровень": "релевантные тестовые посты темы", "посыл": "все", "всего": int(len(rel)),
         "в_обучающем_пуле_направления": int(posts.get("train", 0)), "в_тесте_направления": int(posts.get("test", 0)),
         "вне_разбиения_направления": int(len(rel) - posts.get("train", 0) - posts.get("test", 0))}]
tot = {"всего": 0, "train": 0, "test": 0}
for i in range(1, 6):
    x = q[q[f"t{i}_relevant"].astype(bool) & q[f"pred_t{i}"].astype(bool)]
    tr = int((x.direction_split == "train").sum()); te = int((x.direction_split == "test").sum())
    rows.append({"уровень": "покрытые пары (серебряная метка и предсказание темы совпали)", "посыл": f"t{i}", "всего": int(len(x)),
                 "в_обучающем_пуле_направления": tr, "в_тесте_направления": te, "вне_разбиения_направления": int(len(x) - tr - te)})
    tot["всего"] += len(x); tot["train"] += tr; tot["test"] += te
rows.append({"уровень": "покрытые пары, все посылы", "посыл": "все", "всего": tot["всего"],
             "в_обучающем_пуле_направления": tot["train"], "в_тесте_направления": tot["test"],
             "вне_разбиения_направления": tot["всего"] - tot["train"] - tot["test"]})
out = pd.DataFrame(rows)
t = save_tab(out, "08_split_intersection.csv")
E = "пересечение выпущенных разбиений по ключу (канал, сообщение)"
reg.num("сплиты_релевантных_тестовых_постов", len(rel), E, t, nd=0)
reg.num("сплиты_релевантных_в_обучении_направления", int(posts.get("train", 0)), E, t, nd=0)
reg.num("сплиты_релевантных_в_тесте_направления", int(posts.get("test", 0)), E, t, nd=0)
reg.num("сплиты_покрытых_пар", tot["всего"], E, t, nd=0)
reg.num("сплиты_покрытых_пар_в_обучении_направления", tot["train"], E, t, nd=0)
reg.num("сплиты_покрытых_пар_в_тесте_направления", tot["test"], E, t, nd=0)
reg.num("сплиты_покрытых_пар_в_обучении_направления_%", 100 * tot["train"] / tot["всего"], E, t, nd=1)
reg.save()
print(out.to_string(index=False))
