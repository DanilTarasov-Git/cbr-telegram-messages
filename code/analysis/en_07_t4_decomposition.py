# Preprint check (second version, closed computation 1). Runs on the released data of this repository. Original file: код/07_t4_decline_decomposition.py
"""Закрытое вычисление 1 второй версии. Разложение падения эха посыла о спросе (t4) между фазой 0–3 часа и
фазой 24–72 часа после пресс-релиза на компоненту изменения внутри каналов, присутствующих в обеих фазах,
компоненту состава (перераспределение веса между теми же каналами), вход каналов (есть только в поздней фазе)
и выход каналов (есть только в ранней). Метод Китагавы в симметричной форме, как в аудиты/астра/independent_checks.py,
но по выпущенным меткам репозитория этой папки (репозиторий/data/labels/relevant_posts_labels.parquet) и
списку каналов (репозиторий/data/channels.csv); каналы объединяются по заседаниям.

Формулы (w — доля пар канала в фазе, p — эхо канала в фазе, индексы 0 ранняя и 1 поздняя фаза):
  within   = Σ_общие (w0+w1)/2 · (p1−p0);   composition = Σ_общие (p0+p1)/2 · (w1−w0);
  entry    = Σ_только_поздние w1·p1;       exit = −Σ_только_ранние w0·p0;   сумма четырёх = p̄1 − p̄0.
Варианты: все каналы и агентства; десять плановых заседаний и восемь с текстами релизов (без 9 июня и 21 июля 2023).
Выход: результаты/07_t4_decline_decomposition.csv, реестр 07_t4_decline_decomposition.jsonl.
Ожидаемое для сверки (11_РЕШЕНИЯ, evidence Астры): около 60% падения внутри общих каналов на всех каналах.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("07_t4_decline_decomposition")
REPO = prj.DATA  # repository: released data folder
p = pd.read_parquet(REPO / "labels" / "relevant_posts_labels.parquet")
ch = pd.read_csv(REPO / "channels.csv")
news_ids = set(ch.loc[ch.type_ru == "агентства и СМИ", "channel_id"])
p["dt"] = pd.to_datetime(p.post_date, utc=True).dt.tz_convert("Europe/Moscow")
p = p[p.pred_t4 == 1].copy()
p["plus"] = (p.t4_direction_pred == "+").astype(int)
meetings = ["2023-06-09", "2023-07-21", "2023-09-15", "2023-10-27", "2023-12-15",
            "2024-02-16", "2024-03-22", "2024-04-26", "2024-06-07", "2024-07-26"]
PHASES = {"early": (0, 3), "late": (24, 72)}
rows = []
for n in (10, 8):
    parts = []
    for date in meetings[-n:]:
        start = pd.Timestamp(date + " 13:30", tz="Europe/Moscow")
        h = (p.dt - start).dt.total_seconds() / 3600
        for label, (a, b) in PHASES.items():
            s = p[(h >= a) & (h < b)].copy(); s["phase"] = label; s["meeting"] = date; parts.append(s)
    z = pd.concat(parts)
    for scope in ("all", "news"):
        zz = z if scope == "all" else z[z.channel_id.isin(news_ids)]
        g = zz.groupby(["channel_id", "phase"]).plus.agg(["count", "mean"]).unstack("phase")
        n0 = g["count"]["early"].fillna(0); n1 = g["count"]["late"].fillna(0)
        w0 = n0 / n0.sum(); w1 = n1 / n1.sum(); p0 = g["mean"]["early"]; p1 = g["mean"]["late"]
        common = (n0 > 0) & (n1 > 0)
        within = float(((w0 + w1) / 2 * (p1 - p0))[common].sum())
        comp = float(((p0 + p1) / 2 * (w1 - w0))[common].sum())
        entry = float((w1 * p1)[(n0 == 0) & (n1 > 0)].sum())
        exit_ = float(-(w0 * p0)[(n1 == 0) & (n0 > 0)].sum())
        e0 = float(zz[zz.phase == "early"].plus.mean()); e1 = float(zz[zz.phase == "late"].plus.mean())
        total = e1 - e0
        rec = {"заседаний": n, "каналы": "все" if scope == "all" else "агентства и СМИ",
               "пар_0_3ч": int(n0.sum()), "пар_24_72ч": int(n1.sum()), "каналов_в_обеих_фазах": int(common.sum()),
               "каналов_только_рано": int(((n1 == 0) & (n0 > 0)).sum()), "каналов_только_поздно": int(((n0 == 0) & (n1 > 0)).sum()),
               "эхо_0_3ч_%": 100 * e0, "эхо_24_72ч_%": 100 * e1, "падение_пп": 100 * total,
               "внутри_общих_каналов_пп": 100 * within, "состав_общих_каналов_пп": 100 * comp,
               "вход_каналов_пп": 100 * entry, "выход_каналов_пп": 100 * exit_,
               "доля_падения_внутри_общих_%": 100 * within / total, "доля_состав_%": 100 * comp / total,
               "доля_вход_%": 100 * entry / total, "доля_выход_%": 100 * exit_ / total,
               "проверка_суммы": within + comp + entry + exit_ - total}
        rows.append(rec)
out = pd.DataFrame(rows)
t = save_tab(out, "07_t4_decline_decomposition.csv")
E = "разложение Китагавы по выпущенным меткам (описательное, без интервалов; каналы объединены по заседаниям)"
for r in rows:
    k = f"разлож_t4_{r['заседаний']}зас_{'все' if r['каналы']=='все' else 'агентства'}"
    reg.num(f"{k}_эхо_0_3ч_%", r["эхо_0_3ч_%"], E, t, nd=1)
    reg.num(f"{k}_эхо_24_72ч_%", r["эхо_24_72ч_%"], E, t, nd=1)
    reg.num(f"{k}_падение_пп", r["падение_пп"], E, t, nd=1)
    reg.num(f"{k}_внутри_общих_пп", r["внутри_общих_каналов_пп"], E, t, nd=1)
    reg.num(f"{k}_доля_внутри_общих_%", r["доля_падения_внутри_общих_%"], E, t, nd=0)
    reg.num(f"{k}_доля_состав_%", r["доля_состав_%"], E, t, nd=0)
    reg.num(f"{k}_доля_вход_%", r["доля_вход_%"], E, t, nd=0)
    reg.num(f"{k}_доля_выход_%", r["доля_выход_%"], E, t, nd=0)
    reg.num(f"{k}_каналов_в_обеих_фазах", r["каналов_в_обеих_фазах"], E, t, nd=0)
    reg.num(f"{k}_пар_0_3ч", r["пар_0_3ч"], E, t, nd=0); reg.num(f"{k}_пар_24_72ч", r["пар_24_72ч"], E, t, nd=0)
r = rows[0]
reg.num("разлож_t4_доля_не_внутри_%", 100 - r["доля_падения_внутри_общих_%"], E, t, nd=0,
        note="состав, вход и выход каналов вместе; все каналы, десять заседаний")
reg.save()
print(out.round(2).to_string(index=False))
