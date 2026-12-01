# Additional checks: causes named in pairs on inflation causes (dictionary on texts), quotation check of the first
# hours (word 4-grams against release texts), tone homophily on own posts, views relative to channel median, echo by owner group.
# NEEDS POST TEXTS: rehydrate first (code/rehydrate/). It also needs the Bank of Russia press-release texts for the quotation check.
# Released outputs: 13_causes_in_t4_pairs.csv, 13_window_by_meeting.csv, 13_echo_by_owner_group.csv.
# Original file: 13_checks_after_reviews.py
"""Проверки, которых потребовали рецензенты (рецензии/РАЗБОР_ЗАМЕЧАНИЙ.md).

А. Состав пар о причинах инфляции по названной причине (словарная разметка текста, описательно): спрос, курс,
   санкции и внешние причины, продавцы и монополии, государство; доля эха, если пары «против» с одним курсом считать
   нейтральными; до и после ноября 2023 года.
Б. Окно первых часов без цитирования: доля словесных 4-грамм поста, найденных в пресс-релизе и заявлении того же
   заседания (порог 0,15 выбран до расчёта); эхо среди собственных текстов каналов; до и после 15:00; только агентства;
   среди уверенных пар; по заседаниям; внеочередное заседание 15.08.2023.
В. Однородность тона по собственным постам получателя (без пересланных и скопированных) и нуль внутри типа канала;
   перевороты знака только у близких копий.
Г. Просмотры поста относительно медианы своего канала: «к посылу» против «против».
Д. Эхо по группам владельцев каналов (атрибуты атласа, только чтение).
"""
import sys, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa

reg = Registry("13_checks_after_reviews")
rng = np.random.default_rng(SEED)
pr = pairs_long()
pr = pr[pr.month.isin(MONTHS)].copy()
txt = read_corpus(["post_uid", "text"]).set_index("post_uid").text
pr["text"] = pr.post_uid.map(txt).fillna("").str.lower()
E = "описательный факт (словарная разметка текста)"

# ---------------------------------------------------------------- А. причины в парах о причинах инфляции
C = {"спрос": r"спрос|перегре|кредитован|бюджет|зарплат|дефицит кадр|рынк\w* труда|потребител\w* активн",
     "курс": r"курс|рубл|доллар|девальв|валют",
     "санкции и внешние": r"санкци|запад|импорт|логистик|внешн|недружеств",
     "продавцы и монополии": r"торгов|спекулян|картел|жадн|\bфас\b|монопол|ритейл|производител|сговор",
     "государство": r"правительств|пошлин|госрегулир|минсельхоз|минэк"}
t4 = pr[pr.theme == "t4"].copy()
for k, rx in C.items():
    t4[k] = t4.text.str.contains(rx, regex=True)
t4["никакой"] = ~t4[list(C)].any(axis=1)
rows = []
for nm, s in [("все пары", t4), ("к посылу", t4[t4.plus == 1]), ("против", t4[t4.plus == 0])]:
    r = {"множество": nm, "пар": len(s)}
    for k in list(C) + ["никакой"]:
        r[k + "_%"] = 100 * s[k].mean()
    rows.append(r)
cz = pd.DataFrame(rows)
t = save_tab(cz, "13_causes_in_t4_pairs.csv")
for _, r in cz.iterrows():
    for k in list(C) + ["никакой"]:
        reg.num(f"t4_{r.множество}_упоминают_{k}_%", r[k + "_%"], E, t, nd=0)
