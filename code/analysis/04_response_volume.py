# Response volume after posts towards and against a message (regression with controls).
# Runs on the released data (needs statsmodels). Original file: 04_response_volume.py
"""Р4. Объём отклика: сколько релевантных постов других каналов выходит за шесть часов после поста «к посылу»
и после поста «против» (повтор проверки курсовой в определениях этой папки).

Единица — релевантный пост, у которого все пары имеют одно направление. Исход — log(1 + число релевантных постов
других каналов за 6 часов после). Контроли: посыл, месяц, день заседания, log(1 + фон за 6 часов до).
Плацебо — то же для окна «до поста» (без контроля фона)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa
import statsmodels.formula.api as smf

reg = Registry("04_response_volume")
pr = pairs_long()
pr = pr[pr.month.isin(MONTHS)]
g = pr.groupby("post_uid").agg(dt=("dt", "first"), ch=("channel_id", "first"), month=("month", "first"), theme=("theme", "first"),
                              plus_mean=("plus", "mean"), views=("views", "first"))
g = g[g.plus_mean.isin([0, 1])].copy()
g["minus"] = (g.plus_mean == 0).astype(int)
allp = pr.drop_duplicates("post_uid")[["dt", "channel_id"]].sort_values("dt")
T = allp.dt.values.astype("datetime64[s]").astype(np.int64)
CHN = allp.channel_id.values
t0 = g.dt.values.astype("datetime64[s]").astype(np.int64)
H = 6 * 3600


def count(lo, hi, ch):
    a = np.searchsorted(T, lo, "right"); b = np.searchsorted(T, hi, "right")
    tot = b - a
    own = np.array([(CHN[i:j] == c).sum() for i, j, c in zip(a, b, ch)])
    return tot - own


g["fwd"] = count(t0, t0 + H, g.ch.values)
g["bwd"] = count(t0 - H - 1, t0 - 1, g.ch.values)
md = set(pd.Timestamp(d, tz=MSK).date() for d in ALL_MEET)
g["meet"] = g.dt.dt.date.isin(md).astype(int)
g["lf"] = np.log1p(g.fwd); g["lb"] = np.log1p(g.bwd)
m1 = smf.ols("lf ~ minus + C(theme) + C(month) + meet + lb", g).fit(cov_type="HC1")
m0 = smf.ols("lb ~ minus + C(theme) + C(month) + meet", g).fit(cov_type="HC1")
E = "оценка с контролем"
reg.num("постов_в_регрессии", len(g), E, nd=0)
reg.num("среднее_после_к_посылу", g[g.minus == 0].fwd.mean(), E, nd=1)
reg.num("среднее_после_против", g[g.minus == 1].fwd.mean(), E, nd=1)
b = m1.params["minus"]
reg.num("коэф_против_вперёд", b, E, nd=2)
reg.num("после_против_меньше_постов_%", 100 * (1 - np.exp(b)), E, nd=0)
reg.num("коэф_против_вперёд_p", m1.pvalues["minus"], E, nd=3)
reg.num("коэф_против_назад", m0.params["minus"], "плацебо (обратное окно)", nd=2)
reg.num("отношение_вперёд_к_назад", b / m0.params["minus"], E, nd=1)
for tk in TKEYS:
    mm = smf.ols("lf ~ minus + C(month) + meet + lb", g[g.theme == tk]).fit(cov_type="HC1")
    reg.num(f"коэф_против_вперёд_{tk}", mm.params["minus"], E, nd=2)
reg.save()
print(m1.params["minus"], m1.pvalues["minus"], m0.params["minus"], len(g))
