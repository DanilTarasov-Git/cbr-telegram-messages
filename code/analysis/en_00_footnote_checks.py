# Preprint check (stage 2a, items 2 and 8): numbers for footnotes (UTC bounds of the corpus, tied Hawkes timestamps,
# working thresholds, composition of the reference sample). Runs on the released data; the count of meetings with
# release texts needs the Bank of Russia documents (skipped otherwise). Original file: код/00_footnote_checks.py
"""Этап 2а, пункты 2 и 8. Числа для сносок и для переписанного абзаца о разметке, пересчитанные по исходным файлам:
границы корпуса по UTC (посты после 31 августа 2024 по Москве), совпавшие временные метки событий Хоукса,
рабочие пороги тематической модели, состав эталона (5 257 постов, 3 433 с посылом, пары с направлением),
число заседаний с текстами пресс-релиза. Выход: результаты/00_footnote_checks.csv, реестр 00_footnote_checks.jsonl.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("00_footnote_checks")
E = "описательный факт"
c = pd.read_parquet(prj.CORPUS, columns=["post_date", "bert_topic_any", "channel_id"])
dt = pd.to_datetime(c.post_date, utc=True); msk = dt.dt.tz_convert(prj.MSK)
late = msk >= pd.Timestamp("2024-09-01", tz=prj.MSK)
reg.num("постов_в_корпусе", len(c), E, nd=0); reg.num("каналов", c.channel_id.nunique(), E, nd=0)
reg.num("постов_после_31_августа_по_москве", int(late.sum()), E, nd=0)
reg.num("релевантных_после_31_августа_по_москве", int(c.bert_topic_any[late].fillna(0).sum()), E, nd=0)
reg.num("корпус_utc_начало", str(dt.min()), E, nd=None); reg.num("корпус_utc_конец", str(dt.max()), E, nd=None)
e = pd.read_csv(prj.REF_TAB / "06_hawkes_event_decomposition.csv", usecols=["dt"])  # repository: released table
reg.num("хоукс_событий", len(e), E, nd=0)
reg.num("хоукс_событий_с_совпавшей_меткой", int(e.dt.duplicated(keep=False).sum()), E, nd=0)
reg.num("хоукс_пар_совпавших_меток", int(e.dt.duplicated().sum()), E, nd=0)
p = pd.read_parquet(prj.PREDS, columns=[f"prob_t{i}" for i in range(1, 6)] + [f"pred_t{i}" for i in range(1, 6)])
for i, thr in enumerate([.80, .85, .90, .93, .95], 1):
    reg.num(f"мин_вероятность_положительных_t{i}", float(p.loc[p[f"pred_t{i}"] == 1, f"prob_t{i}"].min()), "свойство меток", nd=3)
    reg.num(f"рабочий_порог_t{i}", thr, "свойство меток (common.py проекта)", nd=2)
g = pd.read_parquet(prj.GOLD, columns=["relevant"] + [f"t{i}_relevant" for i in range(1, 6)] + [f"t{i}_direction" for i in range(1, 6)])
reg.num("эталон_постов", len(g), E, nd=0)
reg.num("эталон_с_хотя_бы_одним_посылом", int((g[[f"t{i}_relevant" for i in range(1, 6)]].fillna(0).astype(int).sum(axis=1) > 0).sum()), E, nd=0)
d = g[[f"t{i}_direction" for i in range(1, 6)]].stack()
reg.num("эталон_пар_с_направлением", int((d != "").sum()), E, nd=0)
reg.num("эталон_пар_к_посылу", int((d == "+").sum()), E, nd=0); reg.num("эталон_пар_против", int((d == "-").sum()), E, nd=0)
# repository: the Bank of Russia meeting documents (press releases, statements) are not redistributed; put the
# folders <YYYY-MM-DD>/ from cbr.ru into data/external/cbr_meeting_documents/ to repeat this count.
MD = prj.DATA / "external" / "cbr_meeting_documents"
if MD.exists():
    have = [m.date().isoformat() for m in prj.meeting_times("planned") if (MD / m.date().isoformat()).exists()]
    reg.num("заседаний_с_текстами_релиза", len(have), E, nd=0)
    reg.num("заседания_без_текстов", "; ".join(m.date().isoformat() for m in prj.meeting_times("planned") if m.date().isoformat() not in have), E, nd=None)
else:
    print("[en_00] meeting documents not found: count of meetings with release texts skipped")
reg.save()
pd.DataFrame(reg.items)[["key", "value", "evidence"]].to_csv(RES_EN / "00_footnote_checks.csv", index=False)
print(pd.DataFrame(reg.items)[["key", "value"]].to_string(index=False))
