# Preprint check (stage 2b): aligned comparison of the saved Hawkes parameters with the observed forwards and copies
# on the same post universe (Appendix B). Runs on the released data. Original file: код/06b_hawkes_and_network_aligned.py
"""Этап 2б. Выровненное сравнение модели Хоукса с наблюдаемой сетью пересылок и копий.

Определения записаны до запуска в журнал/этап_2б.md и повторены здесь кратко:
- те же 25 каналов и сохранённые матрицы α (быстрая и медленная) из 06_хоукс_параметров.npz, модель не переоценивается;
- события модели: релевантные посты этих каналов за пятнадцать месяцев окна; N_b — их число у канала b;
- влияние по модели M_b = сумма столбца (α^f + α^s) без диагонали: ожидаемое число чужих постов на один пост b;
- сеть только между релевантными постами тех же каналов (и источник, и получатель в множестве событий), три слоя:
  пересылки по метаданным, дословные копии, близкие копии (без кластеров общего источника);
- сетевой вес на один пост источника S_b = Σ_a W[a,b] / N_b; сырой вариант R_b = Σ_a W[a,b] против M_b × N_b;
- Спирмен по каналам для каждого слоя и суммы, совпадение первой пятёрки; попарно α_ab против W[a,b] и W[a,b]/N_b
  с перестановочным нулём по узлам (2 000 перестановок, зерно проекта).
Выход: результаты/06b_channels_model_and_network_aligned.csv, 06b_correlation_summary.csv, 06b_pairs_model_and_network_aligned.csv.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa
from scipy import stats

reg = Registry("06b_hawkes_and_network_aligned")
rng = np.random.default_rng(prj.SEED)
z = np.load(prj.REF_TAB / "06_hawkes_parameters.npz", allow_pickle=True)  # repository: released saved parameters
af, as_, chans = z["af"], z["as_"], [int(c) for c in z["chans"]]
K = len(chans); cidx = {c: i for i, c in enumerate(chans)}
A = af + as_
Aoff = A.copy(); np.fill_diagonal(Aoff, 0)
M = Aoff.sum(axis=0)                                     # влияние на один пост источника

p = prj.load_preds()
p = p[p.month.isin(prj.MONTHS)]
ev = p[p.channel_id.isin(chans)]
N = np.array([int((ev.channel_id == c).sum()) for c in chans], float)
names = p.drop_duplicates("channel_id").set_index("channel_id").channel_name
rel = set(zip(ev.channel_id.astype("int64"), ev.message_id.astype("int64")))   # множество событий модели
reg.num("выровн_каналов", K, "оценка модели (сохранённые параметры)", nd=0)
reg.num("выровн_событий", int(N.sum()), "описательный факт", nd=0)
assert int(N.sum()) == 20206, int(N.sum())

# ---- слой (а): пересылки по метаданным; источник (fwd_from_id, fwd_channel_post), получатель (channel_id, message_id)
raw = pd.read_parquet(prj.RAW_FIELDS, columns=["channel_id", "message_id", "fwd_from_type", "fwd_from_id", "fwd_channel_post"])
fw = raw[raw.fwd_from_type == "channel"].dropna(subset=["fwd_from_id", "fwd_channel_post"]).copy()
fw["src"] = fw.fwd_from_id.astype("int64"); fw["src_msg"] = fw.fwd_channel_post.astype("int64")
fw = fw[fw.src.isin(chans) & fw.channel_id.isin(chans) & (fw.src != fw.channel_id)]
n_fw_all = len(fw)
fw["src_rel"] = [(a, b) in rel for a, b in zip(fw.src, fw.src_msg)]
fw["dst_rel"] = [(a, b) in rel for a, b in zip(fw.channel_id.astype("int64"), fw.message_id.astype("int64"))]
fw_al = fw[fw.src_rel & fw.dst_rel]
# ---- слои (б) и (в): копии
cp = pd.read_parquet(prj.COPIES)
cp = cp[~cp.common_source & cp.src_id.isin(chans) & cp.dst_id.isin(chans) & (cp.src_id != cp.dst_id)].copy()
n_cp_all = len(cp)
cp["src_rel"] = [(a, b) in rel for a, b in zip(cp.src_id.astype("int64"), cp.src_message_id.astype("int64"))]
cp["dst_rel"] = [(a, b) in rel for a, b in zip(cp.dst_id.astype("int64"), cp.dst_message_id.astype("int64"))]
cp_al = cp[cp.src_rel & cp.dst_rel]
layers = {"пересылки": list(zip(fw_al.src, fw_al.channel_id.astype("int64"))),
          "дословные копии": list(zip(cp_al[cp_al.kind == "дословно"].src_id.astype("int64"), cp_al[cp_al.kind == "дословно"].dst_id.astype("int64"))),
          "близкие копии": list(zip(cp_al[cp_al.kind == "близко"].src_id.astype("int64"), cp_al[cp_al.kind == "близко"].dst_id.astype("int64")))}
reg.num("сеть25_пересылок_все_посты", n_fw_all, "описательный факт (как в НИРС)", nd=0)
reg.num("сеть25_копий_все_посты", n_cp_all, "описательный факт (как в НИРС)", nd=0)
W = {}
for nm, links in layers.items():
    Wl = np.zeros((K, K))
    for s_, d_ in links:
        Wl[cidx[d_], cidx[s_]] += 1
    W[nm] = Wl
    reg.num(f"выровн_связей_{nm}", len(links), "описательный факт (обе стороны релевантны)", nd=0)
W["все слои"] = sum(W[nm] for nm in layers)
reg.num("выровн_связей_все_слои", int(W["все слои"].sum()), "описательный факт (обе стороны релевантны)", nd=0)
reg.num("выровн_доля_связей_от_полной_сети_%", 100 * W["все слои"].sum() / (n_fw_all + n_cp_all), "описательный факт", nd=1)

# ---- уровень каналов
rows = []
def top5(x): return set(np.argsort(-np.asarray(x))[:5])
for nm, Wl in W.items():
    R = Wl.sum(axis=0); S = R / N
    r1 = stats.spearmanr(M, S); r2 = stats.spearmanr(M * N, R)
    rows.append({"слой": nm, "нормировка": "на один пост источника", "спирмен": r1.correlation, "p": r1.pvalue,
                 "общих_в_первой_пятёрке": len(top5(M) & top5(S)), "связей": int(Wl.sum())})
    rows.append({"слой": nm, "нормировка": "сырые объёмы", "спирмен": r2.correlation, "p": r2.pvalue,
                 "общих_в_первой_пятёрке": len(top5(M * N) & top5(R)), "связей": int(Wl.sum())})
    key = nm.replace(" ", "_")
    reg.num(f"выровн_{key}_на_пост_спирмен", r1.correlation, "корреляция (выровненная совокупность)", nd=2)
    reg.num(f"выровн_{key}_на_пост_p", r1.pvalue, "корреляция (выровненная совокупность)", nd=2)
    reg.num(f"выровн_{key}_сырые_спирмен", r2.correlation, "корреляция (выровненная совокупность)", nd=2)
    reg.num(f"выровн_{key}_сырые_p", r2.pvalue, "корреляция (выровненная совокупность)", nd=2)
    reg.num(f"выровн_{key}_на_пост_общих_в_пятёрке", len(top5(M) & top5(S)), "описательный факт", nd=0)
    reg.num(f"выровн_{key}_сырые_общих_в_пятёрке", len(top5(M * N) & top5(R)), "описательный факт", nd=0)
summ = pd.DataFrame(rows)
# для сравнения: сеть по всем постам (как в НИРС), на тех же 25 каналах
raw_W = np.zeros((K, K))
for s_, d_ in zip(fw.src, fw.channel_id.astype("int64")):
    raw_W[cidx[d_], cidx[s_]] += 1
for s_, d_ in zip(cp.src_id.astype("int64"), cp.dst_id.astype("int64")):
    raw_W[cidx[d_], cidx[s_]] += 1
Rn = raw_W.sum(axis=0)
r_old = stats.spearmanr(M, Rn); r_oldn = stats.spearmanr(M, Rn / N); r_oldv = stats.spearmanr(M * N, Rn)
for lab, r in [("сеть по всем постам, сырой вес (как в НИРС)", r_old), ("сеть по всем постам на релевантный пост", r_oldn), ("сеть по всем постам против модели × объём", r_oldv)]:
    summ = pd.concat([summ, pd.DataFrame([{"слой": lab, "нормировка": "сверка", "спирмен": r.correlation, "p": r.pvalue, "общих_в_первой_пятёрке": np.nan, "связей": int(raw_W.sum())}])], ignore_index=True)
reg.num("сверка_нирс_спирмен", r_old.correlation, "сверка с сохранённым сравнением", nd=2)
reg.num("сверка_нирс_p", r_old.pvalue, "сверка с сохранённым сравнением", nd=2)
t = save_tab(summ, "06b_correlation_summary.csv")

Wt = W["все слои"]; R = Wt.sum(axis=0); S = R / N
chdf = pd.DataFrame({"канал": [names[c] for c in chans], "тип": [prj.ctype(names[c]) for c in chans], "релевантных_постов": N.astype(int),
                     "влияние_модели_на_пост": M, "влияние_модели_x_объём": M * N,
                     "сеть_пересылки_сырой": W["пересылки"].sum(axis=0), "сеть_дословные_сырой": W["дословные копии"].sum(axis=0),
                     "сеть_близкие_сырой": W["близкие копии"].sum(axis=0), "сеть_все_сырой": R,
                     "сеть_пересылки_на_пост": W["пересылки"].sum(axis=0) / N, "сеть_дословные_на_пост": W["дословные копии"].sum(axis=0) / N,
                     "сеть_близкие_на_пост": W["близкие копии"].sum(axis=0) / N, "сеть_все_на_пост": S,
                     "ранг_модели": stats.rankdata(-M), "ранг_сети_на_пост": stats.rankdata(-S), "ранг_сети_сырой": stats.rankdata(-R),
                     "сеть_все_посты_сырой_НИРС": Rn})
save_tab(chdf.sort_values("влияние_модели_на_пост", ascending=False), "06b_channels_model_and_network_aligned.csv")
top_m = [names[chans[i]] for i in np.argsort(-M)[:5]]; top_s = [names[chans[i]] for i in np.argsort(-S)[:5]]; top_r = [names[chans[i]] for i in np.argsort(-R)[:5]]
reg.num("выровн_первая_пятёрка_модели", "; ".join(top_m), "описательный факт", nd=None)
reg.num("выровн_первая_пятёрка_сети_на_пост", "; ".join(top_s), "описательный факт", nd=None)
reg.num("выровн_первая_пятёрка_сети_сырая", "; ".join(top_r), "описательный факт", nd=None)

# ---- уровень пар каналов
off = ~np.eye(K, dtype=bool)
x = A[off]
for lab, Y in [("сырые_связи", Wt), ("на_пост_источника", Wt / N[None, :])]:
    y = Y[off]
    obs = stats.spearmanr(x, y).correlation
    null = []
    for _ in range(2000):
        pm = rng.permutation(K)
        null.append(stats.spearmanr(x, Y[np.ix_(pm, pm)][off]).correlation)
    null = np.array(null)
    reg.num(f"выровн_пары_{lab}_спирмен", obs, "оценка с контролем (перестановка узлов)", nd=2)
    reg.num(f"выровн_пары_{lab}_нуль_975", np.percentile(null, 97.5), "оценка с контролем (перестановка узлов)", nd=2)
    reg.num(f"выровн_пары_{lab}_p", (1 + (null >= obs).sum()) / (1 + len(null)), "оценка с контролем (перестановка узлов)", nd=3)
    print("pairs", lab, round(obs, 3), "null 97.5:", round(np.percentile(null, 97.5), 3))
reg.num("выровн_пар_всего", int(off.sum()), "описательный факт", nd=0)
reg.num("выровн_пар_с_сетевой_связью_%", 100 * (Wt[off] > 0).mean(), "описательный факт", nd=0)
ii, jj = np.where(off)
pairs = pd.DataFrame({"берёт": [names[chans[i]] for i in ii], "у_кого": [names[chans[j]] for j in jj], "модель": x,
                      "сеть_связей": Wt[off], "сеть_на_пост_источника": (Wt / N[None, :])[off]})
save_tab(pairs.sort_values("модель", ascending=False), "06b_pairs_model_and_network_aligned.csv")
reg.save()
print(summ.round(3).to_string(index=False))
print(chdf.sort_values("влияние_модели_на_пост", ascending=False)[["канал", "релевантных_постов", "влияние_модели_на_пост", "сеть_все_сырой", "сеть_все_на_пост", "ранг_модели", "ранг_сети_на_пост", "ранг_сети_сырой"]].round(3).to_string(index=False))