m = t4[t4.plus == 0]
only_fx = m.курс & ~m["санкции и внешние"] & ~m["продавцы и монополии"] & ~m["государство"]
reg.num("t4_против_только_курс_%", 100 * only_fx.mean(), E, t, nd=0)
neutral_fx = t4.drop(m[only_fx].index)
reg.num("t4_эхо_если_курс_нейтрален_%", 100 * neutral_fx.plus.mean(), E, t, nd=0)
named = t4[~t4.никакой]
reg.num("t4_пар_с_названной_причиной_%", 100 * len(named) / len(t4), E, t, nd=0)
reg.num("t4_эхо_среди_пар_с_названной_причиной_%", 100 * named.plus.mean(), E, t, nd=0)
reg.num("t4_доля_пар_где_упомянут_спрос_%", 100 * t4.спрос.mean(), E, t, nd=0)
for nm, mm in [("до_ноября_2023", t4.month < "2023-11"), ("с_ноября_2023", t4.month >= "2023-11")]:
    s = t4[mm]
    mo = s[s.plus == 0]
    ofx = mo.курс & ~mo["санкции и внешние"] & ~mo["продавцы и монополии"] & ~mo["государство"]
    reg.num(f"t4_эхо_{nm}_%", 100 * s.plus.mean(), "описательный факт по меткам", t, nd=0)
    reg.num(f"t4_эхо_{nm}_курс_нейтрален_%", 100 * s.drop(mo[ofx].index).plus.mean(), E, t, nd=0)
    reg.num(f"t4_против_только_курс_{nm}_%", 100 * ofx.mean(), E, t, nd=0)

# ---------------------------------------------------------------- Б. окно первых часов без цитирования
MD = DATA / "банк_россии" / "заседания_2023-09_2025-04"


def grams(s, n=4):
    w = re.findall(r"[а-яёa-z0-9]+", s.lower())
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


src = {}
for m_ in meeting_times("planned"):
    d = m_.date().isoformat()
    f = MD / d
    if f.exists():
        tx = ""
        for nm_ in ("press_release.txt", "statement.txt"):
            if (f / nm_).exists():
                tx += " " + (f / nm_).read_text(encoding="utf-8")
        src[d] = grams(tx)
reg.num("заседаний_с_текстами_релиза", len(src), "описательный факт", nd=0)
rows = []
for m_ in meeting_times("planned"):
    d = m_.date().isoformat()
    if d not in src:
        continue
    for ph, a, b in [("первые 3 часа", 0, 3), ("сутки 2–3", 24, 72)]:
        s = pr[(pr.dt >= m_ + pd.Timedelta(hours=a)) & (pr.dt < m_ + pd.Timedelta(hours=b))].copy()
        g = s.text.map(grams)
        s["доля_из_релиза"] = [len(x & src[d]) / len(x) if len(x) else 0 for x in g]
        s["фаза"] = ph; s["заседание"] = d
        s["до_15"] = s.dt < m_ + pd.Timedelta(minutes=90)
        rows.append(s)
W = pd.concat(rows)
W["цитата"] = W["доля_из_релиза"] >= 0.15
t = save_tab(W.groupby(["заседание", "фаза", "theme"]).agg(пар=("plus", "size"), эхо=("plus", "mean"), цитат=("цитата", "mean")).reset_index(), "13_window_by_meeting.csv")
for ph in ["первые 3 часа", "сутки 2–3"]:
    s = W[W.фаза == ph]
    reg.num(f"окно8_{ph}_доля_цитат_%", 100 * s.цитата.mean(), "описательный факт", t, nd=0)
    for tk in ["t4", "все"]:
        x = s if tk == "все" else s[s.theme == tk]
        reg.num(f"окно8_{ph}_{tk}_пар", len(x), "описательный факт", t, nd=0)
        reg.num(f"окно8_{ph}_{tk}_эхо_%", 100 * x.plus.mean(), "описательный факт", t, nd=0)
        y = x[~x.цитата]
        reg.num(f"окно8_{ph}_{tk}_без_цитат_пар", len(y), "описательный факт", t, nd=0)
        reg.num(f"окно8_{ph}_{tk}_без_цитат_эхо_%", 100 * y.plus.mean(), "описательный факт", t, nd=0)
        z = x[x.тип == "агентства и СМИ"]
        reg.num(f"окно8_{ph}_{tk}_агентства_эхо_%", 100 * z.plus.mean() if len(z) else np.nan, "описательный факт", t, nd=0)
        u = x[x.тип != "агентства и СМИ"]
        reg.num(f"окно8_{ph}_{tk}_не_агентства_эхо_%", 100 * u.plus.mean() if len(u) else np.nan, "описательный факт", t, nd=0)
        c_ = x[x.margin >= 0.5]
        reg.num(f"окно8_{ph}_{tk}_уверенные_эхо_%", 100 * c_.plus.mean() if len(c_) else np.nan, "описательный факт", t, nd=0)
        reg.num(f"окно8_{ph}_{tk}_доля_уверенных_%", 100 * (x.margin >= 0.5).mean(), "описательный факт", t, nd=0)
