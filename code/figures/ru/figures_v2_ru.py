# Reworked Russian figures (coursework-style version). Repository copy of статья_v2_стиль_курсовой/код/рисунки_v2.py.
# Run from the repository root: python -I code/figures/ru/figures_v2_ru.py все ; output: outputs/figures/v2/.
"""Переработанные рисунки для версии статьи в стиле курсовой.

Запуск: /opt/anaconda3/bin/python3 рисунки_v2.py [схема|тон|матрицы|инфом|сеть|все]

Палитра, короткие имена посылов и загрузчики — из код/common.py статьи (та же стилистика, что у остальных рисунков).
Рисунки сохраняются в ../рисунки/ (PNG 300 dpi и PDF).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "analysis"))   # repository: common.py in code/analysis
from common import *  # noqa: F401,F403  (COL, SHORT, THEME, ECHO, COUNTER, GREY, LIGHT, DARK, TAB, MEETINGS, load_preds, mpl, CM, WIDTH, fmt)
import matplotlib.dates as mdates
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch, Polygon
from matplotlib.colors import LinearSegmentedColormap
import networkx as nx

OUT = FIG / "v2"                             # repository: outputs/figures/v2
OUT.mkdir(parents=True, exist_ok=True)
import os  # noqa: E402
TAB = TAB if os.environ.get("FIGURES_FROM_OUTPUTS") == "1" else REF_TAB   # repository: released tables by default
plt = mpl()
plt.rcParams["axes.unicode_minus"] = False
HV2 = FIG_INPUTS / "hawkes_k40"              # repository: released June 2026 estimates (40 channels)
WHAT = sys.argv[1] if len(sys.argv) > 1 else "все"


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("[рисунок]", name)


def head(ax, s, sub=None, y=1.02, dy=0.045):
    ax.text(0, y + (dy if sub else 0), s, transform=ax.transAxes, fontsize=9.5, fontweight="bold", color=DARK, va="bottom")
    if sub:
        ax.text(0, y, sub, transform=ax.transAxes, fontsize=7.2, color=GREY, va="bottom")


# ====================================================================== 1. Схема: как корпус превращается в данные
if WHAT in ("схема", "все"):
    fig, ax = plt.subplots(figsize=(WIDTH, 14.2 * CM))
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")

    def box(x, y, w, h, text, fc="#F4F6F8", ec="#9AA3AE", fs=6.6, bold=False, color=DARK, lw=0.8, align="center"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.0", fc=fc, ec=ec, lw=lw, zorder=2))
        if align == "center":
            ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color,
                    fontweight="bold" if bold else "normal", zorder=3, linespacing=1.25)
        else:
            ax.text(x + 1.2, y + h / 2, text, ha="left", va="center", fontsize=fs, color=color,
                    fontweight="bold" if bold else "normal", zorder=3, linespacing=1.25)

    def arrow(x1, y1, x2, y2, text=None, color="#555", dx=0, dy=1.2, fs=5.8, rad=0.0, ls="-"):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=7, color=color, lw=0.8,
                                     connectionstyle=f"arc3,rad={rad}", linestyle=ls, zorder=1))
        if text:
            ax.text((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, text, ha="center", va="bottom", fontsize=fs, color=GREY, zorder=3)

    ax.text(0, 100, "Как корпус превращается в данные:\nтри слоя меток, откуда взялся эталон и что считается на выходе",
            fontsize=9.5, fontweight="bold", color=DARK, va="top", linespacing=1.15)
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
    # --- верхняя лента: конвейер по корпусу
    Y1, H1 = 76, 14
    box(0, Y1, 15, H1, "Корпус\n936 208 постов\n95 каналов\n1.06.2023 –\n31.08.2024", fc="white", fs=6.2, bold=False)
    arrow(15.3, Y1 + H1 / 2, 19.7, Y1 + H1 / 2)
    box(20, Y1, 20, H1, "Слой 1. Дешёвый фильтр\nрубрики Полехиной–Гусевой\n(SVM, CatBoost) ИЛИ\n«экономическая новость»\n(Евстигнеева–Карпов)", fs=6.0)
    arrow(40.3, Y1 + H1 / 2, 47.7, Y1 + H1 / 2)
    ax.text(44, Y1 + H1 / 2 + 1.0, "279 134\nпоста\n(29,8%)", ha="center", va="bottom", fontsize=5.4, color=DARK, linespacing=1.1)
    box(48, Y1, 20, H1, "Слой 2. Модель посылов\nruBERT, многометочная:\nкакие из пяти посылов\nзадевает пост\n(пороги 0,80–0,95)", fs=6.0)
    arrow(68.3, Y1 + H1 / 2, 75.7, Y1 + H1 / 2)
    ax.text(72, Y1 + H1 / 2 + 1.0, "32 573\nпоста\n(3,5%)", ha="center", va="bottom", fontsize=5.4, color=DARK, linespacing=1.1)
    box(76, Y1, 24, H1, "Слой 3. Модель\nнаправления: ruBERT,\nбинарная, пара «пост ×\nпосыл» → к посылу «+»\nили против «−»", fs=6.0)
    ax.text(30, Y1 - 1.2, "фильтр сохраняет 96,8% релевантных постов эталона", ha="center", va="top", fontsize=5.6, color=GREY)
    ax.text(88, Y1 - 1.2, "итог: 36 933 пары «пост × посыл»;\nнейтрального класса нет", ha="center", va="top", fontsize=5.8, color=DARK, fontweight="bold", linespacing=1.1)

    # --- средняя лента: откуда эталон и обучение
    Y2, H2 = 48, 17
    ax.text(0, Y2 + H2 + 3.2, "Откуда взялись посылы и эталон для обучения моделей", fontsize=7.2, color=DARK, fontweight="bold", va="bottom")
    box(0, Y2, 23, H2, "Материалы 11 заседаний\nпо ставке: пресс-релиз,\nзаявление председателя,\nответы на вопросы →\nязыковая модель выделяет\nтезисы → пять посылов\n(зафиксированы по 15.12.2023)", fs=5.9)
    arrow(23.3, Y2 + H2 / 2, 27.7, Y2 + H2 / 2)
    box(28, Y2, 24, H2, "Разметка срезов постов\nязыковыми моделями по кодбуку:\nрелевантность каждому посылу\n(«сдвинется ли представление\nчитателя») и направление;\nревизия размытых посылов:\nставка 2 032 → 1 219,\nпричины инфляции 2 701 → 648", fs=5.7)
    arrow(52.3, Y2 + H2 / 2, 56.7, Y2 + H2 / 2)
    box(57, Y2, 20, H2, "Эталон\n5 257 постов,\n3 433 с посылом;\nобучающий корпус\n66 180 строк: 28 051\nразмеченная + слабые\nнегативы с меньшим\nвесом", fs=5.8)
    arrow(77.3, Y2 + H2 / 2, 81.7, Y2 + H2 / 2)
    box(82, Y2, 18, H2, "Проверка человеком\n250 постов —\nрелевантность;\n2 × 100 пар —\nнаправление:\nсогласие 78%\nс эталоном,\n82% с моделью", fs=5.8)
    # стрелки от эталона к моделям слоёв 2 и 3
    arrow(64, Y2 + H2 + 0.3, 58, Y1 - 0.4, color="#777", rad=0.0)
    arrow(71, Y2 + H2 + 0.3, 86, Y1 - 4.2, color="#777", rad=0.0)
    ax.text(66.5, Y1 - 4.0, "обучение\nмоделей", ha="center", va="center", fontsize=5.4, color=GREY, linespacing=1.1)
    ax.text(50, Y2 - 1.4, "качество на тесте (согласие с эталоном): посылы о ставке и ипотеке F1 0,84 и 0,85; о цели 4%, сбережениях и причинах\nинфляции 0,49–0,56; направление — точность 0,76",
            ha="center", va="top", fontsize=5.6, color=GREY, linespacing=1.2)

    # --- нижняя лента: условный пример и определения мер
    Y3, H3 = 14, 22
    ax.text(0, Y3 + H3 + 3.2, "Что считается на выходе: условный пост и две его пары", fontsize=7.2, color=DARK, fontweight="bold", va="bottom")
    box(0, Y3, 22, H3, "Условный пост канала\n\n«ЦБ сохранил ставку 16%:\nснижения до конца года\nне будет. А яйца дорожают\nиз-за санкций»", fc="white", fs=6.1)
    arrow(22.3, Y3 + H3 / 2, 29.7, Y3 + H3 / 2)
    ax.text(26, Y3 + H3 / 2 + 0.9, "модель\nпосылов", ha="center", va="bottom", fontsize=5.4, color=GREY, linespacing=1.1)
    box(30, Y3 + 13, 23, 8, "посыл\n«ставка надолго»", fc="white", ec=COL["t1"], color=COL["t1"], bold=True, fs=6.4)
    box(30, Y3 + 1, 23, 8, "посыл\n«инфляция от спроса»", fc="white", ec=COL["t4"], color=COL["t4"], bold=True, fs=6.4)
    for yy in (Y3 + 17, Y3 + 5):
        arrow(53.3, yy, 60.7, yy)
        ax.text(57, yy + 0.9, "модель\nнаправления", ha="center", va="bottom", fontsize=5.4, color=GREY, linespacing=1.1)
    box(61, Y3 + 13, 39, 8, "«+» к посылу: ставку не снизят быстро →\nпара считается ЭХОМ регулятора", fc="#E8F0FA", ec=ECHO, color=ECHO, fs=6.3)
    box(61, Y3 + 1, 39, 8, "«−» против посыла: цены растут из-за\nвнешних причин → КОНТРНАРРАТИВ", fc="#FBEAEA", ec=COUNTER, color=COUNTER, fs=6.3)
    ax.text(0, 9.5, "Эхо по посылу — доля его пар «к посылу»; контрнарратив — доля пар «против». Те же доли, взвешенные просмотрами, показывают, что видела аудитория.\n"
            "Один пост может задевать несколько посылов, и направление определяется для каждой пары отдельно; знак — рамка пересказа, а не намерение автора.",
            fontsize=6.3, color="#333", va="top", linespacing=1.35)
    save(fig, "рис01_схема_данных_v2")

# ====================================================================== 2. Чистый тон по пяти посылам во времени
if WHAT in ("тон", "все"):
    cols = [f"pred_{t}" for t in TKEYS] + [f"{t}_direction_pred" for t in TKEYS]
    p = load_preds(cols)
    p = p[p.month.isin(MONTHS)]
    p["day"] = p.dt.dt.tz_localize(None).dt.floor("D")
    days = pd.date_range("2023-06-01", "2024-08-31", freq="D")
    tone = {}
    for t in TKEYS:
        s = p[p[f"pred_{t}"] == 1]
        plus = s.groupby("day").apply(lambda g: (g[f"{t}_direction_pred"] == "+").sum()).reindex(days, fill_value=0)
        n = s.groupby("day").size().reindex(days, fill_value=0)
        w = 21
        tone[t] = ((2 * plus - n).rolling(w, center=True, min_periods=7).sum() / n.rolling(w, center=True, min_periods=7).sum())
    tone = pd.DataFrame(tone)
    tone.to_csv(OUT / "fig03_net_tone_data.csv")
    fig, ax = plt.subplots(figsize=(WIDTH, 8.2 * CM))
    for d, _, kind in MEETINGS:
        ax.axvline(pd.Timestamp(d), color="#D0D4DA", lw=0.7, zorder=0)
    ax.axhline(0, color="#777", lw=0.7, zorder=1)
    ends = {}
    for t in TKEYS:
        lw = 2.0 if t == "t4" else 1.3
        ax.plot(tone.index, tone[t], color=COL[t], lw=lw, zorder=3 if t == "t4" else 2)
        ends[t] = tone[t].dropna().iloc[-1]
    # прямые подписи у правого края, разведённые по вертикали
    ys = sorted(ends.items(), key=lambda kv: kv[1])
    for i in range(1, len(ys)):
        if ys[i][1] - ys[i - 1][1] < 0.11:
            ys[i] = (ys[i][0], ys[i - 1][1] + 0.11)
    for t, yv in ys:
        ax.text(tone.index[-1] + pd.Timedelta(days=4), yv, SHORT[t], color=COL[t], fontsize=7.2, va="center",
                fontweight="bold" if t == "t4" else "normal")
    ax.set_ylim(-1, 1); ax.set_xlim(tone.index[0], tone.index[-1] + pd.Timedelta(days=100))
    ax.set_yticks([-1, -0.5, 0, 0.5, 1]); ax.set_yticklabels(["−1", "−0,5", "0", "+0,5", "+1"])
    ax.set_ylabel("чистый тон: доля пар «к посылу» минус доля «против»")
    ticks = [pd.Timestamp(f"{y}-{m:02d}-01") for y, m in [(2023, 7), (2023, 9), (2023, 11), (2024, 1), (2024, 3), (2024, 5), (2024, 7)]]
    ax.set_xticks(ticks); ax.set_xticklabels([t.strftime("%m.%y") for t in ticks])
    ax.text(pd.Timestamp("2023-06-03"), 0.95, "выше нуля — чаще в рамке регулятора", fontsize=6.4, color=GREY, va="top")
    ax.text(pd.Timestamp("2023-06-03"), -0.95, "ниже нуля — чаще в иной рамке", fontsize=6.4, color=GREY, va="bottom")
    ax.text(pd.Timestamp("2023-12-17"), 0.86, "заседания\nпо ставке", fontsize=5.8, color="#9AA0A8", va="top", ha="left", linespacing=1.1)
    head(ax, "Направление пересказа — устойчивое свойство посыла, а не шум разметки",
         "скользящее окно 21 день по всем парам «пост × посыл»; вертикальные линии — решения по ставке", y=1.02, dy=0.07)
    fig.subplots_adjust(left=0.085, right=0.985, bottom=0.1, top=0.88)
    save(fig, "рис03_чистый_тон_v2")

# ====================================================================== 3. Матрицы влияния 40 каналов
if WHAT in ("матрицы", "все"):
    import glob
    cand = list(HV2.rglob("h2_rank_all_k40_2comp.csv"))
    if not cand:
        raise FileNotFoundError(HV2)
    rk_path = cand[0]
    rk = pd.read_csv(rk_path)
    AF = np.load(rk_path.parent / "h2_alpha_fast_all_k40_2comp.npy"); AS = np.load(rk_path.parent / "h2_alpha_slow_all_k40_2comp.npy")
    chans = sorted(rk["channel"].tolist())           # порядок матрицы — отсортированные имена (как в оценке)
    out_total = AF.sum(0) + AS.sum(0)
    order = np.argsort(-out_total)
    names = [chans[i] for i in order]
    SH = {"Комсомольская правда: KP.RU": "КП", "РБК. Новости. Главное": "РБК", "Банки, деньги, два офшора": "Банки, деньги, два офшора",
          "Баррель черной икры": "Баррель черной икры", "Альфа-Инвестиции": "Альфа-Инвестиции", "Труба под Неглинной": "Труба под Неглинной",
          "Кролик с Неглинной": "Кролик с Неглинной", "Сам ты инвестор!": "Сам ты инвестор!", "Банкофф - Финансы": "Банкофф",
          "Кабинет инвестора": "Кабинет инвестора", "Новости сегодня": "Новости сегодня", "Китайская угроза": "Китайская угроза",
          "СберИнвестиции": "СберИнвестиции", "Forbes Russia": "Forbes", "Кубышка | Евгений Марченко": "Кубышка",
          "IF Bonds — Облигации РФ": "IF Bonds", "DELYAGIN's special": "Делягин", "Spydell_finance": "Spydell", "channel_1271343429": "channel_1271343429",
          "ВТБ Моя Аналитика": "ВТБ Аналитика", "channel_1378437077": "channel_1378437077*", "Экономика на пальцах": "Экономика на пальцах",
          "Русский Демиург": "Русский Демиург", "investify! Финансы": "investify!", "InvestFuture": "InvestFuture"}
    sn = [SH.get(n, n) for n in names]
    AFo = AF[np.ix_(order, order)]; ASo = AS[np.ix_(order, order)]
    np.fill_diagonal(AFo, np.nan); np.fill_diagonal(ASo, np.nan)   # диагональ (самовлияние) не показываем
    vmax = np.nanquantile(AFo, 0.995)
    cmap = LinearSegmentedColormap.from_list("seq", ["#FFFFFF", "#C9D9EE", "#6E9BD1", "#2B6CB0", "#0F2F5C"])
    cmap.set_bad("#F2F2F2")
    fig = plt.figure(figsize=(WIDTH, 11.2 * CM))
    gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 0.045], wspace=0.06, left=0.135, right=0.94, top=0.745, bottom=0.2)
    axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])]
    cax = fig.add_subplot(gs[0, 2])
    for ax, M, ttl in [(axes[0], AFo, "быстрое ядро, полузатухание 2 часа:\nоколо 90% интенсивности"),
                       (axes[1], ASo, "медленное ядро, полузатухание 5 суток:\nоколо 4% интенсивности")]:
        im = ax.imshow(M, cmap=cmap, vmin=0, vmax=vmax, aspect="equal", interpolation="nearest")
        ax.set_title(ttl, fontsize=7.0, loc="left", color=GREY, pad=5, linespacing=1.15)
        ax.set_xticks(range(len(sn))); ax.set_xticklabels(sn, rotation=90, fontsize=4.5)
        ax.set_yticks(range(len(sn)))
        ax.tick_params(length=1.5, width=0.4, pad=1.2)
        for sp in ax.spines.values():
            sp.set_visible(True); sp.set_linewidth(0.4); sp.set_edgecolor("#999")
        ax.set_xlabel("источник: чей пост", fontsize=6.8)
    axes[0].set_yticklabels(sn, fontsize=4.5); axes[1].set_yticklabels([])
    axes[0].set_ylabel("приёмник: чьи посты следуют", fontsize=6.8)
    cb = fig.colorbar(im, cax=cax)
    cb.set_label("постов приёмника на один пост источника", fontsize=6.2); cb.ax.tick_params(labelsize=5.8)
    # пояснение в пустой части медленной матрицы
    axes[1].text(16.5, 2.0, "как читать: яркий столбец\nв быстром ядре — канал,\nза которым тянутся многие\n(MarketTwits, Сигналы РЦБ);\nяркая строка — канал,\nдогоняющий ленту (Банкста,\nКролик с Неглинной).\nВ медленном ядре заметны\nлишь единичные ячейки.",
                 fontsize=5.3, color=DARK, va="top", ha="left", linespacing=1.25,
                 bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#C8CDD4", lw=0.5))
    fig.text(0.0, 0.995, "Внутри часов каналы вспыхивают вместе, а передачи темы за дни почти нет:\nбыстрое ядро плотное, медленное почти пустое",
             fontsize=9.5, fontweight="bold", color=DARK, va="top", linespacing=1.15)
    fig.text(0.0, 0.915, "40 самых активных каналов, упорядочены по исходящему влиянию; ячейка (строка a, столбец b) — сколько постов канала a\nв среднем порождает один пост канала b; диагональ не показана; одна шкала на обе матрицы.\n* издание внесено в реестр иностранных агентов, организация признана нежелательной на территории РФ",
             fontsize=6.2, color=GREY, va="top", linespacing=1.2)
    save(fig, "рис08_матрицы_влияния_v2")

# ====================================================================== 4. Инфляционные ожидания: три поворота
if WHAT in ("инфом", "все"):
    mp_ = pd.read_csv(TAB / "07_monthly_panel.csv")
    x = pd.to_datetime(mp_.month) + pd.Timedelta(days=14)
    fig, ax = plt.subplots(figsize=(WIDTH, 8.4 * CM))
    # фазы
    i_peak = int(mp_.exp.idxmax()); i_low = int(mp_.exp[i_peak:].idxmin())
    phases = [(0, i_peak, "рост", f"+{fmt(mp_.exp[i_peak] - mp_.exp[0], 1)} п.п.", "#FBEAEA"),
              (i_peak, i_low, "спад", f"−{fmt(mp_.exp[i_peak] - mp_.exp[i_low], 1)} п.п.", "#E8F0FA"),
              (i_low, len(mp_) - 1, "рост", f"+{fmt(mp_.exp.iloc[-1] - mp_.exp[i_low], 1)} п.п.", "#FBEAEA")]
    for a, b, lab, d, c in phases:
        ax.axvspan(x[a], x[b], color=c, alpha=0.55, zorder=0, lw=0)
        ax.text(x[a] + (x[b] - x[a]) / 2, 9.62, f"{lab} {d}", ha="center", va="bottom", fontsize=6.8, color="#555")
    # заседания
    for d, rate, kind in MEETINGS:
        dd = pd.Timestamp(d)
        ax.axvline(dd, color="#C8CDD4", lw=0.7, zorder=1)
        ax.text(dd, 18.2, f"{fmt(rate, 1).rstrip('0').rstrip(',')}" if rate != int(rate) else f"{int(rate)}", ha="center", va="bottom", fontsize=5.8,
                color="#555", rotation=0)
    ax.text(pd.Timestamp("2024-08-06"), 18.2, "— ключевая ставка\nпосле решения, %", ha="left", va="bottom", fontsize=5.8, color="#555", linespacing=1.1)
    ax.set_yticks([10, 11, 12, 13, 14, 15, 16, 17])
    ax.plot(x, mp_.obs, color=GREY, lw=1.4, marker="s", ms=3, zorder=3)
    ax.plot(x, mp_.exp, color="#7B4FB0", lw=2.0, marker="o", ms=3.8, zorder=4)
    ax.text(x.iloc[-1] + pd.Timedelta(days=6), mp_.exp.iloc[-1] - 0.25, "ожидаемая инфляция\nна год вперёд, медиана", color="#7B4FB0", fontsize=6.8, va="center")
    ax.text(x.iloc[-1] + pd.Timedelta(days=6), mp_.obs.iloc[-1], "наблюдаемая инфляция\nза прошедший год, медиана", color=GREY, fontsize=6.8, va="center")
    ax.annotate(f"пик {fmt(mp_.exp[i_peak], 1)}%, декабрь 2023", xy=(x[i_peak], mp_.exp[i_peak]), xytext=(x[i_peak] - pd.Timedelta(days=110), mp_.exp[i_peak] + 0.9),
                fontsize=6.8, color="#7B4FB0", arrowprops=dict(arrowstyle="-", lw=0.6, color="#7B4FB0"))
    ax.annotate(f"дно {fmt(mp_.exp[i_low], 1)}%, апрель 2024", xy=(x[i_low], mp_.exp[i_low]), xytext=(x[i_low] + pd.Timedelta(days=22), mp_.exp[i_low] - 0.55),
                fontsize=6.8, color="#7B4FB0", va="center", arrowprops=dict(arrowstyle="-", lw=0.6, color="#7B4FB0"))
    ax.annotate(f"{fmt(mp_.exp[0], 1)}%", xy=(x[0], mp_.exp[0]), xytext=(-2, -9), textcoords="offset points", fontsize=6.4, color="#7B4FB0", ha="center")
    ax.annotate(f"{fmt(mp_.exp.iloc[-1], 1)}%", xy=(x.iloc[-1], mp_.exp.iloc[-1]), xytext=(-6, 7), textcoords="offset points", fontsize=6.4, color="#7B4FB0", ha="center")
    ax.set_ylim(9.5, 19.0); ax.set_xlim(pd.Timestamp("2023-05-25"), pd.Timestamp("2024-11-05"))
    xt = [pd.Timestamp(f"{y}-{m:02d}-01") for y, m in [(2023, 7), (2023, 9), (2023, 11), (2024, 1), (2024, 3), (2024, 5), (2024, 7)]]
    ax.set_xticks(xt); ax.set_xticklabels([t.strftime("%m.%y") for t in xt])
    ax.set_ylabel("% в год")
    head(ax, "Ожидания населения прошли три поворота и шли почти параллельно наблюдаемой инфляции",
         "месячные опросы инФОМ, пятнадцать волн; закрашены фазы ряда ожиданий; вертикальные линии — решения по ставке", y=1.03, dy=0.065)
    fig.subplots_adjust(left=0.07, right=0.985, bottom=0.1, top=0.87)
    save(fig, "рис10_инфом_три_поворота_v2")

# ====================================================================== 5. Сеть пересылок и копий — на страницу
if WHAT in ("сеть", "все"):
    nodes = pd.read_csv(TAB / "05_nodes.csv").set_index("channel_id")
    fe = pd.read_csv(TAB / "05_forwards_edges_panel.csv"); fe = fe[fe.n >= 2]
    ce = pd.read_csv(TAB / "05_copies_edges_panel.csv"); ce = ce[ce.n >= 10]
    subs_name = {1059815658: "Лентач (lentachold)", 1060302681: "Лентач (oldlentach)"}
    FA = {"channel_1036240821": "channel_1036240821*", "channel_1001497499": "channel_1001497499*", "channel_1378437077": "channel_1378437077*"}
    SHN = {"Комсомольская правда: KP.RU": "КП (kp.ru)", "РБК. Новости. Главное": "РБК", "Банкофф - Финансы": "Банкофф",
           "Политджойстик / Politjoystic ™": "Политджойстик", "DELYAGIN's special": "Делягин", "Кубышка | Евгений Марченко": "Кубышка",
           "IF Bonds — Облигации РФ": "IF Bonds", "V Z - ВЗГЛЯД.РУ": "Взгляд", "channel_1399268912": "channel_1399268912",
           "RationalAnswer | Павел Комаровский": "RationalAnswer", "DeCenter — блокчейн, биткоин, инвестиции": "DeCenter",
           "Coin Post – Деньги, инвестиции, биткоин": "Coin Post", "Анастасия Тарасова Nastya_Docs": "Анастасия Тарасова",
           "Профита нет. А если найду?": "Профита нет", "🏡 Уютный Трейд | Инвестиции": "Уютный Трейд", "Инвест ревью | Финансы": "Инвест ревью",
           "investify! Финансы": "investify!", "Аргументы и Факты — АиФ.ru": "АиФ", "Москва - новостная": "Москва новостная",
           "Солодовников. Кратко": "Солодовников", "Осташко! Важное": "Осташко", "Банки, деньги, два офшора": "Банки, деньги,\nдва офшора",
           "Баррель черной икры": "Баррель\nчерной икры", "Труба под Неглинной": "Труба под\nНеглинной", "Кролик с Неглинной": "Кролик с\nНеглинной",
           "Экономика на пальцах": "Экономика\nна пальцах", "Кремлёвский мамковед": "Кремлёвский\nмамковед", "Китайская угроза": "Китайская\nугроза",
           "Сам ты инвестор!": "Сам ты\nинвестор!", "Альфа-Инвестиции": "Альфа-\nИнвестиции", "ВТБ Моя Аналитика": "ВТБ Моя\nАналитика",
           "Вечерний Телеграмъ": "Вечерний\nТелеграмъ", "Тайная канцелярия": "Тайная\nканцелярия", "Радио Sputnik": "Радио\nSputnik",
           "Новости сегодня": "Новости\nсегодня", "Русский Демиург": "Русский\nДемиург", "Елена Панина": "Елена\nПанина",
           "Образ будущего": "Образ\nбудущего", "Чёрный Лебедь": "Чёрный\nЛебедь", "Кабинет инвестора": "Кабинет\nинвестора",
           "Мысли-НеМысли": "Мысли-\nНеМысли", "Санкции в РФ": "Санкции\nв РФ", "Банк России": "Банк\nРоссии", "channel_1271343429": "Ateo\nBreaking",
           "Forbes Russia": "Forbes", "Объясняем.рф": "Объясняем.рф", "Сигналы РЦБ": "Сигналы\nРЦБ", "Топ Бизнес": "Топ\nБизнес",
           "Компромат Групп": "Компромат\nГрупп", "Сергей Миронов": "Сергей\nМиронов", "Spydell_finance": "Spydell", "Готов": "Готов"}

    def label(cid):
        nm = nodes.loc[cid, "канал"]
        if cid in subs_name:
            return subs_name[cid].replace(" (", "\n(")
        nm = FA.get(nm, nm)
        return SHN.get(nm, nm)

    G = nx.DiGraph()
    for s_, d_, n in fe[["src", "channel_id", "n"]].itertuples(index=False):
        if s_ in nodes.index and d_ in nodes.index:
            G.add_edge(s_, d_, f=n, c=0)
    for s_, d_, n in ce[["src_id", "dst_id", "n"]].itertuples(index=False):
        if s_ in nodes.index and d_ in nodes.index:
            if G.has_edge(s_, d_):
                G[s_][d_]["c"] = n
            else:
                G.add_edge(s_, d_, f=0, c=n)
    U = nx.Graph()
    for u, v, d in G.edges(data=True):
        w = np.log1p(d["f"]) + 0.6 * np.log1p(d["c"])
        if U.has_edge(u, v):
            U[u][v]["w"] += w
        else:
            U.add_edge(u, v, w=w)
    print("узлов", U.number_of_nodes(), "рёбер (ненаправленных)", U.number_of_edges(), "направленных", G.number_of_edges())

    # группы для контуров-«сеток»
    CC = {"банки, брокеры и РБК": "#4A5A78", "сетка взаимных копий": "#B0753A", "агентства и СМИ": "#8A8F98", "политические": "#B5485D",
          "прочие финансовые и крипто": "#A9B0BA", "Банк России": "#2B6CB0"}
    name2id = {nodes.loc[i, "канал"]: i for i in nodes.index}
    PANINA = ["Елена Панина", "Русский Демиург", "РУССТРАТ", "Политджойстик / Politjoystic ™", "Образ будущего", "Чёрный Лебедь", "Тайная канцелярия"]
    RBC = ["РБК. Новости. Главное", "Сам ты инвестор!", "РБК Крипто"]
    IF = ["InvestFuture", "IF Stocks", "IF Bonds — Облигации РФ"]
    INDEP = ["channel_1036240821", "channel_1378437077", "channel_1001497499", "Санкции в РФ", "channel_1583655041"]
    FINNET = [nodes.loc[i, "канал"] for i in nodes.index if nodes.loc[i, "контур"] == "сетка взаимных копий" and nodes.loc[i, "канал"] != "Санкции в РФ"]
    AGG = ["channel_1271343429", "РИА Новости", "ТАСС", "Коммерсантъ", "RT на русском", "Осташко! Важное", "Readovka", "Комсомольская правда: KP.RU", "V Z - ВЗГЛЯД.РУ", "BFM", "Радио Sputnik"]
    BANKS = ["СберИнвестиции", "ВТБ Моя Аналитика", "Альфа-Инвестиции", "Альфа-Банк", "Газпромбанк", "Банк России"]
    groups = {"сетка Паниной: политические каналы,\nсвязанные пересылками": (PANINA, "#B5485D"),
              "финансовая сетка взаимных копий": (FINNET, "#B0753A"),
              "холдинг РБК": (RBC, "#4A5A78"), "InvestFuture": (IF, "#4A5A78"),
              "независимые СМИ вне РФ\nи их переписчик": (INDEP, "#5B6B8A"),
              "агентства и агрегаторы:\nкопии в минуты": (AGG, "#8A8F98"),
              "банки, брокеры\nи сам регулятор": (BANKS, "#2B6CB0")}
    gid = {}
    for g, (members, _) in groups.items():
        for m in members:
            if m in name2id and name2id[m] in U:
                gid[name2id[m]] = g
    # --- раскладка по областям: каждая сетка получает свой участок страницы, внутри него узлы раскладываются по своим связям
    W_, H_ = 16.0, 19.6
    regions = {  # имя группы -> (cx, cy, rx, ry)
        "агентства и агрегаторы:\nкопии в минуты": (4.5, 14.6, 3.4, 2.5),
        "независимые СМИ вне РФ\nи их переписчик": (13.2, 17.2, 2.1, 1.5),
        "финансовая сетка взаимных копий": (8.6, 9.9, 3.3, 2.8),
        "холдинг РБК": (13.6, 12.9, 1.5, 1.1),
        "банки, брокеры\nи сам регулятор": (13.7, 8.7, 1.7, 1.7),
        "InvestFuture": (13.7, 4.2, 1.3, 1.2),
        "сетка Паниной: политические каналы,\nсвязанные пересылками": (3.4, 6.9, 2.5, 2.1),
        "_агентства и СМИ": (9.6, 17.0, 3.0, 1.4),
        "_политические": (3.7, 2.6, 3.1, 1.4),
        "_прочие финансовые и крипто": (9.4, 3.7, 3.5, 1.9),
        "_банки, брокеры и РБК": (13.7, 8.7, 1.7, 1.7),
        "_сетка взаимных копий": (8.6, 9.9, 3.3, 2.8),
        "_Банк России": (13.7, 8.7, 1.7, 1.7),
    }
    region_of = {}
    for n in U:
        g = gid.get(n)
        region_of[n] = g if g else "_" + nodes.loc[n, "контур"]
    rng = np.random.default_rng(11)
    P = {}
    for reg, (cx, cy, rx, ry) in regions.items():
        members = [n for n in U if region_of[n] == reg]
        if not members:
            continue
        sub = U.subgraph(members).copy()
        if len(members) == 1:
            P[members[0]] = np.array([cx, cy]); continue
        p0 = nx.spring_layout(sub, weight="w", k=0.9, iterations=300, seed=11)
        xs = np.array([p0[n][0] for n in members]); ys = np.array([p0[n][1] for n in members])
        xs = (xs - xs.mean()); ys = (ys - ys.mean())
        sx = max(abs(xs).max(), 1e-6); sy = max(abs(ys).max(), 1e-6)
        for n, xv, yv in zip(members, xs, ys):
            P[n] = np.array([cx + xv / sx * rx * 0.72, cy + yv / sy * ry * 0.72])
    ns = list(U)
    pairs = nodes["пар"].reindex(ns).fillna(0)
    R = {n: 0.21 + 0.47 * np.sqrt(pairs[n] / pairs.max()) for n in ns}

    def lab_inside(n):
        lab = label(n); longest = max(len(s) for s in lab.split("\n"))
        return R[n] > 0.52 and longest <= 10 and lab.count("\n") <= 1

    # разведение перекрытий; у узлов с подписью снаружи — запас снизу под подпись; узлы держатся у центра своей области
    for it in range(900):
        moved = False
        for i in range(len(ns)):
            for j in range(i + 1, len(ns)):
                a, b = ns[i], ns[j]
                d = P[b] - P[a]; dist = np.linalg.norm(d)
                extra = 0.40 + (0.0 if lab_inside(a) else 0.2) + (0.0 if lab_inside(b) else 0.2)
                need = R[a] + R[b] + extra
                if dist < need:
                    moved = True
                    if dist < 1e-6:
                        d = rng.normal(0, 1, 2); dist = np.linalg.norm(d)
                    push = (need - dist) / 2 * d / dist
                    P[a] -= push; P[b] += push
        for n in ns:
            cx, cy, rx, ry = regions[region_of[n]]
            # мягкое притяжение к области: если вылетел за эллипс, подтянуть
            dx, dy = (P[n][0] - cx) / (rx + 0.4), (P[n][1] - cy) / (ry + 0.4)
            e = dx * dx + dy * dy
            if e > 1:
                P[n] = np.array([cx + dx / np.sqrt(e) * (rx + 0.4) * 0.98, cy + dy / np.sqrt(e) * (ry + 0.4) * 0.98])
                moved = True
            P[n][0] = min(max(P[n][0], 0.95), W_ - 0.95); P[n][1] = min(max(P[n][1], 1.0), H_ - 0.9)
        if not moved:
            break

    def lab_box(n):
        lab = label(n); longest = max(len(s) for s in lab.split("\n")); nl = lab.count("\n") + 1
        return 0.128 * longest, 0.31 * nl

    # второй проход: подписи под кружками не должны наезжать друг на друга и на чужие кружки
    for it in range(600):
        moved = False
        for i in range(len(ns)):
            for j in range(i + 1, len(ns)):
                a, b = ns[i], ns[j]
                if lab_inside(a) and lab_inside(b):
                    continue
                wa, ha = (0, 0) if lab_inside(a) else lab_box(a)
                wb, hb = (0, 0) if lab_inside(b) else lab_box(b)
                # прямоугольник «кружок + подпись» каждого узла
                ya0, ya1 = P[a][1] - R[a] - 0.05 - ha, P[a][1] + R[a]
                yb0, yb1 = P[b][1] - R[b] - 0.05 - hb, P[b][1] + R[b]
                xa0, xa1 = P[a][0] - max(R[a], wa / 2), P[a][0] + max(R[a], wa / 2)
                xb0, xb1 = P[b][0] - max(R[b], wb / 2), P[b][0] + max(R[b], wb / 2)
                ox = min(xa1, xb1) - max(xa0, xb0) + 0.22; oy = min(ya1, yb1) - max(ya0, yb0) + 0.12
                if ox > 0 and oy > 0:
                    moved = True
                    if ox < oy:
                        sgn = 1 if P[b][0] >= P[a][0] else -1
                        P[a][0] -= sgn * ox / 2; P[b][0] += sgn * ox / 2
                    else:
                        sgn = 1 if P[b][1] >= P[a][1] else -1
                        P[a][1] -= sgn * oy / 2; P[b][1] += sgn * oy / 2
        for n in ns:
            P[n][0] = min(max(P[n][0], 0.95), W_ - 0.95); P[n][1] = min(max(P[n][1], 1.0), H_ - 0.9)
        if not moved:
            break
    LABRECT = {n: (P[n][0], P[n][1] - R[n] - 0.05 - lab_box(n)[1] / 2, lab_box(n)[0], lab_box(n)[1]) for n in ns if not lab_inside(n)}
    for i in range(len(ns)):
        for j in range(i + 1, len(ns)):
            a, b = ns[i], ns[j]
            if a in LABRECT and b in LABRECT:
                xa, ya, wa, ha = LABRECT[a]; xb, yb, wb, hb = LABRECT[b]
                if abs(xa - xb) < (wa + wb) / 2 and abs(ya - yb) < (ha + hb) / 2:
                    print("пересечение подписей:", label(a).replace("\n", " "), "|", label(b).replace("\n", " "), round(abs(xa - xb), 2), round((wa + wb) / 2, 2))

    def hits_node(x, y, w, h, exclude=()):
        """Пересекает ли прямоугольник подписи (центр x,y; ширина w; высота h) какой-нибудь кружок."""
        w *= 1.15; h *= 1.2
        for n in ns:
            if n in exclude:
                continue
            cx, cy = P[n]; r = R[n] + 0.18
            dx = max(abs(x - cx) - w / 2, 0); dy = max(abs(y - cy) - h / 2, 0)
            if dx * dx + dy * dy < r * r:
                return True
            if n in LABRECT:
                lx_, ly_, lw2, lh2 = LABRECT[n]
                if abs(x - lx_) < (w + lw2) / 2 and abs(y - ly_) < (h + lh2) / 2:
                    return True
        return False

    fig, ax = plt.subplots(figsize=(W_ * CM, (H_ + 3.7) * CM))
    ax.set_xlim(0, W_); ax.set_ylim(-1.8, H_ + 1.9); ax.set_aspect("equal"); ax.axis("off")

    # контуры сеток и их подписи: ищем место, где подпись не ложится на чужие кружки
    from scipy.spatial import ConvexHull
    for g, (members, colr) in groups.items():
        ids = [name2id[m] for m in members if m in name2id and name2id[m] in U]
        if len(ids) < 2:
            continue
        pts = []
        for n in ids:
            cx, cy = P[n]; r = R[n] + 0.26
            for ang in np.linspace(0, 2 * np.pi, 24, endpoint=False):
                pts.append((cx + r * np.cos(ang), cy + r * np.sin(ang)))
        pts = np.array(pts)
        hull = ConvexHull(pts); poly = pts[hull.vertices]
        ax.add_patch(Polygon(poly, closed=True, fc=colr, ec="none", alpha=0.08, zorder=0))
        ax.add_patch(Polygon(poly, closed=True, fill=False, ec=colr, lw=0.9, ls=(0, (3, 2)), alpha=0.9, zorder=0.5))
        lines = g.split("\n"); lw_ = 0.105 * max(len(s) for s in lines); lh = 0.36 * len(lines)
        cand = []
        top = poly[np.argmax(poly[:, 1])]; bot = poly[np.argmin(poly[:, 1])]
        lef = poly[np.argmin(poly[:, 0])]; rig = poly[np.argmax(poly[:, 0])]
        cand.append((top[0], top[1] + 0.12 + lh / 2, "center", "center"))
        cand.append((bot[0], bot[1] - 0.12 - lh / 2, "center", "center"))
        cand.append((rig[0] + 0.12 + lw_ / 2, rig[1], "center", "center"))
        cand.append((lef[0] - 0.12 - lw_ / 2, lef[1], "center", "center"))
        for dx_ in (-1.5, 1.5):
            cand.append((top[0] + dx_, top[1] + 0.12 + lh / 2, "center", "center"))
            cand.append((bot[0] + dx_, bot[1] - 0.12 - lh / 2, "center", "center"))
        chosen = None
        for (x, y, ha, va) in cand:
            x = min(max(x, lw_ / 2 + 0.05), W_ - lw_ / 2 - 0.05); y = min(max(y, lh / 2 + 0.05), H_ + 0.4)
            if not hits_node(x, y, lw_, lh):
                chosen = (x, y); break
        if chosen is None:
            chosen = (min(max(top[0], lw_ / 2), W_ - lw_ / 2), top[1] + 0.12 + lh / 2)
        ax.text(chosen[0], chosen[1], g, ha="center", va="center", fontsize=6.6, color=colr, fontweight="bold", zorder=7, linespacing=1.1,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))

    # рёбра: слабые — едва заметно, средние — тоньше, сильные — со стрелкой и подписью
    FWD, CPY = "#4B5563", "#9B7BB8"

    def edge_patch(u, v, lw, color, alpha, arrow, rad_=0.14, z=1):
        p1, p2 = P[u], P[v]
        d = p2 - p1; dist = np.linalg.norm(d)
        if dist < 1e-6:
            return
        u_ = d / dist
        a = p1 + u_ * R[u]; b = p2 - u_ * (R[v] + (0.04 if arrow else 0))
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>" if arrow else "-", mutation_scale=6.5 if arrow else 1, lw=lw, color=color,
                                     alpha=alpha, connectionstyle=f"arc3,rad={rad_}", zorder=z, shrinkA=0, shrinkB=0))

    strong = []
    for u, v, d in G.edges(data=True):
        f, c = d["f"], d["c"]
        colr = FWD if f >= c else CPY
        if f >= 200 or c >= 600:
            strong.append((u, v, f, c))
            edge_patch(u, v, 1.5, colr, 0.95, arrow=True, z=3)
        elif f >= 20 or c >= 60:
            edge_patch(u, v, 0.7, colr, 0.6, arrow=True, z=2)
        elif f >= 5 or c >= 20:
            edge_patch(u, v, 0.45, colr, 0.4, arrow=False, z=1)
        else:
            edge_patch(u, v, 0.3, colr, 0.16, arrow=False, z=1)
    placed = []
    for u, v, f, c in []:  # подписи рёбер отключены: числа даны в подписи к рисунку и в тексте
        colr = FWD if f >= c else CPY
        txt = f"{fmt(f, 0)} пересылок" if f >= c else f"{fmt(c, 0)} копий"
        d = P[v] - P[u]; L = np.linalg.norm(d); nrm = np.array([-d[1], d[0]]) / (L + 1e-9)
        lw_ = 0.095 * len(txt); lh = 0.34
        ok = None
        for tfrac in (0.5, 0.4, 0.6, 0.3, 0.7, 0.22, 0.78):
            cand = P[u] + d * tfrac + nrm * (0.14 * L * 4 * tfrac * (1 - tfrac) + 0.2)
            if hits_node(cand[0], cand[1], lw_, lh):
                continue
            if any(abs(cand[0] - q[0]) < lw_ and abs(cand[1] - q[1]) < 0.4 for q in placed):
                continue
            ok = cand; break
        if ok is None:
            continue
        placed.append(ok)
        ax.text(ok[0], ok[1], txt, fontsize=5.4, color=colr, ha="center", va="center", zorder=5,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.88))

    # узлы и подписи
    for n in ns:
        cont = nodes.loc[n, "контур"]
        ax.add_patch(Circle(P[n], R[n], fc=CC[cont], ec="white", lw=0.9, zorder=4))
        lab = label(n)
        longest = max(len(s) for s in lab.split("\n"))
        if lab_inside(n):
            ax.text(P[n][0], P[n][1], lab, ha="center", va="center", fontsize=6.0 if longest <= 7 else 5.3, color="white", fontweight="bold", zorder=6, linespacing=1.0)
        else:
            ax.text(P[n][0], P[n][1] - R[n] - 0.05, lab, ha="center", va="top", fontsize=5.5, color=DARK, zorder=6, linespacing=1.0,
                    bbox=dict(boxstyle="round,pad=0.08", fc="white", ec="none", alpha=0.72))

    # легенда
    lx, ly = 0.3, -0.3
    for i, (k, c) in enumerate(CC.items()):
        xx = lx + (i % 3) * 5.2; yy = ly - (i // 3) * 0.4
        ax.add_patch(Circle((xx + 0.15, yy), 0.13, fc=c, ec="none"))
        ax.text(xx + 0.42, yy, k, fontsize=6.2, va="center", color=DARK)
    ax.add_patch(FancyArrowPatch((lx + 0.02, ly - 0.95), (lx + 0.75, ly - 0.95), arrowstyle="-|>", mutation_scale=6.5, color=FWD, lw=1.4))
    ax.text(lx + 0.9, ly - 0.95, "пересылки, от кого к кому (толстые стрелки — от 200 пересылок)", fontsize=6.0, va="center", color=DARK)
    ax.add_patch(FancyArrowPatch((lx + 0.02, ly - 1.33), (lx + 0.75, ly - 1.33), arrowstyle="-|>", mutation_scale=6.5, color=CPY, lw=1.4))
    ax.text(lx + 0.9, ly - 1.33, "дословные и близкие копии без пересылки (толстые стрелки — от 600 копий)", fontsize=6.0, va="center", color=DARK)
    ax.text(lx, ly - 1.7, "размер кружка — число пар «пост × посыл» у канала; показаны связи не слабее двух пересылок или десяти копий; одиннадцать каналов без таких связей не показаны.\n"
            "* издание внесено в реестр иностранных агентов, организация признана нежелательной на территории РФ", fontsize=5.6, color=GREY, va="top", linespacing=1.3)
    ax.text(0, H_ + 0.95, "Реальная сеть пересылок и копий распадается на несколько сеток,\nи посылы регулятора идут не через все из них",
            fontsize=9.5, fontweight="bold", color=DARK, va="bottom", linespacing=1.15)
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
    ax.text(0, H_ + 0.62, f"95 каналов, июнь 2023 — август 2024; у {len(ns)} каналов есть хотя бы одна связь внутри выборки; пунктир — сетки, описанные в тексте", fontsize=6.8, color=GREY, va="bottom")
    save(fig, "рис06_сеть_каналов_v2")
    # числа для текста
    for u, v, f, c in sorted(strong, key=lambda t: -(t[2] + t[3])):
        print(f"{nodes.loc[u,'канал']} -> {nodes.loc[v,'канал']}: пересылок {f}, копий {c}")
    print("нет связей:", [nodes.loc[i, "канал"] for i in nodes.index if i not in U])
