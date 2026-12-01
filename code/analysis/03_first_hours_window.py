# First hours after the press release, placebo, spike days, Bank of Russia channel (Section 6).
# Runs on the released data except the last two blocks (Rosstat Wednesdays, the Bank of Russia channel's
# monetary-policy posts), which need post texts and are skipped with a message when texts are absent.
# Original file: 03_first_hours_window.py
"""Р3. Окно первых часов после пресс-релиза и разговор между заседаниями — в едином определении фона.

Фон часа: среднее число пар в тот же день недели и час вне окон ±3 суток вокруг всех заседаний.
Фон дня: медиана числа релевантных постов в тот же день недели вне этих окон.
Плацебо: 500 наборов по десять случайных пятниц без заседаний (все плановые заседания окна — пятницы), 13:30.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa

reg = Registry("03_first_hours_window")
rng = np.random.default_rng(SEED)
pr = pairs_long()
pr = pr[pr.month.isin(MONTHS)].copy()
pr["h"] = pr.dt.dt.floor("h")
mt = meeting_times("planned")
allm = [pd.Timestamp(d, tz=MSK) for d in ALL_MEET]
E_C = "причинная оценка с плацебо (реакция медиаслоя на заседание)"
E = "описательный факт"

# ---------- маска «вне окон ±3 суток вокруг заседаний» по дням
days = pd.date_range("2023-06-01", "2024-08-31", freq="D", tz=MSK)
near = pd.Series(False, index=days)
for m in allm:
    near[(days >= m - pd.Timedelta(days=3)) & (days <= m + pd.Timedelta(days=3))] = True

# ---------- часовой профиль и фон
hours = pd.date_range("2023-06-01 00:00", "2024-08-31 23:00", freq="h", tz=MSK)
hc = pr.groupby("h").size().reindex(hours, fill_value=0)
hv = pr.groupby("h").views.sum().reindex(hours, fill_value=0)
hd = pd.DataFrame({"n": hc.values, "v": hv.values}, index=hours)
hd["wd"] = hd.index.dayofweek; hd["hr"] = hd.index.hour
hd["near"] = near.reindex(hd.index.floor("D")).values
base = hd[~hd.near].groupby(["wd", "hr"]).n.mean()

prof = []
for m in mt:
    for k in range(-24, 121):
        t0 = m.floor("h") + pd.Timedelta(hours=k)
        if t0 not in hd.index:
            continue
        prof.append({"заседание": m.date().isoformat(), "час_от_релиза": k, "пар": hd.at[t0, "n"], "просмотров": hd.at[t0, "v"],
                     "фон": base[(t0.dayofweek, t0.hour)]})
prof = pd.DataFrame(prof)
avg = prof.groupby("час_от_релиза")[["пар", "фон"]].mean().reset_index()
t = save_tab(avg, "03_hourly_profile.csv")
save_tab(prof, "03_hourly_profile_by_meeting.csv")
h0 = avg[avg.час_от_релиза == 0].iloc[0]
reg.num("первый_час_пар_в_среднем", h0.пар, E, t, nd=0)
reg.num("первый_час_к_фону_раз", h0.пар / h0.фон, "описательный факт (отношение к фону того же дня недели и часа)", t, nd=0)
h2 = avg[avg.час_от_релиза == 2].iloc[0]
reg.num("третий_час_к_фону_раз", h2.пар / h2.фон, E, t, nd=0)

# ---------- концентрация первых суток
def conc(df, t0s, col=None):
    a = b = c3 = 0.0
    for m in t0s:
        s = df[(df.dt >= m) & (df.dt < m + pd.Timedelta(hours=24))]
        w = s[col] if col else pd.Series(1.0, index=s.index)
        a += w.sum(); b += w[s.dt < m + pd.Timedelta(hours=1)].sum(); c3 += w[s.dt < m + pd.Timedelta(hours=3)].sum()
    return b / a, c3 / a

c1, c3 = conc(pr, mt)
v1, v3 = conc(pr, mt, "views")
reg.num("первые_сутки_доля_в_первый_час_%", 100 * c1, E_C, nd=0)
reg.num("первые_сутки_доля_в_три_часа_%", 100 * c3, E_C, nd=0)
reg.num("первые_сутки_просмотры_в_первый_час_%", 100 * v1, E, nd=0)
reg.num("первые_сутки_просмотры_в_три_часа_%", 100 * v3, E, nd=0)
for tk in TKEYS:
    _, x3 = conc(pr[pr.theme == tk], mt)
    reg.num(f"первые_сутки_доля_в_три_часа_{tk}_%", 100 * x3, E, nd=0)

# ---------- фазы
PH = [("сутки до", -24, 0), ("первые 3 часа", 0, 3), ("часы 3–24", 3, 24), ("сутки 2–3", 24, 72), ("сутки 4–5", 72, 120)]


def phase_table(df, t0s):
    out = []
    for name, a, b in PH:
        idx = np.zeros(len(df), bool)
        for m in t0s:
            idx |= ((df.dt >= m + pd.Timedelta(hours=a)) & (df.dt < m + pd.Timedelta(hours=b))).values
        s = df[idx]
        for tk in TKEYS + ["все"]:
            x = s if tk == "все" else s[s.theme == tk]
            out.append({"фаза": name, "посыл": tk, "пар": len(x), "эхо_%": 100 * x.plus.mean() if len(x) else np.nan,
                        "эхо_просм_%": 100 * wmean(x.plus, x.views) if len(x) else np.nan,
                        "доля_агентств_%": 100 * (x.тип == "агентства и СМИ").mean() if len(x) else np.nan,
                        "доля_финансовых_%": 100 * (x.тип == "финансовые").mean() if len(x) else np.nan,
                        "доля_политических_%": 100 * (x.тип == "политические").mean() if len(x) else np.nan})
    return pd.DataFrame(out)


ph = phase_table(pr, mt)
t = save_tab(ph, "03_echo_by_phase.csv")
for _, r in ph.iterrows():
    key = f"эхо_{r.фаза}_{r.посыл}"
    reg.num(key + "_%", r["эхо_%"], E, t, nd=0)
    reg.num(key + "_просм_%", r["эхо_просм_%"], E, t, nd=0)
    reg.num(f"пар_{r.фаза}_{r.посыл}", r.пар, E, t, nd=0)
    if r.посыл == "все":
        reg.num(f"доля_агентств_{r.фаза}_%", r["доля_агентств_%"], E, t, nd=0)
        reg.num(f"доля_финансовых_{r.фаза}_%", r["доля_финансовых_%"], E, t, nd=0)
        reg.num(f"доля_политических_{r.фаза}_%", r["доля_политических_%"], E, t, nd=0)
gap = {}
for tk in TKEYS + ["все"]:
    e3 = ph[(ph.фаза == "первые 3 часа") & (ph.посыл == tk)]["эхо_%"].iloc[0]
    e23 = ph[(ph.фаза == "сутки 2–3") & (ph.посыл == tk)]["эхо_%"].iloc[0]
    gap[tk] = e3 - e23
    reg.num(f"разрыв_3ч_минус_сутки23_{tk}_пп", gap[tk], E, t, nd=0)

# исключение по одному заседанию для разрыва по t4
loo = []
for i in range(len(mt)):
    ph2 = phase_table(pr[pr.theme == "t4"], [m for j, m in enumerate(mt) if j != i])
    loo.append(ph2[(ph2.фаза == "первые 3 часа") & (ph2.посыл == "t4")]["эхо_%"].iloc[0] - ph2[(ph2.фаза == "сутки 2–3") & (ph2.посыл == "t4")]["эхо_%"].iloc[0])
reg.num("разрыв_t4_без_одного_заседания_мин_пп", min(loo), "проверка устойчивости", nd=0)
reg.num("разрыв_t4_без_одного_заседания_макс_пп", max(loo), "проверка устойчивости", nd=0)

# ---------- плацебо: случайные пятницы без заседаний
fridays = [d for d in days if d.dayofweek == 4 and not near[d]]
reg.num("пятниц_для_плацебо", len(fridays), E, nd=0)
pl_c3, pl_gap = [], {tk: [] for tk in TKEYS + ["все"]}
for _ in range(500):
    sel = [pd.Timestamp(f"{d.date()} 13:30", tz=MSK) for d in rng.choice(fridays, 10, replace=False)]
    pl_c3.append(conc(pr, sel)[1])
    p2 = phase_table(pr, sel)
    for tk in TKEYS + ["все"]:
        a = p2[(p2.фаза == "первые 3 часа") & (p2.посыл == tk)]["эхо_%"].iloc[0]
        b = p2[(p2.фаза == "сутки 2–3") & (p2.посыл == tk)]["эхо_%"].iloc[0]
        pl_gap[tk].append(a - b if not (np.isnan(a) or np.isnan(b)) else np.nan)
pl_c3 = np.array(pl_c3)
reg.num("плацебо_доля_в_три_часа_медиана_%", 100 * np.median(pl_c3), "плацебо", nd=0)
reg.num("плацебо_p_концентрация", (1 + (pl_c3 >= c3).sum()) / (1 + len(pl_c3)), E_C, nd=3)
prow = []
for tk in TKEYS + ["все"]:
    g = np.array(pl_gap[tk]); g = g[~np.isnan(g)]
    p = (1 + (g >= gap[tk]).sum()) / (1 + len(g))
    prow.append({"посыл": tk, "разрыв_пп": gap[tk], "плацебо_медиана_пп": np.median(g), "плацебо_95_пп": np.percentile(g, 95), "p": p})
    reg.num(f"плацебо_p_разрыв_{tk}", p, E_C, nd=3)
    reg.num(f"плацебо_медиана_разрыв_{tk}_пп", np.median(g), "плацебо", nd=0)
save_tab(pd.DataFrame(prow), "03_placebo_tone_gap.csv")

# ---------- кто публикует первым
fr = []
for m in mt:
    s = pr[(pr.dt >= m) & (pr.dt < m + pd.Timedelta(hours=24))]
    f = s.groupby(["channel_name", "тип"]).dt.min().reset_index()
    f["минут"] = (f.dt - m).dt.total_seconds() / 60
    f["заседание"] = m.date().isoformat()
    fr.append(f)
fr = pd.concat(fr)
t = save_tab(fr.drop(columns="dt"), "03_first_posts.csv")
med = fr.groupby("тип").минут.median()
for ty, v in med.items():
    reg.num(f"минут_до_первого_поста_{ty}", v, E, t, nd=0)
s24 = pr[np.logical_or.reduce([((pr.dt >= m) & (pr.dt < m + pd.Timedelta(hours=24))).values for m in mt])]
first10 = np.logical_or.reduce([((s24.dt >= m) & (s24.dt < m + pd.Timedelta(minutes=10))).values for m in mt])
reg.num("первые_сутки_доля_в_первые_10_минут_%", 100 * first10.mean(), E, nd=0)

# ---------- три дня вокруг заседаний (все 11)
pr["day"] = pr.dt.dt.floor("D")
d3 = set()
for m in allm:
    for k in (-1, 0, 1):
        d3.add(m + pd.Timedelta(days=k))
in3 = pr.day.isin(d3)
reg.num("три_дня_вокруг_заседаний_доля_дней_%", 100 * len(d3) / len(days), E, nd=1)
reg.num("три_дня_вокруг_заседаний_доля_пар_%", 100 * in3.mean(), E, nd=0)
reg.num("три_дня_вокруг_заседаний_доля_просмотров_%", 100 * pr.views[in3].sum() / pr.views.sum(), E, nd=0)

# ---------- дневные отношения к фону: релевантные посты
p = load_preds(["bert_topic_any"])
p = p[p.month.isin(MONTHS)]
dc = p.groupby(p.dt.dt.floor("D")).size().reindex(days, fill_value=0)
dd = pd.DataFrame({"n": dc.values}, index=days)
dd["wd"] = dd.index.dayofweek
dd["near"] = near.values
bday = dd[~dd.near].groupby("wd").n.median()
dd["к_фону"] = dd.n / dd.wd.map(bday)
cal = pd.read_csv(EXT / "11_cbr_calendar_window.csv")
comm_cats = ["выступление", "интервью", "резюме обсуждения ставки", "материал по ДКП и ценам"]
comm_days = set(pd.to_datetime(cal[(cal.категория.isin(comm_cats)) & (cal.про_дкп == 1)].дата).dt.tz_localize(MSK))
any_days = set(pd.to_datetime(cal[cal.про_дкп == 1].дата).dt.tz_localize(MSK))
mdays = set(m.floor("D") for m in allm)
dd["заседание"] = dd.index.isin(mdays)
dd["коммуникация"] = dd.index.isin(comm_days) & ~dd.заседание
dd["любой_материал_цб"] = dd.index.isin(any_days)
dd["обычный"] = ~dd.заседание & ~dd.index.isin(any_days)
t = save_tab(dd.reset_index().rename(columns={"index": "день"}), "03_days_and_background.csv")
reg.num("день_заседания_к_фону_раз", dd[dd.заседание].к_фону.mean(), E, t, nd=1)
reg.num("день_коммуникации_вне_заседания_к_фону_раз", dd[dd.коммуникация].к_фону.mean(), E, t, nd=1)
reg.num("дней_коммуникации_вне_заседаний", int(dd.коммуникация.sum()), E, t, nd=0)
reg.num("обычный_день_к_фону_раз", dd[dd.обычный].к_фону.mean(), E, t, nd=1)
thr = dd.к_фону.quantile(0.9)
b = dd[dd.к_фону >= thr]
reg.num("всплесков_дней", len(b), E, t, nd=0)
reg.num("всплесков_в_дни_заседаний", int(b.заседание.sum()), E, t, nd=0)
reg.num("всплесков_в_дни_коммуникаций", int(b.коммуникация.sum()), E, t, nd=0)
reg.num("всплесков_без_материала_цб", int((~b.заседание & ~b.любой_материал_цб).sum()), E, t, nd=0)
reg.num("всплесков_порог_к_фону_раз", thr, E, t, nd=2)

# repository: the two blocks below need post texts; they run only after rehydration (code/rehydrate/)
if not texts_available():
    print("[03] post texts not found: Rosstat-Wednesday and Bank of Russia channel blocks skipped (need rehydration)")
else:
    # ---------- среды Росстата: упоминания Росстата и релевантные посты в 19–20 часов по средам против тех же часов пн, вт, чт
    c = read_corpus(["post_date", "text", "bert_topic_any"])
    c["dt"] = to_msk(c.post_date)
    c = c[c.dt.dt.strftime("%Y-%m").isin(MONTHS)]
    c["ros"] = c.text.fillna("").str.contains("Росстат", case=False, regex=False)
    c["wd"] = c.dt.dt.dayofweek; c["hr"] = c.dt.dt.hour; c["d"] = c.dt.dt.floor("D")
    sel = c[c.hr.isin([19, 20])]
    ndays = pd.Series(days.dayofweek).value_counts()
    wed = sel[sel.wd == 2]; oth = sel[sel.wd.isin([0, 1, 3])]
    nd_w = ndays[2]; nd_o = ndays[[0, 1, 3]].sum()
    reg.num("среда_19_20_росстат_раз", (wed.ros.sum() / nd_w) / (oth.ros.sum() / nd_o), E, nd=1)
    reg.num("среда_19_20_релевантных_раз", (wed.bert_topic_any.fillna(0).sum() / nd_w) / (oth.bert_topic_any.fillna(0).sum() / nd_o), E, nd=2)

    # ---------- собственный канал Банка России: что происходит в сотне за три часа после его поста вне дней заседаний

    cbp = read_corpus(["channel_name", "post_date", "text"])
    cbp = cbp[cbp.channel_name == "Банк России"].copy()
    cbp["dt"] = to_msk(cbp.post_date)
    cbp = cbp[cbp.dt.dt.strftime("%Y-%m").isin(MONTHS)]
    reg.num("постов_канала_банка_россии", len(cbp), E, nd=0)
    cbp["про_дкп"] = cbp.text.fillna("").str.lower().str.contains(r"ключев\w* ставк|инфляц|денежно-кредитн|ожидани", regex=True)
    cbp["день_заседания"] = cbp.dt.dt.floor("D").isin(mdays)
    rel = p[p.bert_topic_any == 1].copy()
    rel = rel[rel.channel_name != "Банк России"]
    rel["h"] = rel.dt.dt.floor("h")
    rh = rel.groupby("h").size().reindex(hours, fill_value=0)
    rhd = pd.DataFrame({"n": rh.values}, index=hours); rhd["wd"] = rhd.index.dayofweek; rhd["hr"] = rhd.index.hour
    rhd["near"] = near.reindex(rhd.index.floor("D")).values
    rbase = rhd[~rhd.near].groupby(["wd", "hr"]).n.mean()
    ratios = []
    for _, r in cbp.iterrows():
        t0 = r["dt"]
        obs = ((rel.dt > t0) & (rel.dt <= t0 + pd.Timedelta(hours=3))).sum()
        exp = sum(rbase[((t0 + pd.Timedelta(hours=k)).dayofweek, (t0 + pd.Timedelta(hours=k)).hour)] for k in range(3))
        ratios.append({"dt": t0, "про_дкп": r.про_дкп, "день_заседания": r.день_заседания, "наблюдаемо": obs, "ожидаемо": exp, "отношение": obs / exp if exp else np.nan})
    ratios = pd.DataFrame(ratios)
    t = save_tab(ratios.assign(dt=ratios.dt.astype(str)), "03_bank_of_russia_channel_reaction.csv")
    from scipy import stats
    a = ratios[ratios.про_дкп & ~ratios.день_заседания]
    reg.num("канал_цб_постов_про_дкп_вне_заседаний", len(a), E, t, nd=0)
    reg.num("канал_цб_отношение_медиана_вне_заседаний", a.отношение.median(), "оценка с контролем (фон — часовой профиль дня недели)", t, nd=2)
    reg.num("канал_цб_уилкоксон_p_вне_заседаний", stats.wilcoxon(a.наблюдаемо, a.ожидаемо).pvalue, "оценка с контролем", t, nd=3)
    a2 = ratios[ratios.про_дкп & ratios.день_заседания]
    reg.num("канал_цб_отношение_медиана_в_дни_заседаний", a2.отношение.median(), "оценка с контролем", t, nd=2)
reg.save()
print(ph[ph.фаза.isin(["первые 3 часа", "сутки 2–3"])].round(1).to_string())
print(pd.DataFrame(prow).round(3).to_string())
print(med)