s3 = W[W.фаза == "первые 3 часа"]
for tk in ["t4", "все"]:
    x = s3 if tk == "все" else s3[s3.theme == tk]
    reg.num(f"окно8_до_15_{tk}_эхо_%", 100 * x[x.до_15].plus.mean(), "описательный факт", t, nd=0)
    reg.num(f"окно8_после_15_{tk}_эхо_%", 100 * x[~x.до_15].plus.mean(), "описательный факт", t, nd=0)
pm = s3[s3.theme == "t4"].groupby("заседание").plus.agg(["mean", "size"])
reg.num("окно8_t4_эхо_по_заседаниям_мин_%", 100 * pm["mean"].min(), "описательный факт", t, nd=0)
reg.num("окно8_t4_эхо_по_заседаниям_макс_%", 100 * pm["mean"].max(), "описательный факт", t, nd=0)
reg.num("окно8_t4_пар_на_заседание_мин", int(pm["size"].min()), "описательный факт", t, nd=0)
reg.num("окно8_t4_пар_на_заседание_макс", int(pm["size"].max()), "описательный факт", t, nd=0)
# доля посылов о причинах в первых трёх часах (все 10 плановых заседаний)
ph10 = pd.read_csv(TAB / "03_echo_by_phase.csv")
p3 = ph10[ph10.фаза == "первые 3 часа"].set_index("посыл").пар
reg.num("первые3ч_доля_t4_среди_пар_%", 100 * p3["t4"] / p3["все"], "описательный факт", nd=0)
reg.num("первые3ч_доля_t1_среди_пар_%", 100 * p3["t1"] / p3["все"], "описательный факт", nd=0)
reg.num("первые3ч_t4_доля_всех_пар_t4_%", 100 * p3["t4"] / (pr.theme == "t4").sum(), "описательный факт", nd=1)
# внеочередное заседание 15.08.2023, 10:30
m0 = pd.Timestamp("2023-08-15 10:30", tz=MSK)
x = pr[(pr.dt >= m0) & (pr.dt < m0 + pd.Timedelta(hours=3))]
y = pr[(pr.dt >= m0 + pd.Timedelta(hours=24)) & (pr.dt < m0 + pd.Timedelta(hours=72))]
reg.num("внеочередное_первые3ч_пар", len(x), "описательный факт", nd=0)
reg.num("внеочередное_первые3ч_эхо_%", 100 * x.plus.mean(), "описательный факт", nd=0)
reg.num("внеочередное_сутки23_эхо_%", 100 * y.plus.mean(), "описательный факт", nd=0)
reg.num("внеочередное_первые3ч_t4_пар", int((x.theme == "t4").sum()), "описательный факт", nd=0)

