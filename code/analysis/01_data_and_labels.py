# Section 3 (data) and Appendix A: corpus size, channels, pre-filter, relevant posts and pairs, filter recall on the reference sample.
# Runs on the released data. Original file: 01_data_and_labels.py
"""Р1. Данные и метки: объём корпуса, каналы, фильтр, релевантные посты и пары, доля агентств,
полнота фильтра по эталону, устойчивость числа пар к порогу."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa

reg = Registry("01_data_and_labels")
c = read_corpus(["channel_id", "channel_name", "message_id", "post_date", "views", "prefilter_pass", "bert_topic_any"])
c["dt"] = to_msk(c.post_date)
c["month"] = c.dt.dt.strftime("%Y-%m")
c["views"] = c.views.fillna(0)
E = "описательный факт"
reg.num("постов_в_корпусе", len(c), E, nd=0)
reg.num("каналов_идентификаторов", c.channel_id.nunique(), E, nd=0)
reg.num("каналов_имён", c.channel_name.nunique(), E, nd=0)
reg.num("месяцев_окна", len(MONTHS), E, nd=0)
reg.num("постов_за_пределами_окна_по_Москве", int((~c.month.isin(MONTHS)).sum()), E, nd=0)
pm = c[c.month.isin(MONTHS)].groupby("month").size()
reg.num("постов_в_месяц_мин", int(pm.min()), E, nd=0)
reg.num("постов_в_месяц_макс", int(pm.max()), E, nd=0)
reg.num("прошли_фильтр", int(c.prefilter_pass.sum()), E, nd=0)
reg.num("прошли_фильтр_%", 100 * c.prefilter_pass.mean(), E, nd=1)
reg.num("релевантных_постов", int(c.bert_topic_any.fillna(0).sum()), E, nd=0)
reg.num("релевантных_постов_%_корпуса", 100 * c.bert_topic_any.fillna(0).mean(), E, nd=1)
reg.num("медиана_просмотров_поста", float(c.views.median()), E, nd=0)

c["тип"] = c.channel_name.map(ctype)
by = c.groupby("тип").agg(каналов=("channel_id", "nunique"), постов=("views", "size"), просмотров=("views", "sum")).reset_index()
by["доля_постов_%"] = 100 * by.постов / by.постов.sum()
by["доля_просмотров_%"] = 100 * by.просмотров / by.просмотров.sum()
t = save_tab(by, "01_channel_types_corpus.csv")
ag = by[by.тип == "агентства и СМИ"].iloc[0]
reg.num("агентств_каналов", int(ag.каналов), E, t, nd=0)
reg.num("агентства_доля_постов_%", ag["доля_постов_%"], E, t)
reg.num("агентства_доля_просмотров_%", ag["доля_просмотров_%"], E, t)
for _, r in by.iterrows():
    reg.num(f"каналов_типа_{r.тип}", int(r.каналов), E, t, nd=0)

# пары
pr = pairs_long()
reg.num("пар_пост_посыл", len(pr), E, nd=0)
reg.num("постов_с_двумя_и_более_посылами", int((pr.groupby("post_uid").size() >= 2).sum()), E, nd=0)
for tk in TKEYS:
    reg.num(f"пар_{tk}", int((pr.theme == tk).sum()), E, nd=0)
    reg.num(f"порог_{tk}", THRESH[tk], "свойство меток", nd=2)

# полнота фильтра по эталону: посты эталона, найденные в корпусе
g = pd.read_parquet(GOLD, columns=["channel_id", "message_id", "relevant", "source"])
reg.num("эталон_постов", len(g), E, nd=0)
reg.num("эталон_релевантных", int(g.relevant.sum()), E, nd=0)
m = g.merge(c[["channel_id", "message_id", "prefilter_pass", "views"]], on=["channel_id", "message_id"], how="left")
found = m[m.prefilter_pass.notna()]
reg.num("эталон_найдено_в_корпусе", len(found), E, nd=0)
rel = found[found.relevant == True]  # noqa
reg.num("полнота_фильтра_по_эталону_%", 100 * rel.prefilter_pass.mean(), "описательный факт (верхняя оценка)", nd=1)
reg.num("полнота_фильтра_по_эталону_просмотры_%", 100 * wmean(rel.prefilter_pass, rel.views), "описательный факт (верхняя оценка)", nd=1)
nonrel = found[found.relevant == False]  # noqa
reg.num("эталон_нерелевантные_прошли_фильтр_%", 100 * nonrel.prefilter_pass.mean(), E, nd=0)

# устойчивость числа пар к порогу: сколько пар при порогах 0,5 и 0,95/0,99
p = load_preds([f"prob_{tk}" for tk in TKEYS])
rows = []
for tk in TKEYS:
    for thr in [0.5, THRESH[tk], 0.95, 0.99]:
        rows.append({"посыл": tk, "порог": thr, "постов": int((p[f"prob_{tk}"] >= thr).sum())})
thr = pd.DataFrame(rows)
save_tab(thr, "01_posts_by_threshold.csv")

# метрики меток из документа о моделях (опубликованное свойство меток, не расчёт этой работы)
for k, v, nd in [("F1_тема_t1", 0.844, 2), ("F1_тема_t2", 0.533, 2), ("F1_тема_t3", 0.495, 2), ("F1_тема_t4", 0.555, 2),
                 ("F1_тема_t5", 0.853, 2), ("точность_направления", 0.762, 2), ("направление_человек_нейтрально_%", 26, 0),
                 ("согласие_человека_со_знаком_эталона_%", 78, 0), ("согласие_человека_со_знаком_модели_%", 82, 0)]:
    reg.num(k, v, "свойство меток: 3_контекст/качество_разметки (документ о моделях и ручной проверке)", nd=nd)
reg.save()
print(by.round(1).to_string())
