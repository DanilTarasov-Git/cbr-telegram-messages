# Multivariate Hawkes process on posting times of the 25 most active channels, compared with the observed network
# (Appendix B). Re-estimates the model (about 2.5 minutes). Runs on the released data. Original file: 06_hawkes_and_network.py
"""Р6. Модель влияния по таймингам против реальной сети пересылок и копий (новая проверка).

Модель: 25 самых активных по релевантным постам каналов, быстрое ядро 2 часа, медленное 5 суток, ядро заседаний 1,5 суток.
Сеть: пересылки (поля сырья) и копии (таблица атласа) между теми же 25 каналами.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa
from scipy import stats
import hawkes_fit as hk

reg = Registry("06_hawkes_and_network")
rng = np.random.default_rng(SEED)
p = load_preds()
p = p[p.month.isin(MONTHS)].sort_values("dt").reset_index(drop=True)
K = 25
top = p.channel_id.value_counts().head(K).index.tolist()
ev = p[p.channel_id.isin(top)].sort_values("dt").reset_index(drop=True)
chans = sorted(top); cidx = {c: i for i, c in enumerate(chans)}
names = p.drop_duplicates("channel_id").set_index("channel_id").channel_name
t0 = ev.dt.min()
t = ((ev.dt - t0).dt.total_seconds() / 86400).values
c = ev.channel_id.map(cidx).values
mt = [(m - t0).total_seconds() / 86400 for m in meeting_times("all")]
cache = TAB / "06_hawkes_parameters.npz"
res = hk.fit(t, c, K, mt, iters=1500)
np.savez(cache, af=res["af"], as_=res["as"], mu=res["mu"], gamma=res["gamma"], chans=np.array(chans))
P = res["P"]
EM = "оценка модели"
reg.num("хоукс_каналов", K, EM, nd=0)
reg.num("хоукс_событий", len(t), EM, nd=0)
reg.num("хоукс_мин_постов_на_канал", int(ev.channel_id.value_counts().min()), EM, nd=0)
reg.num("хоукс_ветвление_всего", res["eta_total"], EM, nd=2)
reg.num("хоукс_ветвление_быстрое", res["eta_fast"], EM, nd=2)
reg.num("хоукс_ветвление_медленное", res["eta_slow"], EM, nd=2)
for i, nm in enumerate(["фон", "заседания", "быстрый_отклик", "медленный_отклик"]):
    reg.num(f"хоукс_доля_{nm}_%", 100 * P[:, i].mean(), EM, nd=0)
    reg.num(f"хоукс_доля_{nm}_%_точно", 100 * P[:, i].mean(), EM, nd=1)
reg.num("хоукс_тест_подгонки_прошли", res["ks_pass"], EM, nd=0)
reg.num("хоукс_тест_подгонки_проверено", res["ks_tested"], EM, nd=0)

# доля компонент в день 15 декабря 2023 года и в первые три часа после пресс-релизов
ev["P_bg"], ev["P_cb"], ev["P_f"], ev["P_s"] = P[:, 0], P[:, 1], P[:, 2], P[:, 3]
save_tab(ev[["channel_name", "dt", "P_bg", "P_cb", "P_f", "P_s"]].assign(dt=ev.dt.astype(str)), "06_hawkes_event_decomposition.csv")
day = ev[ev.dt.dt.date == pd.Timestamp("2023-12-15").date()]
reg.num("хоукс_15дек_событий", len(day), EM, nd=0)
for col, nm in [("P_bg", "фон"), ("P_cb", "заседания"), ("P_f", "быстрый_отклик"), ("P_s", "медленный_отклик")]:
    reg.num(f"хоукс_15дек_доля_{nm}_%", 100 * day[col].mean(), EM, nd=0)
w3 = np.logical_or.reduce([((ev.dt >= m) & (ev.dt < m + pd.Timedelta(hours=3))).values for m in meeting_times("planned")])
reg.num("хоукс_первые3ч_доля_заседания_%", 100 * ev[w3].P_cb.mean(), EM, nd=0)
reg.num("хоукс_первые3ч_доля_быстрый_%", 100 * ev[w3].P_f.mean(), EM, nd=0)

# влияние канала по модели: суммы по столбцам (сколько чужих постов порождает один пост канала), без диагонали
A = res["af"] + res["as"]
Aoff = A.copy(); np.fill_diagonal(Aoff, 0)
out_model = Aoff.sum(axis=0)
subs = load_subs().dropna(subset=["channel_id"]).drop_duplicates("channel_id").set_index("channel_id").subscriber_count
sv = np.array([subs.get(ch, np.nan) for ch in chans], float)
ok = ~np.isnan(sv)
r = stats.spearmanr(out_model[ok], sv[ok])
reg.num("хоукс_влияние_и_подписчики_спирмен", r.correlation, "корреляция по оценке модели", nd=2)
reg.num("хоукс_влияние_и_подписчики_p", r.pvalue, "корреляция по оценке модели", nd=2)

# сеть между теми же каналами: W[a, b] — сколько раз канал a взял пост канала b (пересылки + копии)
raw = pd.read_parquet(RAW_FIELDS, columns=["channel_id", "fwd_from_type", "fwd_from_id"])
fw = raw[(raw.fwd_from_type == "channel")].copy(); fw["src"] = fw.fwd_from_id.astype("int64")
fw = fw[fw.src.isin(chans) & fw.channel_id.isin(chans) & (fw.src != fw.channel_id)]
cp = pd.read_parquet(COPIES); cp = cp[~cp.common_source & cp.src_id.isin(chans) & cp.dst_id.isin(chans)]
W = np.zeros((K, K))
for s_, d_ in zip(fw.src, fw.channel_id):
    W[cidx[d_], cidx[s_]] += 1
for s_, d_ in zip(cp.src_id, cp.dst_id):
    W[cidx[d_], cidx[s_]] += 1
reg.num("сеть_25_пересылок", len(fw), "описательный факт", nd=0)
reg.num("сеть_25_копий", len(cp), "описательный факт", nd=0)
out_net = W.sum(axis=0)
r2 = stats.spearmanr(out_model, out_net)
reg.num("каналы_влияние_модели_и_сеть_спирмен", r2.correlation, "корреляция", nd=2)
reg.num("каналы_влияние_модели_и_сеть_p", r2.pvalue, "корреляция", nd=2)
r3 = stats.spearmanr(out_net[ok], sv[ok])
reg.num("сеть_25_исходящий_вес_и_подписчики_спирмен", r3.correlation, "корреляция", nd=2)
top10m = set(np.argsort(-out_model)[:10]); top10n = set(np.argsort(-out_net)[:10])
reg.num("верхние_десятки_общих_каналов", len(top10m & top10n), "описательный факт", nd=0)

# пары каналов: элемент матрицы модели против веса сетевого ребра; перестановка узлов (QAP)
off = ~np.eye(K, dtype=bool)
x = A[off]; y = W[off]
obs = stats.spearmanr(x, y).correlation
null = []
for _ in range(2000):
    pm = rng.permutation(K)
    Wp = W[np.ix_(pm, pm)]
    null.append(stats.spearmanr(x, Wp[off]).correlation)
null = np.array(null)
reg.num("пары_модель_и_сеть_спирмен", obs, "оценка с контролем (перестановка узлов)", nd=2)
reg.num("пары_модель_и_сеть_нуль_975", np.percentile(null, 97.5), "оценка с контролем (перестановка узлов)", nd=2)
reg.num("пары_модель_и_сеть_p", (1 + (null >= obs).sum()) / (1 + len(null)), "оценка с контролем (перестановка узлов)", nd=3)
# только быстрая и только медленная матрицы
for nm, M in [("быстрая", res["af"]), ("медленная", res["as"])]:
    reg.num(f"пары_{nm}_и_сеть_спирмен", stats.spearmanr(M[off], y).correlation, "корреляция", nd=2)
# сколько пар с сетевым ребром среди сильнейших по модели и наоборот
xs = pd.Series(x); ys = pd.Series(y)
strong_m = xs >= xs.quantile(0.9); has_net = ys > 0
reg.num("пар_всего", int(off.sum()), "описательный факт", nd=0)
reg.num("пар_с_сетевой_связью_%", 100 * has_net.mean(), "описательный факт", nd=0)
reg.num("сильнейшие_по_модели_с_сетевой_связью_%", 100 * has_net[strong_m].mean(), "описательный факт", nd=0)
reg.num("слабые_по_модели_с_сетевой_связью_%", 100 * has_net[xs <= xs.quantile(0.5)].mean(), "описательный факт", nd=0)
strong_n = ys >= ys[ys > 0].quantile(0.75)
reg.num("сильнейшие_по_сети_пар", int(strong_n.sum()), "описательный факт", nd=0)
reg.num("сильнейшие_по_сети_в_верхней_десятой_модели_%", 100 * strong_m[strong_n].mean(), "описательный факт", nd=0)

ii, jj = np.where(off)
pairs = pd.DataFrame({"берёт": [names[chans[i]] for i in ii], "у_кого": [names[chans[j]] for j in jj], "модель": x, "сеть": y})
pairs["тип_берёт"] = pairs.берёт.map(ctype); pairs["тип_у_кого"] = pairs.у_кого.map(ctype)
save_tab(pairs.sort_values("модель", ascending=False), "06_pairs_model_and_network.csv")
chdf = pd.DataFrame({"канал": [names[ch] for ch in chans], "тип": [ctype(names[ch]) for ch in chans], "постов": np.bincount(c, minlength=K),
                     "влияние_модели": out_model, "исходящий_сетевой_вес": out_net, "подписчики": sv,
                     "ранг_модели": stats.rankdata(-out_model), "ранг_сети": stats.rankdata(-out_net), "gamma_заседания": res["gamma"]})
t = save_tab(chdf.sort_values("влияние_модели", ascending=False), "06_channels_model_and_network.csv")
reg.save()
print({k: res[k] for k in ["eta_total", "eta_fast", "eta_slow", "ks_pass", "ks_tested", "iters"]}, P.mean(axis=0))
print(chdf.sort_values("влияние_модели", ascending=False).round(2).to_string())
print("pair rho", obs, np.percentile(null, 97.5))
print(pairs.sort_values("модель", ascending=False).head(15).to_string())