# ---------------------------------------------------------------- В. однородность тона по собственным постам
raw = pd.read_parquet(RAW_FIELDS, columns=["channel_id", "message_id", "fwd_from_type", "fwd_from_id"])
fwd = raw[raw.fwd_from_type == "channel"]
fwd = fwd[fwd.fwd_from_id.astype("int64") != fwd.channel_id]
cp = pd.read_parquet(COPIES)
borrowed = set(zip(fwd.channel_id, fwd.message_id)) | set(zip(cp.dst_id, cp.dst_message_id))
pr["заимств"] = [(a, b) in borrowed for a, b in zip(pr.channel_id, pr.message_id)]
reg.num("пар_заимствованных_постов_%", 100 * pr.заимств.mean(), "описательный факт", nd=1)
own = pr[~pr.заимств]
e_own = own.groupby("channel_id").plus.mean(); n_own = own.groupby("channel_id").size()
e_all = pr.groupby("channel_id").plus.mean()
edges = pd.read_csv(TAB / "05_forwards_edges_panel.csv"); edges = edges[edges.n >= 2]
ok = set(n_own[n_own >= 30].index)
ee = edges[edges.src.isin(ok) & edges.channel_id.isin(ok)]
obs = np.corrcoef(e_all[ee.src].values, e_own[ee.channel_id].values)[0, 1]
types = {c: ctype(n) for c, n in pr.drop_duplicates("channel_id").set_index("channel_id").channel_name.items()}
okl = sorted(ok); vals = e_own.reindex(okl).values; ty = np.array([types[c] for c in okl])
idx = {c: i for i, c in enumerate(okl)}
a = np.array([idx[c] for c in ee.src]); b = np.array([idx[c] for c in ee.channel_id])
srcv = e_all[ee.src].values
null = []
for _ in range(2000):
    pv = vals.copy()
    for tt in np.unique(ty):
        w = np.where(ty == tt)[0]
        pv[w] = rng.permutation(pv[w])
    null.append(np.corrcoef(srcv, pv[b])[0, 1])
null = np.array(null)
reg.num("однородность_собств_посты_рёбер", len(ee), "описательный факт", nd=0)
reg.num("однородность_собств_посты_корр", obs, "оценка против перестановочного нуля внутри типа канала", nd=2)
reg.num("однородность_собств_посты_нуль_975", np.percentile(null, 97.5), "оценка против перестановочного нуля внутри типа канала", nd=2)
reg.num("однородность_собств_посты_p", (1 + (null >= obs).sum()) / (1 + len(null)), "оценка против перестановочного нуля внутри типа канала", nd=3)
fl = pd.read_csv(TAB / "05_sign_flips.csv")
reg.num("перевороты_близкие_копии_мин_%", fl["переворотов_близкая копия_%"].min(), "оценка с контролем", nd=0)
reg.num("перевороты_близкие_копии_макс_%", fl["переворотов_близкая копия_%"].max(), "оценка с контролем", nd=0)

# ---------------------------------------------------------------- Г. просмотры относительно медианы канала
pv_ = pr.drop_duplicates(["post_uid", "theme"]).copy()
med = pv_.groupby("channel_id").views.transform("median")
pv_["отн"] = pv_.views / med.replace(0, np.nan)
reg.num("просмотры_к_медиане_канала_к_посылу", pv_[pv_.plus == 1].отн.median(), "описательный факт", nd=2)
reg.num("просмотры_к_медиане_канала_против", pv_[pv_.plus == 0].отн.median(), "описательный факт", nd=2)

# ---------------------------------------------------------------- Д. эхо по группам владельцев
at = pd.read_csv(SUBS).rename(columns={"owner_group_ru": "группа"})[["channel_id", "группа"]]  # repository: owner groups from data/channels.csv
g = pr.merge(at, on="channel_id", how="left")
g = g[g.channel_name != "Банк России"]
rows = []
for gr, s in g.groupby("группа"):
    r = {"группа": gr, "каналов": s.channel_id.nunique(), "пар": len(s)}
    for tk in TKEYS:
        x = s[s.theme == tk]
        r[f"эхо_{tk}_%"] = 100 * x.plus.mean() if len(x) >= 30 else np.nan
        r[f"пар_{tk}"] = len(x)
    rows.append(r)
gg = pd.DataFrame(rows)
t = save_tab(gg, "13_echo_by_owner_group.csv")
for _, r in gg.iterrows():
    reg.num(f"группа_{r.группа}_каналов", r.каналов, "описательный факт (атрибуты атласа)", t, nd=0)
    for tk in TKEYS:
        reg.num(f"группа_{r.группа}_эхо_{tk}_%", r[f"эхо_{tk}_%"], "описательный факт по меткам", t, nd=0)
reg.save()
print(cz.round(1).to_string()); print(gg.round(1).to_string())
