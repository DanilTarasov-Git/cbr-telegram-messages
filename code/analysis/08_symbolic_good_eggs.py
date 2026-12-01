# Eggs as a symbolic good: price, noticed increases (inFOM aggregates), posts mentioning eggs.
# NEEDS POST TEXTS: rehydrate first (code/rehydrate/). Output table 08_eggs_by_month.csv is released. Original file: 08_symbolic_good.py
"""Р8. Товар-символ: яйца в трёх измерениях — цена (Росстат, недельно), заметили (инФОМ), написали (корпус).

Единое определение доли: посты, у которых хотя бы одна пара «пост × посыл» направлена «против»; доля тех,
в тексте которых есть основа «яйц», по календарным месяцам по Москве; парная мера — доля просмотров.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa
from scipy import stats

reg = Registry("08_symbolic_good")
E = "описательный факт"
c = read_corpus(["post_uid", "post_date", "text", "views"])
c["dt"] = to_msk(c.post_date); c["month"] = c.dt.dt.strftime("%Y-%m")
c = c[c.month.isin(MONTHS)]
c["egg"] = c.text.fillna("").str.lower().str.contains("яйц", regex=False)
c["views"] = c.views.fillna(0)
pr = pairs_long()
minus_posts = set(pr[pr.plus == 0].post_uid)
m = c[c.post_uid.isin(minus_posts)]
mon = m.groupby("month").apply(lambda x: pd.Series({"постов_против": len(x), "с_яйцами": int(x.egg.sum()), "доля_%": 100 * x.egg.mean(),
                                                    "доля_просм_%": 100 * x.views[x.egg].sum() / x.views.sum()})).reset_index()
noticed = pd.read_csv(EXT / "10_infom_noticed_price_rises_by_good.csv")
noticed = noticed[noticed.товар_или_услуга == "яйца"].set_index("месяц").доля_заметивших_рост_процент
mon["заметили_рост_цен_на_яйца_%"] = mon.month.map(noticed)
wp = pd.read_csv(EXT / "10_rosstat_weekly_prices_by_good.csv")
wp = wp[wp.товар == "Яйца куриные, 10 шт."].copy(); wp["дата"] = pd.to_datetime(wp.дата)
wp["мес"] = wp.дата.dt.strftime("%Y-%m")
mon["цена_10_яиц_руб"] = mon.month.map(wp.groupby("мес").средняя_цена_руб.mean())
t = save_tab(mon, "08_eggs_by_month.csv")
dec = mon.set_index("month")
reg.num("яйца_доля_постов_против_дек2023_%", dec.loc["2023-12", "доля_%"], E, t, nd=0)
reg.num("яйца_доля_постов_против_дек2023_%_точно", dec.loc["2023-12", "доля_%"], E, t, nd=1)
reg.num("яйца_доля_просмотров_против_дек2023_%", dec.loc["2023-12", "доля_просм_%"], E, t, nd=0)
reg.num("яйца_доля_постов_против_апр2024_%", dec.loc["2024-04", "доля_%"], E, t, nd=0)
quiet = dec.loc[["2023-06", "2023-07", "2023-08", "2023-09", "2024-06", "2024-07", "2024-08"], "доля_%"]
reg.num("яйца_доля_постов_против_спокойные_месяцы_медиана_%", quiet.median(), E, t, nd=1)
reg.num("яйца_постов_против_дек2023", int(dec.loc["2023-12", "с_яйцами"]), E, t, nd=0)
for mm in ["2023-06", "2023-11", "2023-12", "2024-01", "2024-04", "2024-08"]:
    reg.num(f"яйца_заметили_{mm}_%", noticed[mm], "описательный факт (инФОМ)", t, nd=0)
reg.num("яйца_цена_июнь2023_руб", dec.loc["2023-06", "цена_10_яиц_руб"], "описательный факт (Росстат)", t, nd=0)
reg.num("яйца_цена_дек2023_руб", dec.loc["2023-12", "цена_10_яиц_руб"], "описательный факт (Росстат)", t, nd=0)
reg.num("яйца_рост_цены_июнь_дек_%", 100 * (dec.loc["2023-12", "цена_10_яиц_руб"] / dec.loc["2023-06", "цена_10_яиц_руб"] - 1), "описательный факт (Росстат)", t, nd=0)
reg.num("яйца_корр_цена_и_заметили", stats.pearsonr(mon["цена_10_яиц_руб"], mon["заметили_рост_цен_на_яйца_%"])[0], "корреляция (15 месяцев)", t, nd=2)

# недели: цена, посты о яйцах во всём корпусе
c["week"] = c.dt.dt.tz_localize(None).dt.to_period("W-SUN").dt.start_time
wk = c.groupby("week").agg(постов=("egg", "size"), о_яйцах=("egg", "sum")).reset_index()
wk["доля_о_яйцах_%"] = 100 * wk.о_яйцах / wk.постов
wpw = wp.groupby(wp.дата.dt.to_period("W-SUN").dt.start_time).средняя_цена_руб.mean()
wk["цена"] = wk.week.map(wpw)
wk["рост_цены_к_прошлой_неделе_%"] = 100 * wk.цена.pct_change()
t2 = save_tab(wk, "08_eggs_by_week.csv")
base = wk[wk.week < "2023-10-01"]["доля_о_яйцах_%"].median()
first_post = wk[(wk.week >= "2023-10-01") & (wk["доля_о_яйцах_%"] > 2 * base)].week.min()
first_price = wk[wk["рост_цены_к_прошлой_неделе_%"] > 2].week.min()
peak_post = wk.loc[wk["доля_о_яйцах_%"].idxmax(), "week"]
peak_price = wk.loc[wk["рост_цены_к_прошлой_неделе_%"].idxmax(), "week"]
for k, v in [("неделя_первого_роста_цены_более_2%", first_price), ("неделя_первого_всплеска_постов", first_post),
             ("неделя_пика_постов", peak_post), ("неделя_пика_роста_цены", peak_price)]:
    reg.num(f"яйца_{k}", v.strftime("%d.%m.%Y"), E, t2, nd=None)
    print(k, v.date())
reg.num("яйца_пик_доли_постов_о_яйцах_нед_%", wk["доля_о_яйцах_%"].max(), E, t2, nd=1)
reg.num("яйца_фон_доли_постов_о_яйцах_нед_%", base, E, t2, nd=2)
reg.save()
print(mon.round(1).to_string())
