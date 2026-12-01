# Preprint check (stage 2a, item 1): hourly profile of post-message pairs counted from the 13:30 press release
# (Figure 4, top panel). Runs on the released data. Original file: код/03_hourly_profile_from_release.py
"""Этап 2а, пункт 1. Часовой профиль пар «пост × посыл» вокруг пресс-релиза с отсчётом от 13:30.

Копия логики `ЦБ_статья_итог/код/03_first_hours_window.py` с одним изменением: часовые интервалы
[13:30 + k ч, 13:30 + (k+1) ч) вместо календарных часов [13:00, 14:00). Фон: среднее число пар в тот же
интервал (день недели и час начала интервала) вне окон ±3 суток вокруг всех заседаний. Доли 34% и 62%
здесь не пересчитываются: в исходном скрипте они и так считаются от точного времени релиза.
Выход: результаты/03_hourly_profile_from_release.csv (среднее по десяти плановым заседаниям),
       результаты/03_hourly_profile_from_release_by_meeting.csv, реестр 03_hourly_profile_from_release.jsonl.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("03_hourly_profile_from_release")
pr = prj.pairs_long()
pr = pr[pr.month.isin(prj.MONTHS)].copy()
OFF = pd.Timedelta(minutes=30)
pr["bin"] = (pr.dt - OFF).dt.floor("h") + OFF          # интервалы, начинающиеся в :30
mt = prj.meeting_times("planned")
allm = [pd.Timestamp(d, tz=prj.MSK) for d in prj.ALL_MEET]

days = pd.date_range("2023-06-01", "2024-08-31", freq="D", tz=prj.MSK)
near = pd.Series(False, index=days)
for m in allm:
    near[(days >= m - pd.Timedelta(days=3)) & (days <= m + pd.Timedelta(days=3))] = True

bins = pd.date_range("2023-06-01 00:30", "2024-08-31 23:30", freq="h", tz=prj.MSK)
hc = pr.groupby("bin").size().reindex(bins, fill_value=0)
hv = pr.groupby("bin").views.sum().reindex(bins, fill_value=0)
hd = pd.DataFrame({"n": hc.values, "v": hv.values}, index=bins)
hd["wd"] = hd.index.dayofweek; hd["hr"] = hd.index.hour
hd["near"] = near.reindex(hd.index.floor("D")).values
base = hd[~hd.near].groupby(["wd", "hr"]).n.mean()
base_v = hd[~hd.near].groupby(["wd", "hr"]).v.mean()
reg.num("фон_дней_без_заседаний_пятниц", int(sum(1 for d in days if d.dayofweek == 4 and not near[d])), "описательный факт", nd=0)

prof = []
for m in mt:
    for k in range(-24, 121):
        t0 = m + pd.Timedelta(hours=k)
        if t0 not in hd.index:
            continue
        prof.append({"заседание": m.date().isoformat(), "час_от_релиза": k, "пар": hd.at[t0, "n"],
                     "просмотров": hd.at[t0, "v"], "фон": base[(t0.dayofweek, t0.hour)],
                     "фон_просмотров": base_v[(t0.dayofweek, t0.hour)]})
prof = pd.DataFrame(prof)
avg = prof.groupby("час_от_релиза")[["пар", "фон", "просмотров", "фон_просмотров"]].mean().reset_index()
t = save_tab(avg, "03_hourly_profile_from_release.csv")
save_tab(prof, "03_hourly_profile_from_release_by_meeting.csv")
E = "описательный факт (отсчёт часов от 13:30, фон того же дня недели и интервала)"
h0 = avg[avg.час_от_релиза == 0].iloc[0]
reg.num("первый_час_от_релиза_пар_в_среднем", h0.пар, E, t, nd=1)
reg.num("первый_час_от_релиза_фон", h0.фон, E, t, nd=1)
reg.num("первый_час_от_релиза_к_фону_раз", h0.пар / h0.фон, E, t, nd=1)
reg.num("первый_час_от_релиза_к_фону_раз_округл", h0.пар / h0.фон, E, t, nd=0)
h1 = avg[avg.час_от_релиза == 1].iloc[0]
reg.num("второй_час_от_релиза_к_фону_раз", h1.пар / h1.фон, E, t, nd=1)
h2 = avg[avg.час_от_релиза == 2].iloc[0]
reg.num("третий_час_от_релиза_к_фону_раз", h2.пар / h2.фон, E, t, nd=1)
for k in range(0, 6):
    r = avg[avg.час_от_релиза == k].iloc[0]
    reg.num(f"час_{k}_от_релиза_пар", r.пар, E, t, nd=1)
    reg.num(f"час_{k}_от_релиза_фон", r.фон, E, t, nd=1)
# для сверки: старое определение (календарный час 13:00–14:00), как в НИРС
pr["h"] = pr.dt.dt.floor("h")
hours = pd.date_range("2023-06-01 00:00", "2024-08-31 23:00", freq="h", tz=prj.MSK)
hc2 = pr.groupby("h").size().reindex(hours, fill_value=0)
hd2 = pd.DataFrame({"n": hc2.values}, index=hours); hd2["wd"] = hd2.index.dayofweek; hd2["hr"] = hd2.index.hour
hd2["near"] = near.reindex(hd2.index.floor("D")).values
base2 = hd2[~hd2.near].groupby(["wd", "hr"]).n.mean()
old = np.mean([hd2.at[m.floor("h"), "n"] for m in mt]); oldb = np.mean([base2[(m.floor("h").dayofweek, m.floor("h").hour)] for m in mt])
reg.num("старое_определение_13_00_пар", old, "сверка со старым определением (НИРС)", nd=1)
reg.num("старое_определение_13_00_к_фону_раз", old / oldb, "сверка со старым определением (НИРС)", nd=1)
# концентрация первых суток (без изменений, от точного времени релиза), для сверки
def conc(df, t0s):
    a = b = c3 = 0.0
    for m in t0s:
        s = df[(df.dt >= m) & (df.dt < m + pd.Timedelta(hours=24))]
        a += len(s); b += (s.dt < m + pd.Timedelta(hours=1)).sum(); c3 += (s.dt < m + pd.Timedelta(hours=3)).sum()
    return b / a, c3 / a
c1, c3 = conc(pr, mt)
reg.num("первые_сутки_доля_в_первый_час_%_сверка", 100 * c1, "сверка (как в НИРС, от 13:30)", nd=1)
reg.num("первые_сутки_доля_в_три_часа_%_сверка", 100 * c3, "сверка (как в НИРС, от 13:30)", nd=1)
reg.save()
print(avg[(avg.час_от_релиза >= -2) & (avg.час_от_релиза <= 6)].round(2).to_string(index=False))
print("first hour from 13:30:", round(h0.пар, 1), "background", round(h0.фон, 2), "ratio", round(h0.пар / h0.фон, 2),
      "| old 13:00 definition:", round(old, 1), round(old / oldb, 2), "| conc", round(100 * c1, 2), round(100 * c3, 2))
