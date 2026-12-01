# Russian figures of the competition version (October 2026). Repository copy of код/10_figures.py; output: outputs/figures/.
# Run from the repository root: python -I code/figures/ru/10_figures_ru.py
"""Рисунки статьи. Один рисунок — одна мысль; заголовок формулирует вывод; палитра и имена посылов едины (common.py).
Сохраняются в статья/рисунки/ в PNG (300 dpi) и PDF, ширина 16 см."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "analysis"))   # repository: common.py in code/analysis
from common import *  # noqa
import os  # noqa: E402
TAB = TAB if os.environ.get("FIGURES_FROM_OUTPUTS") == "1" else REF_TAB   # repository: released tables by default
import networkx as nx
from matplotlib.patches import FancyBboxPatch
import matplotlib.dates as mdates

plt = mpl()
reg = Registry("10_figures")
TH = TKEYS


def title(ax, s, sub=None):
    ax.set_title(s, loc="left", fontsize=9.5, fontweight="bold", color=DARK, pad=12 if sub else 6)
    if sub:
        ax.text(0, 1.01, sub, transform=ax.transAxes, fontsize=7.5, color=GREY, va="bottom")


# ================================================================ Рисунок 1. Схема: как пост становится данными
fig, ax = plt.subplots(figsize=(WIDTH, 7.2 * CM))
ax.set_xlim(0, 100); ax.set_ylim(0, 46); ax.axis("off")


def box(x, y, w, h, text, fc="#F4F6F8", ec="#9AA3AE", fs=7.3, bold=False, color=DARK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fc, ec=ec, lw=0.8))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color, wrap=True, fontweight="bold" if bold else "normal")


def arrow(x1, y1, x2, y2, text=None):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", color="#555", lw=0.8))
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 1.3, text, ha="center", fontsize=6.5, color=GREY)


ax.text(0, 44.5, "Как пост становится данными: одна публикация — несколько пар «пост × посыл», у каждой своё направление",
        fontsize=9.5, fontweight="bold", color=DARK, va="top")
box(0.5, 13, 22, 24, "Условный пост канала\n\n«ЦБ сохранил ставку\n16%: снижения\nдо конца года не будет.\nА яйца дорожают\nиз-за санкций»", fc="white", fs=6.9)
arrow(23.5, 25, 30.5, 25); ax.text(27, 26, "модель\nтем", ha="center", va="bottom", fontsize=6.0, color=GREY)
box(31.5, 29, 25, 8, "посыл\n«ставка надолго»", fc="white", ec=COL["t1"], color=COL["t1"], bold=True, fs=7)
box(31.5, 13, 25, 8, "посыл\n«инфляция от спроса»", fc="white", ec=COL["t4"], color=COL["t4"], bold=True, fs=7)
for yy in (33, 17):
    arrow(57.5, yy, 63.5, yy); ax.text(60.5, yy + 1.0, "модель\nзнака", ha="center", va="bottom", fontsize=6.0, color=GREY)
box(64.5, 29, 34.5, 8, "к посылу: ставку не снизят быстро\n→ пара считается ЭХОМ", fc="#E8F0FA", ec=ECHO, color=ECHO, fs=6.9)
box(64.5, 13, 34.5, 8, "против посыла: цены растут из-за\nвнешних причин → КОНТРНАРРАТИВ", fc="#FBEAEA", ec=COUNTER, color=COUNTER, fs=6.9)
ax.text(0.5, 6.5, "Эхо по посылу — доля его пар «к посылу»; контрнарратив — доля пар «против». Те же доли, взвешенные просмотрами,\n"
        "показывают, что видит аудитория. Метки ставят модели: темы с F1 0,50–0,85, направление с точностью 0,76; нейтрального класса нет.",
        fontsize=7, color="#333", va="center")
save_fig(fig, "рис01_схема_данных", reg, "схема")

# ================================================================ Рисунок 2. Эхо по посылам
e = pd.read_csv(TAB / "02_echo_by_message.csv").set_index("посыл")
order = e.sort_values("эхо_посты_%").index.tolist()
fig, ax = plt.subplots(figsize=(WIDTH, 6.4 * CM))
for i, tk in enumerate(order):
    r = e.loc[tk]
    ax.plot([0, 100], [i, i], color=LIGHT, lw=0.6, zorder=0)
    ax.plot([r["ниж_%"], r["верх_%"]], [i, i], color=COL[tk], lw=3, alpha=0.35, solid_capstyle="round")
    ax.scatter(r["эхо_посты_%"], i, s=46, color=COL[tk], zorder=3, label="по постам (полоса — 95% интервал по каналам)" if i == 0 else None)
    ax.scatter(r["эхо_просмотры_%"], i, s=46, marker="D", facecolor="white", edgecolor=COL[tk], lw=1.2, zorder=4, label="по просмотрам" if i == 0 else None)
    ax.scatter(r["эхо_поправка_%"], i, s=30, marker="|", color=DARK, zorder=4, lw=1.5, label="с поправкой на ошибки модели" if i == 0 else None)
    ax.text(-2, i, SHORT[tk], ha="right", va="center", fontsize=8, color=COL[tk], fontweight="bold")
    ax.text(r["верх_%"] + 2, i, f"{fmt(r['эхо_посты_%'], 0)}%", va="center", fontsize=7.5, color=COL[tk])
ax.axvline(50, color=GREY, lw=0.8, ls="--")
ax.text(50.5, len(order) - 0.45, "поровну «к посылу» и «против»", fontsize=6.8, color=GREY)
ax.annotate("только каждая седьмая пара объясняет рост цен спросом; остальные\nназывают курс, санкции, продавцов, государство или не называют причины",
            xy=(e.loc["t4", "эхо_посты_%"], order.index("t4")), xytext=(53, order.index("t4") + 0.05), fontsize=6.8, color=COUNTER,
            va="center", arrowprops=dict(arrowstyle="-", color=COUNTER, lw=0.6))
ax.set_xlim(0, 100); ax.set_yticks([]); ax.set_ylim(-0.6, len(order) - 0.2)
ax.set_xlabel("доля пар «к посылу» (эхо), %")
ax.spines["left"].set_visible(False)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=3, frameon=False, fontsize=6.8)
title(ax, "Причины инфляции медиаслой почти не объясняет спросом, а сбережения и ставку пересказывает в рамке регулятора")
save_fig(fig, "рис02_echo_by_message", reg, "описательный факт по меткам")

# ================================================================ Рисунок 3. Окно первых часов
prof = pd.read_csv(TAB / "03_hourly_profile.csv")
ph = pd.read_csv(TAB / "03_echo_by_phase.csv")
fig, (a1, a2) = plt.subplots(2, 1, figsize=(WIDTH, 11.5 * CM), gridspec_kw={"height_ratios": [1, 1.15], "hspace": 0.55})
p = prof[(prof.час_от_релиза >= -12) & (prof.час_от_релиза <= 60)]
a1.fill_between(p.час_от_релиза, p.фон, color=LIGHT, step="post", label="обычный день: тот же день недели и час")
a1.step(p.час_от_релиза, p.пар, where="post", color=DARK, lw=1.1, label="день заседания, среднее по 10 заседаниям")
a1.axvspan(0, 3, color=ECHO, alpha=0.12)
h0 = prof[prof.час_от_релиза == 0].iloc[0]
a1.annotate(f"пресс-релиз 13:30: в первый час\nв {fmt(h0.пар / h0.фон, 0)} раз больше пар, чем обычно", xy=(0.5, h0.пар), xytext=(6, h0.пар * 0.88),
            fontsize=7, arrowprops=dict(arrowstyle="-", lw=0.6, color="#555"))
a1.annotate("пресс-конференция 15:00", xy=(1.6, prof[prof.час_от_релиза == 1].пар.iloc[0]), xytext=(6, h0.пар * 0.55), fontsize=7,
            arrowprops=dict(arrowstyle="-", lw=0.6, color="#555"))
a1.text(1.5, -9, "3 часа", ha="center", fontsize=6.8, color=ECHO)
a1.set_xlabel("часы от пресс-релиза (заседания — по пятницам; сутки 1–2 после — выходные)")
a1.set_ylabel("пар «пост × посыл» в час")
a1.set_xlim(-12, 60); a1.set_ylim(-12, h0.пар * 1.15)
a1.legend(frameon=False, loc="center left", bbox_to_anchor=(0.5, 0.3), fontsize=6.8)
title(a1, "Три часа, когда медиаслой говорит словами регулятора", "вверху — объём разговора о пяти посылах; внизу — его тон")
phases = ["сутки до", "первые 3 часа", "часы 3–24", "сутки 2–3", "сутки 4–5"]
LAB_Y = {}
for tk in TH:
    y = [ph[(ph.фаза == f) & (ph.посыл == tk)]["эхо_%"].iloc[0] for f in phases]
    lw = 2.2 if tk == "t4" else 1.0
    a2.plot(range(5), y, color=COL[tk], lw=lw, marker="o", ms=3.5 if tk != "t4" else 5, alpha=1 if tk == "t4" else 0.8)
    LAB_Y[tk] = y[-1]
ys = sorted(LAB_Y.items(), key=lambda kv: kv[1])
for i in range(1, len(ys)):
    if ys[i][1] - ys[i - 1][1] < 7:
        ys[i] = (ys[i][0], ys[i - 1][1] + 7)
for tk, yv in ys:
    a2.text(4.12, yv, SHORT[tk], fontsize=7, color=COL[tk], va="center", fontweight="bold" if tk == "t4" else "normal")
a2.axvspan(0.6, 1.4, color=ECHO, alpha=0.12)
y4 = [ph[(ph.фаза == f) & (ph.посыл == "t4")]["эхо_%"].iloc[0] for f in phases]
a2.annotate(f"причины инфляции: {fmt(y4[1], 0)}% эха\nв первые три часа против {fmt(y4[3], 0)}%\nна вторые-третьи сутки",
            xy=(1, y4[1]), xytext=(2.2, 96), fontsize=7, va="top", color=COL["t4"], arrowprops=dict(arrowstyle="-", lw=0.6, color=COL["t4"]))
a2.set_xticks(range(5)); a2.set_xticklabels(phases)
a2.set_ylabel("эхо, % пар «к посылу»"); a2.set_ylim(0, 105); a2.set_xlim(-0.2, 4.9)
save_fig(fig, "рис03_first_hours_window", reg, "причинная оценка с плацебо")

# ================================================================ Рисунок 4. Кто говорит и кого видят
pr = pairs_long()
pr = pr[pr.month.isin(MONTHS)]
types = ["агентства и СМИ", "финансовые", "банковские", "политические", "криптовалютные", "официальные"]
sh = pr.groupby("тип").agg(n=("plus", "size"), v=("views", "sum"))
sh["доля_пар"] = 100 * sh.n / sh.n.sum(); sh["доля_просм"] = 100 * sh.v / sh.v.sum()
et = pr.groupby(["тип", "theme"]).plus.mean().unstack() * 100
t4tab = save_tab(sh.reset_index(), "10_fig04_types_shares.csv"); t4e = save_tab(et.reset_index(), "10_fig04_types_echo.csv")
for ty in et.index:
    for tk in TH:
        reg.num(f"эхо_тип_{ty}_{tk}_%", et.loc[ty, tk], "описательный факт по меткам", t4e, nd=0)
    reg.num(f"доля_пар_тип_{ty}_%", sh.loc[ty, "доля_пар"], "описательный факт", t4tab, nd=0)
    reg.num(f"доля_просмотров_тип_{ty}_%", sh.loc[ty, "доля_просм"], "описательный факт", t4tab, nd=0)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(WIDTH, 6.4 * CM), gridspec_kw={"width_ratios": [1, 1.35], "wspace": 0.75})
for i, ty in enumerate(types[::-1]):
    r = sh.loc[ty]
    a1.plot([r.доля_пар, r.доля_просм], [i, i], color=LIGHT, lw=3, zorder=1)
    a1.scatter(r.доля_пар, i, color=GREY, s=28, zorder=2, label="доля пар" if i == 0 else None)
    a1.scatter(r.доля_просм, i, color=DARK, s=28, marker="D", zorder=3, label="доля просмотров" if i == 0 else None)
a1.set_yticks(range(len(types))); a1.set_yticklabels(types[::-1], fontsize=7.5)
a1.set_xlabel("% всех пар о посылах"); a1.legend(frameon=False, fontsize=6.8, loc="lower right")
a1.set_title("объём и видимость", fontsize=8, loc="left", color=GREY)
for j, tk in enumerate(TH):
    for i, ty in enumerate(types[::-1]):
        v = et.loc[ty, tk]
        hl = ty == "агентства и СМИ"
        a2.scatter(j, i, s=20 + 2.2 * v, color=COL[tk], alpha=0.95 if hl else 0.45, edgecolor=DARK if hl else "none", lw=0.8)
        a2.text(j, i - 0.42, fmt(v, 0), ha="center", va="top", fontsize=6.3, color=DARK if hl else GREY, fontweight="bold" if hl else "normal")
a2.set_xticks(range(5)); a2.set_xticklabels([SHORT[t] for t in TH], rotation=25, ha="right", fontsize=7)
a2.set_yticks(range(len(types))); a2.set_yticklabels(types[::-1], fontsize=7); a2.set_ylim(-0.8, len(types) - 0.4)
a2.set_title("эхо по посылам, % (размер кружка — доля эха)", fontsize=8, loc="left", color=GREY)
fig.suptitle("Объём разговора дают финансовые каналы, видимость — агентства, а у агентств причины инфляции почти всегда «внешние»",
             x=0.0, ha="left", fontsize=9.5, fontweight="bold", color=DARK, y=1.03)
save_fig(fig, "рис04_типы_каналов", reg, "описательный факт по меткам")

# ================================================================ Рисунок 5. Реальная сеть
nodes = pd.read_csv(TAB / "05_nodes.csv").set_index("channel_id")
fe = pd.read_csv(TAB / "05_forwards_edges_panel.csv"); fe = fe[fe.n >= 2]
ce = pd.read_csv(TAB / "05_copies_edges_panel.csv")
G = nx.Graph()
for s_, d_, n in fe[["src", "channel_id", "n"]].itertuples(index=False):
    G.add_edge(s_, d_, w=G.get_edge_data(s_, d_, {"w": 0})["w"] + n, k="f")
for s_, d_, n in ce[["src_id", "dst_id", "n"]].itertuples(index=False):
    G.add_edge(s_, d_, w=G.get_edge_data(s_, d_, {"w": 0})["w"] + n, k="c")
G.remove_nodes_from([n for n in list(G) if n not in nodes.index])
for u, v, d in G.edges(data=True):
    d["lw"] = np.log1p(d["w"])
pos = nx.spring_layout(G, weight="lw", seed=7, k=0.75, iterations=500)
fig, ax = plt.subplots(figsize=(WIDTH, 11 * CM))
for u, v, d in G.edges(data=True):
    ax.plot([pos[u][0], pos[v][0]], [pos[u][1], pos[v][1]], color="#B8BEC6", lw=0.25 + 0.25 * d["lw"], alpha=0.55, zorder=1)
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
cm = LinearSegmentedColormap.from_list("ec", [COUNTER, "#F3F3F3", ECHO])
norm = TwoSlopeNorm(vmin=0.2, vcenter=0.55, vmax=0.9)
xs = [n for n in G if nodes.loc[n, "пар"] >= 30]
sc = ax.scatter([pos[n][0] for n in xs], [pos[n][1] for n in xs], s=[12 + 0.12 * nodes.loc[n, "пар"] for n in xs],
                c=[nodes.loc[n, "эхо"] for n in xs], cmap=cm, norm=norm, edgecolor="#444", lw=0.4, zorder=3)
rest = [n for n in G if nodes.loc[n, "пар"] < 30]
ax.scatter([pos[n][0] for n in rest], [pos[n][1] for n in rest], s=10, color="white", edgecolor="#888", lw=0.4, zorder=2)
lab = ["Елена Панина", "Русский Демиург", "Банкста", "Баррель черной икры", "Банкофф - Финансы", "РБК. Новости. Главное",
       "РИА Новости", "Альфа-Инвестиции", "СберИнвестиции", "Банк России", "channel_1378437077"]
for n in G:
    nm = nodes.loc[n, "канал"]
    if nm in lab:
        ax.text(pos[n][0], pos[n][1] + 0.035, nm.replace(" - Финансы", "").replace(". Новости. Главное", ""), fontsize=6.2, ha="center", va="bottom", color=DARK, zorder=5,
                bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.75))
cb = fig.colorbar(sc, ax=ax, fraction=0.03, pad=0.01)
cb.set_label("эхо канала: синий — к посылам, красный — против", fontsize=6.8)
cb.ax.tick_params(labelsize=6.5)
ax.axis("off")
ax.text(0, 1.06, "Реальная сеть пересылок и копий распадается на сетки, а каналы берут у тех, кто так же говорит о политике",
        transform=ax.transAxes, fontsize=9.5, fontweight="bold", color=DARK)
ax.text(0, 1.015, "линия — не менее двух пересылок или десяти копий между каналами; размер кружка — число пар о посылах; белые — каналы почти без посылов",
        transform=ax.transAxes, fontsize=7, color=GREY)
save_fig(fig, "рис05_link_network", reg, "описательный факт; однородность — оценка с контролем")

# ================================================================ Рисунок 6. Через кого идут посылы
lk = pd.read_csv(TAB / "05_messages_by_cluster_links.csv")
CONT = ["банки, брокеры и РБК", "сетка взаимных копий", "агентства и СМИ", "политические", "прочие финансовые и крипто", "Банк России"]
CC = {"банки, брокеры и РБК": "#4A5A78", "сетка взаимных копий": "#B0753A", "агентства и СМИ": "#8A8F98", "политические": "#B5485D",
      "прочие финансовые и крипто": "#C9CED6", "Банк России": "#2B6CB0"}
fig, ax = plt.subplots(figsize=(WIDTH, 6.0 * CM))
for i, tk in enumerate(TH[::-1]):
    left = 0
    for k in CONT:
        v = lk[(lk.посыл == tk) & (lk.контур_источника == k)]["доля_производных_%"].iloc[0]
        ax.barh(i, v, left=left, color=CC[k], edgecolor="white", lw=0.6, label=k if i == 0 else None)
        if v >= 7:
            ax.text(left + v / 2, i, fmt(v, 0), ha="center", va="center", fontsize=6.8, color="white" if k not in ("прочие финансовые и крипто",) else DARK)
        left += v
    ax.text(-1.5, i, SHORT[tk], ha="right", va="center", fontsize=7.8, color=COL[tk], fontweight="bold")
ax.set_yticks([]); ax.set_xlim(0, 100); ax.spines["left"].set_visible(False)
ax.set_xlabel("% пересланных и скопированных постов с посылом, по контуру канала-источника")
ax.legend(ncol=3, frameon=False, fontsize=6.6, loc="upper center", bbox_to_anchor=(0.45, -0.32))
title(ax, "Брокеры несут посылы о ставке, цели и сбережениях, но почти не участвуют в разговоре о причинах инфляции и ипотеке")
save_fig(fig, "рис06_контуры_посылов", reg, "описательный факт")

# ================================================================ Рисунок 7. Модель по таймингам против реальной сети
evd = pd.read_csv(TAB / "06_hawkes_event_decomposition.csv")
evd["dt"] = pd.to_datetime(evd.dt, utc=True).dt.tz_convert(MSK)
d0 = evd[(evd.dt >= pd.Timestamp("2023-12-15 06:00", tz=MSK)) & (evd.dt < pd.Timestamp("2023-12-16 00:00", tz=MSK))].copy()
d0["h"] = d0.dt.dt.hour
hh = d0.groupby("h")[["P_bg", "P_cb", "P_f", "P_s"]].sum().reindex(range(6, 24), fill_value=0)
chm = pd.read_csv(TAB / "06_channels_model_and_network.csv")
fig, (a1, a2) = plt.subplots(1, 2, figsize=(WIDTH, 7.2 * CM), gridspec_kw={"width_ratios": [1.1, 1], "wspace": 0.35})
bottom = np.zeros(len(hh))
for col, lab_, cc in [("P_f", "быстрый отклик на чужие посты (часы)", "#E0A458"), ("P_s", "медленный отклик (дни)", "#7B4FB0"),
                      ("P_bg", "собственный фон канала", GREY), ("P_cb", "прямой импульс заседания", ECHO)]:
    a1.bar(hh.index, hh[col], bottom=bottom, color=cc, width=0.85, label=lab_)
    bottom += hh[col].values
a1.axvline(13.5, color=DARK, lw=0.7, ls="--"); a1.text(16.2, bottom.max() * 0.92, "13:30 — решение:\nставка 16%", fontsize=6.6)
a1.set_xlabel("час, 15 декабря 2023 года (25 самых активных каналов)"); a1.set_ylabel("постов с посылами")
a1.legend(frameon=False, fontsize=6.3, loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=2)
a1.set_title("как модель раскладывает реальный день", fontsize=8, loc="left", color=GREY)
a2.scatter(chm.ранг_сети, chm.ранг_модели, s=18, color=GREY, zorder=2)
for _, r in chm.iterrows():
    if r.ранг_модели <= 5 or r.ранг_сети <= 5:
        hl = r.ранг_модели <= 5
        a2.text(r.ранг_сети - 0.6, r.ранг_модели, r.канал.replace(". Новости. Главное", "").replace(" - Финансы", "").replace("Комсомольская правда: KP.RU", "КП"),
                fontsize=6.2, color=COUNTER if hl else ECHO, va="center")
a2.plot([1, 25], [1, 25], color=LIGHT, lw=0.8, ls="--")
a2.invert_xaxis(); a2.invert_yaxis()
a2.set_xlabel("ранг как источник пересылок и копий"); a2.set_ylabel("ранг «влияния» по модели")
a2.set_title("кого считает источником модель и кого — сеть", fontsize=8, loc="left", color=GREY)
fig.suptitle("Модель по таймингам видит синхронный хор вокруг события, реальная сеть — кто у кого берёт текст",
             x=0.0, ha="left", fontsize=9.5, fontweight="bold", color=DARK, y=1.03)
save_fig(fig, "рис07_модель_и_сеть", reg, "оценка модели; сверка — корреляция")

# ================================================================ Рисунок 8. Связь с ожиданиями
mp_ = pd.read_csv(TAB / "07_monthly_panel.csv").set_index("month")
D = mp_.diff().dropna().drop("2023-07")  # первая разность исключена (окно июня неполное)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(WIDTH, 6.8 * CM), gridspec_kw={"width_ratios": [1, 1.05], "wspace": 1.05})
a1.axhline(0, color=LIGHT, lw=0.8); a1.axvline(0, color=LIGHT, lw=0.8)
a1.scatter(100 * D.контр_посты_все, D.exp, color=COUNTER, s=22, zorder=3)
for m in ["2023-12", "2024-01"]:
    a1.text(100 * D.loc[m, "контр_посты_все"] + 0.3, D.loc[m, "exp"], pd.Period(m).strftime("%m.%Y"), fontsize=6.3, color=GREY, va="center")
a1.set_xlabel("изменение доли контрнарратива, п.п.\n(30 дней до опроса)"); a1.set_ylabel("изменение медианы ожиданий, п.п.")
a1.set_title("13 месячных изменений", fontsize=8, loc="left", color=GREY)
rows = [("наблюдаемая инфляция\n(тот же опрос)", "наблюдаемая"), ("ценовые ожидания\nпредприятий", "предприятия"),
        ("официальный индекс\nцен Росстата", "официальный_индекс_тот_же_месяц"), ("доля контрнарратива\nпо постам", "контрнарратив"),
        ("доля контрнарратива\nпо просмотрам", "контрнарратив_просм"), ("вменённая инфляция\n(рынок ОФЗ)", "рынок")]
regd = {}
for l in open((REG if os.environ.get("FIGURES_FROM_OUTPUTS") == "1" else DATA / "registry" / "paper") / "07_expectations_link.jsonl", encoding="utf-8"):  # repository
    import json as _j
    x = _j.loads(l); regd[x["key"]] = x["value"]
vals = [regd[f"корр_разностей_ожиданий_и_{k}"] for _, k in rows]
thr = regd["порог_значимой_корреляции_13"]
cols = ["#555" if abs(v) >= thr else LIGHT for v in vals]
cols[3] = COUNTER; cols[4] = "#E9A0A0"
a2.barh(range(len(rows))[::-1], vals, color=cols)
for i, v in enumerate(vals):
    a2.text(v + (0.03 if v >= 0 else -0.03), len(rows) - 1 - i, fmt(v, 2), va="center", ha="left" if v >= 0 else "right", fontsize=6.8)
a2.axvline(thr, color=GREY, ls="--", lw=0.7); a2.axvline(-thr, color=GREY, ls="--", lw=0.7); a2.axvline(0, color="#555", lw=0.6)
a2.text(thr + 0.03, -0.75, "граница значимости\n(13 точек)", fontsize=6.2, color=GREY, va="center"); a2.set_ylim(-1.3, len(rows) - 0.5)
a2.set_yticks(range(len(rows))[::-1]); a2.set_yticklabels([r[0] for r in rows], fontsize=6.8)
a2.set_xlim(-1, 1.05); a2.set_xlabel("корреляция с изменением ожиданий населения")
a2.set_title("с чем ходят ожидания населения", fontsize=8, loc="left", color=GREY)
fig.suptitle("Ожидания населения меняются вместе с ощущаемой инфляцией и ожиданиями бизнеса, а не с тоном каналов",
             x=0.0, ha="left", fontsize=9.5, fontweight="bold", color=DARK, y=1.03)
save_fig(fig, "рис08_связь_с_ожиданиями", reg, "корреляция; оценка с контролем")

# ================================================================ Рисунок 9. Товар-символ
eg = pd.read_csv(TAB / "08_eggs_by_month.csv")
x = pd.to_datetime(eg.month)
fig, axs = plt.subplots(3, 1, figsize=(WIDTH, 9.2 * CM), sharex=True, gridspec_kw={"hspace": 0.35})
spec = [("цена_10_яиц_руб", "цена 10 яиц, руб.\n(Росстат)", DARK), ("доля_%", "постов «против»\nс яйцами, %", COUNTER),
        ("заметили_рост_цен_на_яйца_%", "заметили рост цен\nна яйца, % (инФОМ)", "#7B4FB0")]
for ax_, (col, lab_, cc) in zip(axs, spec):
    ax_.plot(x, eg[col], color=cc, lw=1.6, marker="o", ms=3)
    ax_.set_ylabel(lab_, fontsize=7)
    i = eg[col].idxmax()
    ax_.annotate(f"{fmt(eg[col].iloc[i], 0)}", xy=(x.iloc[i], eg[col].iloc[i]), xytext=(6, -2), textcoords="offset points", fontsize=7, color=cc)
axs[0].annotate("цена растёт с конца сентября", xy=(x.iloc[4], eg.цена_10_яиц_руб.iloc[4]), xytext=(x.iloc[0], 120), fontsize=6.8,
                arrowprops=dict(arrowstyle="-", lw=0.6))
axs[1].annotate("каналы — пик в декабре", xy=(x.iloc[6], eg["доля_%"].iloc[6]), xytext=(x.iloc[8], 18), fontsize=6.8, color=COUNTER,
                arrowprops=dict(arrowstyle="-", lw=0.6, color=COUNTER))
axs[2].annotate("опрос — пик в январе", xy=(x.iloc[7], eg["заметили_рост_цен_на_яйца_%"].iloc[7]), xytext=(x.iloc[9], 70), fontsize=6.8, color="#7B4FB0",
                arrowprops=dict(arrowstyle="-", lw=0.6, color="#7B4FB0"))
axs[2].xaxis.set_major_formatter(mdates.DateFormatter("%m.%y"))
axs[0].set_title("Яйца как товар-символ: цена выросла осенью, каналы заговорили в декабре, доля заметивших пиковала в январе",
                 loc="left", fontsize=9.5, fontweight="bold", color=DARK)
save_fig(fig, "рис09_товар_символ", reg, "описательный факт")
reg.save()
