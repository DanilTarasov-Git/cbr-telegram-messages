# Observed network of forwards and copies, mutual-copy cluster, network groups, sign flips (Section 6, Appendix C).
# Runs on the released data. Original file: 05_link_network.py
"""Р5. Реальная сеть связей между каналами: пересылки (поля сырья Telethon) и копии (таблица атласа).

Входные таблицы прошлой работы читаются как данные (журнал/ВОПРОСЫ.md, В2). Метки посылов и направления — из preds.parquet.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa
import networkx as nx
from scipy import stats

reg = Registry("05_link_network")
rng = np.random.default_rng(SEED)
E = "описательный факт"

corp = read_corpus(["channel_id", "channel_name", "message_id", "post_date", "views", "bert_topic_any"])
corp["dt"] = to_msk(corp.post_date)
names = corp.drop_duplicates("channel_id").set_index("channel_id").channel_name
core = set(names.index)

# ---------------------------------------------------------------- пересылки
raw = pd.read_parquet(RAW_FIELDS, columns=["channel_id", "message_id", "date", "views", "fwd", "fwd_from_type", "fwd_from_id", "fwd_channel_post"])
fw = raw[(raw.fwd_from_type == "channel")].copy()
fw["src"] = fw.fwd_from_id.astype("int64")
reg.num("сообщений_с_заголовком_пересылки", int(raw.fwd.sum()), E, nd=0)
fw = fw[fw.src != fw.channel_id]
reg.num("пересылок_из_каналов", len(fw), E, nd=0)
fw["in_core"] = fw.src.isin(core)
reg.num("пересылок_внутри_сотни", int(fw.in_core.sum()), E, nd=0)
reg.num("пересылок_внутри_сотни_%", 100 * fw.in_core.mean(), E, nd=0)
reg.num("внешних_каналов_источников", fw[~fw.in_core].src.nunique(), E, nd=0)
reg.num("каналов_сотни_пересылающих", fw.channel_id.nunique(), E, nd=0)
fin = fw[fw.in_core]
edges = fin.groupby(["src", "channel_id"]).size().rename("n").reset_index()
reg.num("рёбер_пересылок_внутри_сотни", len(edges), E, nd=0)
e2 = edges[edges.n >= 2]
G = nx.DiGraph(); G.add_weighted_edges_from(e2[["src", "channel_id", "n"]].itertuples(index=False))
reg.num("граф_пересылок_узлов", G.number_of_nodes(), E, nd=0)
reg.num("граф_пересылок_рёбер", G.number_of_edges(), E, nd=0)
reg.num("граф_пересылок_плотность", nx.density(G), E, nd=3)
save_tab(edges.assign(src_name=edges.src.map(names), dst_name=edges.channel_id.map(names)), "05_forwards_edges_panel.csv")

# ---------------------------------------------------------------- копии
cp = pd.read_parquet(COPIES)
cp = cp[~cp.common_source & cp.src_id.isin(core) & cp.dst_id.isin(core)]
reg.num("копий_пар_дословных", int((cp.kind == "дословно").sum()), E, nd=0)
reg.num("копий_пар_близких", int((cp.kind == "близко").sum()), E, nd=0)
reg.num("копий_медиана_запаздывания_минут_дословных", 60 * cp[cp.kind == "дословно"].lag_hours.median(), E, nd=0)

# ---------------------------------------------------------------- сетка взаимных копий: взаимные копии внутри финансовых каналов
cpe = cp.groupby(["src_id", "dst_id"]).size().rename("n").reset_index()
finch = {i for i in core if ctype(names[i]) == "финансовые"}
cpe_f = cpe[cpe.src_id.isin(finch) & cpe.dst_id.isin(finch)]
mut = cpe_f.merge(cpe_f, left_on=["src_id", "dst_id"], right_on=["dst_id", "src_id"], suffixes=("", "_back"))
mut = mut[(mut.n >= 10) & (mut.n_back >= 10)]
H = nx.Graph(); H.add_edges_from(mut[["src_id", "dst_id"]].itertuples(index=False))
comp = max(nx.connected_components(H), key=len) if H.number_of_nodes() else set()
FINNET = set(comp)
reg.num("финансовая_сетка_каналов", len(FINNET), "оценка по поведению (взаимные копии не менее 10 в обе стороны)", nd=0)
print("финансовая сетка:", sorted(names[i] for i in FINNET))
BROKER_NAMES = {"Сам ты инвестор!", "РБК. Новости. Главное", "РБК Крипто", "InvestFuture", "IF Stocks", "IF Bonds — Облигации РФ"}


def contour(cid):
    n = names.get(cid, "")
    if n == "Банк России":
        return "Банк России"
    if cid in FINNET:
        return "сетка взаимных копий"
    t = ctype(n)
    if t == "банковские" or n in BROKER_NAMES:
        return "банки, брокеры и РБК"
    if t == "агентства и СМИ":
        return "агентства и СМИ"
    if t == "политические":
        return "политические"
    return "прочие финансовые и крипто"


CONT = ["банки, брокеры и РБК", "сетка взаимных копий", "агентства и СМИ", "политические", "прочие финансовые и крипто", "Банк России"]
pd.DataFrame({"channel_id": sorted(core), "канал": [names[i] for i in sorted(core)], "контур": [contour(i) for i in sorted(core)]}).to_csv(TAB / "05_channel_clusters.csv", index=False)
for k in CONT:
    reg.num(f"каналов_в_контуре_{k}", sum(contour(i) == k for i in core), E, nd=0)

# ---------------------------------------------------------------- посылы по контурам: все пары и связанные (производные) посты
pr = pairs_long()
pr = pr[pr.month.isin(MONTHS)]
pr["контур"] = pr.channel_id.map(contour)
rows = []
for tk in TKEYS:
    s = pr[pr.theme == tk]
    for k in CONT:
        x = s[s.контур == k]
        rows.append({"посыл": tk, "контур": k, "доля_пар_%": 100 * len(x) / len(s), "доля_просмотров_%": 100 * x.views.sum() / s.views.sum(),
                     "эхо_%": 100 * x.plus.mean() if len(x) else np.nan})
cont = pd.DataFrame(rows)
t = save_tab(cont, "05_messages_by_cluster.csv")
for _, r in cont.iterrows():
    reg.num(f"контур_{r.контур}_{r.посыл}_доля_пар_%", r["доля_пар_%"], E, t, nd=0)
    reg.num(f"контур_{r.контур}_{r.посыл}_доля_просмотров_%", r["доля_просмотров_%"], E, t, nd=0)
    reg.num(f"контур_{r.контур}_{r.посыл}_эхо_%", r["эхо_%"], E, t, nd=0)

# связи: пересылки внутри сотни + копии; метки исходного поста по preds
lab = load_preds([f"pred_{t}" for t in TKEYS] + [f"{t}_direction_pred" for t in TKEYS])
lab = lab.set_index(["channel_id", "message_id"])
L1 = fin.rename(columns={"src": "src_id", "fwd_channel_post": "src_mid", "channel_id": "dst_id", "message_id": "dst_mid"})[["src_id", "src_mid", "dst_id", "dst_mid", "views"]].assign(kind="пересылка")
L2 = cp.rename(columns={"src_message_id": "src_mid", "dst_message_id": "dst_mid"})[["src_id", "src_mid", "dst_id", "dst_mid", "views", "kind"]]
L2["kind"] = L2.kind.map({"дословно": "дословная копия", "близко": "близкая копия"})
L = pd.concat([L1, L2], ignore_index=True).dropna(subset=["src_mid"])
L["src_mid"] = L.src_mid.astype("int64")
L["views"] = L.views.fillna(0)
for side in ("src", "dst"):
    key = list(zip(L[f"{side}_id"], L[f"{side}_mid"]))
    sub = lab.reindex(key)
    for tk in TKEYS:
        L[f"{side}_{tk}"] = sub[f"pred_{tk}"].fillna(0).values
        L[f"{side}_dir_{tk}"] = sub[f"{tk}_direction_pred"].values
reg.num("связей_всего_пересылки_и_копии", len(L), E, nd=0)
reg.num("связей_исходный_пост_с_посылом_%", 100 * (L[[f"src_{t}" for t in TKEYS]].sum(axis=1) > 0).mean(), E, nd=1)
base_share = 100 * corp[corp.dt.dt.strftime("%Y-%m").isin(MONTHS)].bert_topic_any.fillna(0).mean()
reg.num("доля_постов_с_посылом_в_корпусе_%", base_share, E, nd=1)
for kind in L.kind.unique():
    x = L[L.kind == kind]
    reg.num(f"связей_{kind}_исходный_пост_с_посылом_%", 100 * (x[[f"src_{t}" for t in TKEYS]].sum(axis=1) > 0).mean(), E, nd=1)

L["src_c"] = L.src_id.map(contour); L["dst_c"] = L.dst_id.map(contour)
rows = []
for tk in TKEYS:
    x = L[L[f"src_{tk}"] == 1]
    for k in CONT:
        rows.append({"посыл": tk, "контур_источника": k, "доля_производных_%": 100 * (x.src_c == k).mean(),
                     "доля_просмотров_производных_%": 100 * x.views[x.src_c == k].sum() / x.views.sum() if x.views.sum() else np.nan,
                     "внутри_контура_%": 100 * ((x.src_c == k) & (x.dst_c == k)).sum() / max((x.src_c == k).sum(), 1)})
    reg.num(f"производных_постов_{tk}", len(x), E, nd=0)
lk = pd.DataFrame(rows)
t = save_tab(lk, "05_messages_by_cluster_links.csv")
for _, r in lk.iterrows():
    reg.num(f"связи_{r.контур_источника}_{r.посыл}_доля_%", r["доля_производных_%"], E, t, nd=0)
    reg.num(f"связи_{r.контур_источника}_{r.посыл}_доля_просм_%", r["доля_просмотров_производных_%"], E, t, nd=0)

# ---------------------------------------------------------------- однородность тона по рёбрам пересылок (n ≥ 2)
echo_ch = pr.groupby("channel_id").plus.mean()
npairs = pr.groupby("channel_id").size()
okch = npairs[npairs >= 30].index
ee = e2[e2.src.isin(okch) & e2.channel_id.isin(okch)]
obs = np.corrcoef(echo_ch[ee.src].values, echo_ch[ee.channel_id].values)[0, 1]
vals = echo_ch[okch].values; idx = {c: i for i, c in enumerate(okch)}
a = np.array([idx[c] for c in ee.src]); b = np.array([idx[c] for c in ee.channel_id])
null = []
for _ in range(2000):
    pv = rng.permutation(vals)
    null.append(np.corrcoef(pv[a], pv[b])[0, 1])
null = np.array(null)
reg.num("однородность_тона_рёбер", len(ee), E, nd=0)
reg.num("однородность_тона_корр", obs, "оценка с контролем (перестановки)", nd=2)
reg.num("однородность_тона_нуль_975", np.percentile(null, 97.5), "оценка с контролем (перестановки)", nd=2)
reg.num("однородность_тона_нуль_медиана", np.median(null), "оценка с контролем (перестановки)", nd=2)
reg.num("однородность_тона_p", (1 + (null >= obs).sum()) / (1 + len(null)), "оценка с контролем (перестановки)", nd=3)

# ---------------------------------------------------------------- перевороты знака: связанные пары против случайных пар того же дня и посыла
pr["day"] = pr.dt.dt.floor("D")
pool = {(tk, d): g_.plus.values for (tk, d), g_ in pr.groupby(["theme", "day"])}
dtime = lab["dt"]
rows = []
for tk in TKEYS:
    x = L[(L[f"src_{tk}"] == 1) & (L[f"dst_{tk}"] == 1)].copy()
    x["sp"] = (x[f"src_dir_{tk}"] == "+").astype(int); x["dp"] = (x[f"dst_dir_{tk}"] == "+").astype(int)
    flip = (x.sp != x.dp)
    days_ = dtime.reindex(list(zip(x.dst_id, x.dst_mid))).dt.floor("D").values
    # нуль: для каждой связанной пары — случайная пара постов того же посыла и дня
    nl = []
    for _ in range(200):
        f = []
        for d in days_:
            v = pool.get((tk, pd.Timestamp(d).tz_localize("UTC").tz_convert(MSK) if pd.Timestamp(d).tzinfo is None else pd.Timestamp(d)))
            if v is None or len(v) < 2:
                continue
            i, j = rng.integers(0, len(v), 2)
            f.append(v[i] != v[j])
        nl.append(np.mean(f))
    nl = np.array(nl)
    row = {"посыл": tk, "связанных_пар": len(x), "переворотов_%": 100 * flip.mean(), "нуль_%": 100 * nl.mean(),
           "нуль_25_%": 100 * np.percentile(nl, 2.5), "p_меньше": (1 + (nl <= flip.mean()).sum()) / (1 + len(nl))}
    for kind in ["пересылка", "дословная копия", "близкая копия"]:
        row[f"переворотов_{kind}_%"] = 100 * flip[x.kind == kind].mean() if (x.kind == kind).any() else np.nan
    rows.append(row)
fl = pd.DataFrame(rows)
t = save_tab(fl, "05_sign_flips.csv")
for _, r in fl.iterrows():
    reg.num(f"перевороты_{r.посыл}_%", r["переворотов_%"], "оценка с контролем", t, nd=0)
    reg.num(f"перевороты_нуль_{r.посыл}_%", r["нуль_%"], "оценка с контролем", t, nd=0)
    reg.num(f"перевороты_связанных_пар_{r.посыл}", r.связанных_пар, E, t, nd=0)
reg.num("перевороты_мин_%", fl["переворотов_%"].min(), "оценка с контролем", t, nd=0)
reg.num("перевороты_макс_%", fl["переворотов_%"].max(), "оценка с контролем", t, nd=0)
reg.num("перевороты_нуль_мин_%", fl["нуль_%"].min(), "оценка с контролем", t, nd=0)
reg.num("перевороты_нуль_макс_%", fl["нуль_%"].max(), "оценка с контролем", t, nd=0)

# ---------------------------------------------------------------- пересылаемость против подписчиков
subs = load_subs().dropna(subset=["channel_id"]).drop_duplicates("channel_id").set_index("channel_id").subscriber_count
outw = fin.groupby("src").size().reindex(sorted(core), fill_value=0)
cpo = cp.groupby("src_id").size().reindex(sorted(core), fill_value=0)
d = pd.DataFrame({"пересылают": outw, "копируют": cpo, "подписчики": subs.reindex(sorted(core))}).dropna()
r1 = stats.spearmanr(d.пересылают, d.подписчики); r2 = stats.spearmanr(d.копируют, d.подписчики)
reg.num("спирмен_пересылаемость_подписчики", r1.correlation, "корреляция", nd=2)
reg.num("спирмен_пересылаемость_подписчики_p", r1.pvalue, "корреляция", nd=2)
reg.num("спирмен_копируемость_подписчики", r2.correlation, "корреляция", nd=2)
reg.num("каналов_с_подписчиками", len(d), E, nd=0)
save_tab(d.reset_index().rename(columns={"index": "channel_id"}), "05_channel_network_weight.csv")

# ---------------------------------------------------------------- канал Банка России как узел
cbid = [i for i in core if names[i] == "Банк России"][0]
x = fw[fw.src == cbid]
reg.num("цб_пересылок_каналами_сотни", len(x), E, nd=0)
reg.num("цб_переславших_каналов", x.channel_id.nunique(), E, nd=0)
reg.num("цб_пересланных_постов", x.fwd_channel_post.nunique(), E, nd=0)
reg.num("цб_пересылок_медиана_минут", (pd.to_datetime(x.date, utc=True) - pd.to_datetime(corp.set_index(["channel_id", "message_id"]).reindex(list(zip([cbid] * len(x), x.fwd_channel_post.astype("int64")))).post_date.values, utc=True)).dt.total_seconds().median() / 60 if len(x) else np.nan, E, nd=0)
for tk in TKEYS:
    s = pr[pr.theme == tk]
    reg.num(f"цб_доля_просмотров_{tk}_%", 100 * s.views[s.channel_id == cbid].sum() / s.views.sum(), E, nd=1)
cbv = [100 * pr[(pr.theme == tk) & (pr.channel_id == cbid)].views.sum() / pr[pr.theme == tk].views.sum() for tk in TKEYS]
reg.num("цб_доля_просмотров_мин_%", min(cbv), E, nd=1)
reg.num("цб_доля_просмотров_макс_%", max(cbv), E, nd=1)
ag = [100 * pr[(pr.theme == tk) & (pr.тип == "агентства и СМИ")].views.sum() / pr[pr.theme == tk].views.sum() for tk in TKEYS]
reg.num("агентства_доля_просмотров_по_посылу_мин_%", min(ag), E, nd=0)
reg.num("агентства_доля_просмотров_по_посылу_макс_%", max(ag), E, nd=0)

# узлы для рисунка графа
nodes = pd.DataFrame({"channel_id": sorted(core)})
nodes["канал"] = nodes.channel_id.map(names); nodes["контур"] = nodes.channel_id.map(contour)
nodes["эхо"] = nodes.channel_id.map(echo_ch); nodes["пар"] = nodes.channel_id.map(npairs).fillna(0)
nodes["подписчики"] = nodes.channel_id.map(subs)
save_tab(nodes, "05_nodes.csv")
ce = cpe[cpe.n >= 10]
save_tab(ce.assign(src_name=ce.src_id.map(names), dst_name=ce.dst_id.map(names)), "05_copies_edges_panel.csv")
reg.save()
print(cont[cont.посыл == "t4"].round(1)); print(lk.round(1).to_string()); print(fl.round(1).to_string())
