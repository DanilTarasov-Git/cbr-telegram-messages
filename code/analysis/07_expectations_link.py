# Media layer and household inflation expectations (inFOM), 24 regressions with BH and family-wise permutation.
# NEEDS the inFOM workbook stat_Infl_exp_24-08.xlsx from cbr.ru in data/external/infom/ (not redistributed).
# Its output table 07_monthly_panel.csv is released in data/tables/paper/. Original file: 07_expectations_link.py
"""Р7. Связь медиаслоя с ожиданиями населения в одной постановке.

Исход: первая разность медианы ожидаемой инфляции инФОМ (14 разностей, июль 2023 — август 2024).
Медиамеры (за 30 дней до 10-го числа месяца опроса): доля контрнарратива и логарифм объёма, по постам и по просмотрам,
по всем посылам и по посылу о причинах инфляции — 8 мер, в разностях.
Контроли: (а) нет; (б) официальный месячный индекс цен Росстата за предыдущий месяц и ключевая ставка на 10-е число
(в разностях) — основная спецификация; (в) наблюдаемая инфляция того же опроса (для сравнения с прошлыми работами).
Поправки: Бенджамини — Хохберг по 24 коэффициентам; перестановочный тест максимума |t| по семейству.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa
import statsmodels.api as sm
from scipy import stats

reg = Registry("07_expectations_link")
rng = np.random.default_rng(SEED)

# ---------- инФОМ
d = pd.read_excel(INFOM_DIR / "stat_Infl_exp_24-08.xlsx", sheet_name="Данные за все годы", header=None)
dates = pd.to_datetime(d.iloc[1, 1:], errors="coerce")
lab = d[0].astype(str).str.strip()
def row(name):
    i = lab[lab == name].index[0]
    return pd.Series(pd.to_numeric(d.loc[i, 1:].values, errors="coerce"), index=dates.values)
inf = pd.DataFrame({"exp": row("ожидаемая инфляция (в %)"), "obs": row("наблюдаемая инфляция (в %)")})
inf = inf[inf.index.notna()]
inf.index = pd.to_datetime(inf.index).strftime("%Y-%m")
inf = inf.loc[MONTHS]
reg.num("инфом_ожидания_мин", inf.exp.min(), "описательный факт", nd=1)
reg.num("инфом_ожидания_макс", inf.exp.max(), "описательный факт", nd=1)
reg.num("инфом_ожидания_июнь2023", inf.exp["2023-06"], "описательный факт", nd=1)
reg.num("инфом_ожидания_дек2023", inf.exp["2023-12"], "описательный факт", nd=1)
reg.num("инфом_ожидания_апр2024", inf.exp["2024-04"], "описательный факт", nd=1)
reg.num("инфом_ожидания_авг2024", inf.exp["2024-08"], "описательный факт", nd=1)
reg.num("инфом_наблюдаемая_дек2023", inf.obs["2023-12"], "описательный факт", nd=1)

# ---------- официальные ряды
cpi = pd.read_csv(EXT / "10_rosstat_cpi_monthly.csv").set_index("месяц")["ипц_мм_все_товары_и_услуги"] - 100
prev = lambda m: (pd.Period(m, "M") - 1).strftime("%Y-%m")  # noqa
inf["cpi_prev"] = [cpi[prev(m)] for m in MONTHS]
inf["cpi_same"] = [cpi[m] for m in MONTHS]
kr = key_rate_daily()
inf["rate"] = [kr[kr.index <= pd.Timestamp(m + "-10")].iloc[-1] for m in MONTHS]
mp = pd.read_csv(EXT / "10_enterprise_monitoring_monthly.csv").set_index("месяц")["мп_всего_ценовые_ожидания_баланс"]
inf["firms"] = mp.reindex(MONTHS).values
ofz = pd.read_csv(EXT / "10_ofz_in_breakeven_inflation_daily.csv", parse_dates=["дата"]).set_index("дата")["вменённая_инфляция_средняя"]
inf["market"] = [ofz[(ofz.index > pd.Timestamp(m + "-10") - pd.Timedelta(days=30)) & (ofz.index <= pd.Timestamp(m + "-10"))].mean() for m in MONTHS]

# ---------- медиамеры
pr = pairs_long()
def media(win):
    out = []
    for m in MONTHS:
        if win == "30дней":
            b = pd.Timestamp(m + "-10", tz=MSK); a = b - pd.Timedelta(days=30)
        else:
            a = pd.Timestamp(m + "-01", tz=MSK); b = a + pd.offsets.MonthBegin(1)
        s = pr[(pr.dt >= a) & (pr.dt < b)]
        r = {"month": m}
        for scope, x in [("все", s), ("t4", s[s.theme == "t4"])]:
            r[f"контр_посты_{scope}"] = 1 - x.plus.mean()
            r[f"контр_просм_{scope}"] = 1 - wmean(x.plus, x.views)
            r[f"лог_пар_{scope}"] = np.log(len(x))
            r[f"лог_просм_{scope}"] = np.log(x.views.sum())
        out.append(r)
    return pd.DataFrame(out).set_index("month")

MED = media("30дней")
MEDc = media("месяц")
df = inf.join(MED)
t = save_tab(df.reset_index().rename(columns={"index": "month"}), "07_monthly_panel.csv")
D = df.diff().dropna()
# окно медиамер июньской волны 2023 года (11 мая — 10 июня) начинается до корпуса и покрыто данными на треть:
# первая разность (июль минус июнь) — артефакт; исключается (найдено рецензентом, см. рецензии/РАЗБОР_ЗАМЕЧАНИЙ.md)
D_all = D.copy()
D = D.drop("2023-07")
reg.num("разностей", len(D), "описательный факт", nd=0)
reg.num("разностей_всего", len(D_all), "описательный факт", nd=0)

MEAS = list(MED.columns)
CTRL = {"без контроля": [], "официальный индекс цен и ставка": ["cpi_prev", "rate"], "наблюдаемая инфляция того же опроса": ["obs"]}
rows = []
def ols(y, X):
    X = sm.add_constant(X)
    return sm.OLS(y, X).fit()
for meas in MEAS:
    for cn, cc in CTRL.items():
        f = ols(D.exp, D[[meas] + cc])
        rows.append({"мера": meas, "контроль": cn, "коэф": f.params[meas], "t": f.tvalues[meas], "p": f.pvalues[meas], "R2": f.rsquared})
R = pd.DataFrame(rows)
R["p_BH"] = bh(R.p.values)
# перестановочный максимум |t|: переставляем месяцы медиамер совместно
obs_max = R.t.abs().max()
mx = []
Dm = D[MEAS].values
for _ in range(5000):
    pm = rng.permutation(len(D))
    Dp = D.copy(); Dp[MEAS] = Dm[pm]
    tt = []
    for meas in MEAS:
        for cn, cc in CTRL.items():
            tt.append(abs(ols(Dp.exp, Dp[[meas] + cc]).tvalues[meas]))
    mx.append(max(tt))
mx = np.array(mx)
R["p_семейство"] = [(1 + (mx >= abs(x)).sum()) / (1 + len(mx)) for x in R.t]
t = save_tab(R, "07_regressions_24.csv")
E = "оценка с контролем (14 разностей)"
for _, r in R.iterrows():
    k = f"{r.мера}|{r.контроль}"
    reg.num(f"коэф_{k}", r.коэф, E, t, nd=1)
    reg.num(f"p_{k}", r.p, E, t, nd=3)
    reg.num(f"pBH_{k}", r.p_BH, E, t, nd=2)
    reg.num(f"pсем_{k}", r.p_семейство, E, t, nd=2)
reg.num("регрессий_в_семействе", len(R), E, nd=0)
reg.num("значимы_до_поправки", int((R.p < 0.05).sum()), E, nd=0)
reg.num("значимы_после_BH", int((R.p_BH < 0.05).sum()), E, nd=0)
reg.num("минимальный_p_семейства", R.p_семейство.min(), E, nd=2)
reg.num("ожидаемо_ложных_из_24", 0.05 * len(R), E, nd=1)

main = ("контр_посты_все", "официальный индекс цен и ставка")
mr = R[(R.мера == main[0]) & (R.контроль == main[1])].iloc[0]
reg.num("основная_коэф", mr.коэф, E, nd=1)
reg.num("основная_коэф_на_10пп", mr.коэф / 10, E, nd=2)
reg.num("основная_p", mr.p, E, nd=2)
reg.num("основная_pBH", mr.p_BH, E, nd=2)
reg.num("основная_pсем", mr.p_семейство, E, nd=2)
for meas in ["контр_просм_все", "контр_посты_t4", "контр_просм_t4"]:
    x = R[(R.мера == meas) & (R.контроль == main[1])].iloc[0]
    reg.num(f"коэф_{meas}_офиц", x.коэф, E, nd=1); reg.num(f"p_{meas}_офиц", x.p, E, nd=2)
x = R[(R.мера == main[0]) & (R.контроль == "наблюдаемая инфляция того же опроса")].iloc[0]
reg.num("с_наблюдаемой_коэф", x.коэф, E, nd=1); reg.num("с_наблюдаемой_p", x.p, E, nd=2)
x = R[(R.мера == main[0]) & (R.контроль == "без контроля")].iloc[0]
reg.num("без_контроля_коэф", x.коэф, E, nd=1); reg.num("без_контроля_p", x.p, E, nd=2)

fm = ols(D.exp, D[[main[0], "cpi_prev", "rate"]])
se = fm.bse[main[0]]; ci = fm.conf_int().loc[main[0]]
reg.num("основная_ниж_на_10пп", ci[0] / 10, E, nd=1); reg.num("основная_верх_на_10пп", ci[1] / 10, E, nd=1)
reg.num("основная_МОЭ_на_10пп", (1.96 + 0.84) * se / 10, "расчёт минимального обнаружимого эффекта (мощность 80%)", nd=1)
reg.num("ст_откл_изм_контрнарратива_пп", 100 * D[main[0]].std(), "описательный факт", nd=0)
reg.num("ст_откл_изм_ожиданий_пп", D.exp.std(), "описательный факт", nd=1)
reg.num("основная_МОЭ_на_ст_откл", (1.96 + 0.84) * se * D[main[0]].std(), "расчёт минимального обнаружимого эффекта", nd=1)
yy = pd.read_csv(EXT / "10_inflation_yoy_and_rate_monthly.csv").set_index("месяц")["инфляция_гг"]
inf["yoy_prev"] = [yy[prev(m)] for m in MONTHS]
Dy = inf[["exp", "yoy_prev", "rate"]].join(MED).diff().dropna().drop("2023-07")
fy = ols(Dy.exp, Dy[[main[0], "yoy_prev", "rate"]])
reg.num("с_годовой_инфляцией_коэф", fy.params[main[0]], E, nd=1); reg.num("с_годовой_инфляцией_p", fy.pvalues[main[0]], E, nd=2)
reg.num("корр_разностей_ожиданий_и_годовой_инфляции", stats.pearsonr(Dy.exp, Dy.yoy_prev)[0], "корреляция", nd=2)
f14 = ols(D_all.exp, D_all[[main[0], "cpi_prev", "rate"]])
reg.num("с_июнем_коэф", f14.params[main[0]], E, nd=1); reg.num("с_июнем_p", f14.pvalues[main[0]], E, nd=2)

# исключение по одному месяцу, основная спецификация
lo = []
for i in range(len(D)):
    Di = D.drop(D.index[i])
    f = ols(Di.exp, Di[[main[0], "cpi_prev", "rate"]])
    lo.append((D.index[i], f.params[main[0]], f.pvalues[main[0]]))
lo = pd.DataFrame(lo, columns=["без_месяца", "коэф", "p"])
save_tab(lo, "07_main_leave_one_month_out.csv")
reg.num("без_месяца_знак_сохраняется_%", 100 * (lo.коэф > 0).mean(), "проверка устойчивости", nd=0)
reg.num("без_месяца_p_меньше_005_%", 100 * (lo.p < 0.05).mean(), "проверка устойчивости", nd=0)
reg.num("без_месяца_коэф_мин", lo.коэф.min(), "проверка устойчивости", nd=1)
reg.num("без_месяца_коэф_макс", lo.коэф.max(), "проверка устойчивости", nd=1)
worst = lo.loc[lo.p.idxmax()]
reg.num("без_месяца_макс_p", worst.p, "проверка устойчивости", nd=2, note=str(worst.без_месяца))

# календарный месяц как окно
Dc = inf.join(MEDc).diff().dropna()  # календарное окно июня покрыто корпусом полностью
f = ols(Dc.exp, Dc[[main[0], "cpi_prev", "rate"]])
reg.num("календарный_месяц_коэф", f.params[main[0]], E, nd=1); reg.num("календарный_месяц_p", f.pvalues[main[0]], E, nd=2)


# то же семейство для окна «календарный месяц опроса» (проверка, откуда взялся прежний результат)
rc = []
for meas in MEAS:
    for cn, cc in CTRL.items():
        f = ols(Dc.exp, Dc[[meas] + cc])
        rc.append({"мера": meas, "контроль": cn, "коэф": f.params[meas], "p": f.pvalues[meas]})
rc = pd.DataFrame(rc); rc["p_BH"] = bh(rc.p.values)
t = save_tab(rc, "07_regressions_24_calendar_month.csv")
reg.num("календарный_значимы_до_поправки", int((rc.p < 0.05).sum()), E, t, nd=0)
reg.num("календарный_значимы_после_BH", int((rc.p_BH < 0.05).sum()), E, t, nd=0)
reg.num("календарный_основная_pBH", rc[(rc.мера == main[0]) & (rc.контроль == main[1])].p_BH.iloc[0], E, t, nd=2)

# Грейнджер с одним лагом
G = D[["exp", main[0]]].copy()
G["exp_l"] = G.exp.shift(); G["m_l"] = G[main[0]].shift(); G = G.dropna()
f1 = ols(G.exp, G[["exp_l", "m_l"]]); f2 = ols(G[main[0]], G[["m_l", "exp_l"]])
reg.num("грейнджер_медиа_к_ожиданиям_p", f1.pvalues["m_l"], E, nd=2)
reg.num("грейнджер_ожидания_к_медиа_p", f2.pvalues["exp_l"], E, nd=2)

# корреляции разностей
C = "корреляция (13 разностей)"
for k, col in [("официальный_индекс_тот_же_месяц", "cpi_same"), ("официальный_индекс_предыдущий_месяц", "cpi_prev"), ("наблюдаемая", "obs"),
               ("предприятия", "firms"), ("рынок", "market"), ("ставка", "rate"), ("контрнарратив", main[0]), ("контрнарратив_просм", "контр_просм_все")]:
    r = stats.pearsonr(D.exp, D[col])
    reg.num(f"корр_разностей_ожиданий_и_{k}", r[0], C, nd=2)
    reg.num(f"корр_разностей_ожиданий_и_{k}_p", r[1], C, nd=2)
reg.num("корр_разностей_контрнарратива_посты_и_просмотры", stats.pearsonr(D[main[0]], D.контр_просм_все)[0], C, nd=2)
reg.num("порог_значимой_корреляции_13", 2.201 / np.sqrt(11 + 2.201 ** 2), "расчёт: |r| при p=0,05, n=13", nd=2)

# длинный ряд инФОМ: связь разностей ожидаемой и наблюдаемой в скользящих 15-месячных окнах
L = pd.read_csv(EXT / "10_infom_long_series_monthly.csv").set_index("месяц")[["инфом_ожидаемая", "инфом_наблюдаемая"]]
L = L[L.index >= "2015-01"].dropna()
idx = pd.period_range(L.index.min(), L.index.max(), freq="M").strftime("%Y-%m")
L = L.reindex(idx).interpolate(limit=1)
Ld = L.diff()
rs = []
for i in range(1, len(Ld) - 14 + 1):
    w = Ld.iloc[i:i + 14].dropna()
    if len(w) == 14:
        rs.append((Ld.index[i], np.corrcoef(w.iloc[:, 0], w.iloc[:, 1])[0, 1]))
rs = pd.DataFrame(rs, columns=["начало", "r"])
save_tab(rs, "07_long_series_rolling_link.csv")
ours = np.corrcoef(D.exp, D.obs)[0, 1]
reg.num("наше_окно_связь_ожидаемой_и_наблюдаемой", ours, C, nd=2)
reg.num("скользящих_окон", len(rs), C, nd=0)
reg.num("скользящих_окон_медиана", rs.r.median(), C, nd=2)
reg.num("скользящих_окон_слабее_нашего_%", 100 * (rs.r < ours).mean(), C, nd=0)
reg.save()
print(R.sort_values("p").head(12).round(3).to_string())
print(lo.round(3).to_string())
