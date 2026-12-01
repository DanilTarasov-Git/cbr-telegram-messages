"""Shared module of the paper's analysis scripts: paths, common definitions, loaders, number registry, figure style.

Repository version of `код/common.py` of the authors' project. Only the path block and three loaders differ
from the original (marked "repository:"); definitions, thresholds, meeting dates, channel types and statistics
are unchanged. Inputs are read from data/ (dehydrated, no post texts); everything new is written to outputs/.

Original Russian docstring: Общий модуль для всех скриптов статьи: пути, единые определения, загрузчики,
реестр чисел, оформление рисунков.
"""
from __future__ import annotations

import json
import math
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

# ------------------------------------------------------------------ repository: paths
REPO = Path(__file__).resolve().parents[2]
ROOT = REPO
DATA = REPO / "data"
RES = REPO / "outputs"                       # everything the scripts write
TAB = RES / "tables"                         # tables written by the analysis scripts (chain 01 -> 13)
REG = RES / "registry"                       # number registry (one jsonl per script)
FIG = RES / "figures"
for _d in (TAB, REG, FIG):
    _d.mkdir(parents=True, exist_ok=True)

REF_TAB = DATA / "tables" / "paper"          # released tables of the paper (reference copies, read by figure scripts)
REF_TAB_EN = DATA / "tables" / "preprint_en" # released tables of the preprint's added checks
FIG_INPUTS = DATA / "tables" / "figure_inputs"
CORPUS = DATA / "corpus_index" / "corpus_index.parquet"            # 936,208 posts, no texts
PREDS = DATA / "labels" / "relevant_posts_labels.parquet"          # 32,573 relevant posts with labels
GOLD = DATA / "labels" / "reference_sample_labels.parquet"         # 5,257 reference posts, labels only
SUBS = DATA / "channels.csv"
RAW_FIELDS = DATA / "links" / "forward_headers.parquet"            # forward headers of the Telethon dump
COPIES = DATA / "links" / "copies_posts.parquet"
EXT = DATA / "external"                                             # public macro series used by scripts 03, 07, 08
INFOM_DIR = DATA / "external" / "infom"      # NOT released: put the inFOM workbooks stat_Infl_exp_YY-MM.xlsx from cbr.ru here
TEXTS = DATA / "rehydrated" / "texts.parquet"  # NOT released: written by code/rehydrate/rehydrate.py

SEED = 20261012
MSK = "Europe/Moscow"
MONTHS = [f"{y}-{m:02d}" for y, m in [(2023, m) for m in range(6, 13)] + [(2024, m) for m in range(1, 9)]]

TKEYS = ["t1", "t2", "t3", "t4", "t5"]
THEME = {  # полные имена посылов
    "t1": "ставка высокая надолго",
    "t2": "цель 4% не пересматривается",
    "t3": "сберегать сейчас выгодно",
    "t4": "инфляция от перегретого спроса",
    "t5": "эпоха льготной ипотеки заканчивается",
}
SHORT = {  # короткие имена для рисунков, одинаковые везде
    "t1": "ставка надолго",
    "t2": "цель 4%",
    "t3": "сберегать выгодно",
    "t4": "инфляция от спроса",
    "t5": "конец льготной ипотеки",
}
THRESH = {"t1": 0.80, "t2": 0.85, "t3": 0.90, "t4": 0.93, "t5": 0.95}

# Решения по ставке в окне корпуса (пресс-релиз в 13:30 по Москве; внеочередное 15.08.2023 — в 10:30).
MEETINGS = [
    ("2023-06-09", 7.5, "плановое"), ("2023-07-21", 8.5, "плановое"), ("2023-08-15", 12.0, "внеочередное"),
    ("2023-09-15", 13.0, "плановое"), ("2023-10-27", 15.0, "плановое"), ("2023-12-15", 16.0, "плановое"),
    ("2024-02-16", 16.0, "плановое"), ("2024-03-22", 16.0, "плановое"), ("2024-04-26", 16.0, "плановое"),
    ("2024-06-07", 16.0, "плановое"), ("2024-07-26", 18.0, "плановое"),
]
PLANNED = [d for d, _, k in MEETINGS if k == "плановое"]
ALL_MEET = [d for d, _, _ in MEETINGS]

# Матрица ошибок модели направления на тесте (3_контекст/качество_разметки/модели_BERT_обучение_и_метрики.md)
DIR_SENS = 396 / 513
DIR_SPEC = 263 / 352

# ------------------------------------------------------------------ палитра (одна на все рисунки)
COL = {"t1": "#4A5A78", "t2": "#7B4FB0", "t3": "#2F8F5B", "t4": "#D9822B", "t5": "#2A8C9B"}
ECHO = "#2B6CB0"      # эхо, «к посылу»
COUNTER = "#C53030"   # контрнарратив, «против»
GREY = "#8A8F98"
LIGHT = "#D9DDE3"
DARK = "#222831"

# ------------------------------------------------------------------ типы каналов (экспертная разметка анализа с нуля)
CHANNEL_TYPES = {
    "ТАСС": "агентства и СМИ", "РИА Новости": "агентства и СМИ", "RT на русском": "агентства и СМИ", "channel_1271343429": "агентства и СМИ",
    "Комсомольская правда: KP.RU": "агентства и СМИ", "V Z - ВЗГЛЯД.РУ": "агентства и СМИ", "Readovka": "агентства и СМИ",
    "РБК. Новости. Главное": "агентства и СМИ", "channel_1036240821": "агентства и СМИ", "URA.RU": "агентства и СМИ", "Газета.Ru": "агентства и СМИ",
    "Коммерсантъ": "агентства и СМИ", "BFM": "агентства и СМИ", "Радио Sputnik": "агентства и СМИ", "channel_1378437077": "агентства и СМИ",
    "channel_1001497499": "агентства и СМИ", "Лентач": "агентства и СМИ", "Новости сегодня": "агентства и СМИ", "Москва - новостная": "агентства и СМИ",
    "Вечерний Телеграмъ": "агентства и СМИ", "channel_1583655041": "агентства и СМИ", "РОССИЯ 24/7": "агентства и СМИ",
    "Moscow Digest": "агентства и СМИ", "Forbes Russia": "агентства и СМИ", "vc.ru": "агентства и СМИ", "Аргументы и Факты — АиФ.ru": "агентства и СМИ",
    "Осташко! Важное": "политические", "Царьград ТВ": "политические", "Русский Демиург": "политические",
    "Политджойстик / Politjoystic ™": "политические", "КСТАТИ": "политические", "DELYAGIN's special": "политические",
    "Катарсис": "политические", "Елена Панина": "политические", "Толкователь": "политические", "Компромат Групп": "политические",
    "Образ будущего": "политические", "РУССТРАТ": "политические", "Тайная канцелярия": "политические", "Бойлерная": "политические",
    "Сталингулаг": "политические", "Сергей Миронов": "политические", "Хазин": "политические", "Кремлёвский мамковед": "политические",
    "Китайская угроза": "политические", "Солодовников. Кратко": "политические", "channel_1399268912": "политические",
    "MarketTwits": "финансовые", "Кролик с Неглинной": "финансовые", "Банкста": "финансовые", "headlines": "финансовые",
    "Сигналы РЦБ": "финансовые", "Банки, деньги, два офшора": "финансовые", "Банкофф - Финансы": "финансовые",
    "Баррель черной икры": "финансовые", "Кабинет инвестора": "финансовые", "Сам ты инвестор!": "финансовые",
    "Экономика": "финансовые", "Инвест ревью | Финансы": "финансовые", "investify! Финансы": "финансовые",
    "Труба под Неглинной": "финансовые", "Spydell_finance": "финансовые", "bitkogan": "финансовые", "MMI": "финансовые",
    "Топ Бизнес": "финансовые", "InvestFuture": "финансовые", "🏡 Уютный Трейд | Инвестиции": "финансовые", "IF Stocks": "финансовые",
    "Банковская тайна": "финансовые", "Кубышка | Евгений Марченко": "финансовые", "Экономика на пальцах": "финансовые",
    "IF Bonds — Облигации РФ": "финансовые", "Вопрос финансов": "финансовые", "Профита нет. А если найду?": "финансовые",
    "Инвестиции на диване": "финансовые", "RationalAnswer | Павел Комаровский": "финансовые", "Мультипликатор": "финансовые",
    "Анастасия Тарасова Nastya_Docs": "финансовые", "Чёрный Лебедь": "финансовые", "Мысли-НеМысли": "финансовые",
    "Небрехня": "финансовые", "Санкции в РФ": "финансовые",
    "ForkLog": "криптовалютные", "DeCenter — блокчейн, биткоин, инвестиции": "криптовалютные", "РБК Крипто": "криптовалютные",
    "Bitpapa Media": "криптовалютные", "Coin Post – Деньги, инвестиции, биткоин": "криптовалютные", "INNOVATIONS": "криптовалютные",
    "Банк России": "официальные", "Объясняем.рф": "официальные",
    "СберИнвестиции": "банковские", "ВТБ Моя Аналитика": "банковские", "Альфа-Инвестиции": "банковские", "Альфа-Банк": "банковские",
    "Газпромбанк": "банковские",
}
TYPE_ORDER = ["агентства и СМИ", "финансовые", "банковские", "политические", "криптовалютные", "официальные"]


def ctype(name: str) -> str:
    return CHANNEL_TYPES.get(name, "прочие")


# ------------------------------------------------------------------ загрузчики
def to_msk(s) -> pd.Series:
    return pd.to_datetime(s, utc=True).dt.tz_convert(MSK)


def load_preds(cols=None) -> pd.DataFrame:
    base = ["post_uid", "channel_id", "channel_name", "message_id", "post_date", "views"]
    cols = base if cols is None else list(dict.fromkeys(base + list(cols)))
    df = pd.read_parquet(PREDS, columns=cols)
    df["dt"] = to_msk(df["post_date"])
    df["month"] = df["dt"].dt.strftime("%Y-%m")
    df["views"] = df["views"].fillna(0).astype(float)
    return df


def pairs_long(extra=None) -> pd.DataFrame:
    """Длинная таблица пар «пост × посыл» с направлением, просмотрами и уверенностью модели."""
    need = [f"pred_{t}" for t in TKEYS] + [f"prob_{t}" for t in TKEYS] + [f"{t}_direction_pred" for t in TKEYS] + [f"{t}_prob_plus" for t in TKEYS]
    p = load_preds(need + (extra or []))
    rows = []
    for t in TKEYS:
        s = p[p[f"pred_{t}"] == 1]
        d = pd.DataFrame({"post_uid": s.post_uid.values, "channel_id": s.channel_id.values, "channel_name": s.channel_name.values,
                          "message_id": s.message_id.values, "theme": t, "dt": s.dt.values, "month": s.month.values,
                          "views": s.views.values, "prob": s[f"prob_{t}"].values, "prob_plus": s[f"{t}_prob_plus"].values,
                          "plus": (s[f"{t}_direction_pred"] == "+").astype(int).values})
        for c in (extra or []):
            d[c] = s[c].values
        rows.append(d)
    out = pd.concat(rows, ignore_index=True)
    out["dt"] = pd.to_datetime(out["dt"]).dt.tz_convert(MSK) if getattr(out["dt"].dt, "tz", None) is not None else pd.to_datetime(out["dt"], utc=True).dt.tz_convert(MSK)
    out["тип"] = out.channel_name.map(ctype)
    out["margin"] = (2 * out.prob_plus - 1).abs()
    return out


def load_subs() -> pd.DataFrame:
    """repository: reads data/channels.csv instead of the TGStat workbook 100subs.xlsx (same numbers).

    In the workbook the row of channel 1036240821 carried no channel id, so the paper's scripts attached no subscriber
    count to that channel; the id is removed here as well to reproduce the published numbers."""
    s = pd.read_csv(SUBS)
    s = s.rename(columns={"username": "channel_username", "name_ru": "channel_name", "subscribers_may_2026": "subscriber_count"})
    s = s[["channel_username", "channel_id", "channel_name", "subscriber_count"]].copy()
    s["channel_id"] = pd.to_numeric(s["channel_id"], errors="coerce").astype("Int64")
    s.loc[s.channel_id == 1036240821, "channel_id"] = pd.NA
    return s


class TextsRequired(RuntimeError):
    """Raised when a step needs post texts, which are not released (see code/rehydrate/)."""


def texts_available() -> bool:
    return TEXTS.exists()


def load_texts() -> pd.Series:
    """repository: post texts by post_uid from the local rehydrated file (never part of the repository)."""
    if not TEXTS.exists():
        raise TextsRequired(f"this step needs post texts: run code/rehydrate/rehydrate.py first (expected {TEXTS})")
    t = pd.read_parquet(TEXTS, columns=["channel_id", "message_id", "text"])
    return pd.Series(t.text.values, index=t.channel_id.astype(str) + "_" + t.message_id.astype(str))


def corpus_channel_names() -> pd.Series:
    c = pd.read_csv(SUBS)
    c = c[c.in_corpus]
    return c.set_index("channel_id").name_ru


def read_corpus(columns) -> pd.DataFrame:
    """repository: replaces pd.read_parquet(CORPUS, columns=...). The released corpus index has no channel_name,
    post_uid or text: channel_name comes from data/channels.csv, post_uid is "<channel_id>_<message_id>" (as in the
    original corpus), text comes from the rehydrated file and raises TextsRequired when it is absent."""
    cols = list(columns)
    extra = {"channel_name", "post_uid", "text"}
    base = [c for c in cols if c not in extra]
    for k in ("channel_id", "message_id"):
        if (extra & set(cols)) and k not in base:
            base.append(k)
    df = pd.read_parquet(CORPUS, columns=base)
    if "channel_name" in cols:
        df["channel_name"] = df.channel_id.map(corpus_channel_names())
    if "post_uid" in cols or "text" in cols:
        df["post_uid"] = df.channel_id.astype(str) + "_" + df.message_id.astype(str)
    if "text" in cols:
        df["text"] = df.post_uid.map(load_texts())
    return df[cols]


def meeting_times(kind="planned") -> list[pd.Timestamp]:
    ds = PLANNED if kind == "planned" else ALL_MEET
    out = []
    for d in ds:
        hm = "10:30" if d == "2023-08-15" else "13:30"
        out.append(pd.Timestamp(f"{d} {hm}", tz=MSK))
    return out


def key_rate_daily() -> pd.Series:
    kr = pd.read_csv(EXT / "10_key_rate_daily.csv", parse_dates=["дата"]).set_index("дата")["ставка"]
    return kr


# ------------------------------------------------------------------ статистика
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def wmean(x, w):
    x = np.asarray(x, float); w = np.asarray(w, float)
    return float((x * w).sum() / w.sum()) if w.sum() > 0 else np.nan


def bh(p):
    p = np.asarray(p, float); n = len(p); o = np.argsort(p)
    r = p[o] * n / (np.arange(n) + 1)
    a = np.minimum.accumulate(r[::-1])[::-1]
    out = np.empty(n); out[o] = np.minimum(a, 1)
    return out


def rogan_gladen(p, sens=DIR_SENS, spec=DIR_SPEC):
    return float(min(1, max(0, (p + spec - 1) / (sens + spec - 1))))


# ------------------------------------------------------------------ реестр чисел
class Registry:
    """Каждый скрипт пишет свои числа в результаты/реестр/<скрипт>.jsonl (перезапись при каждом прогоне).

    num(key, value, evidence, table=..., nd=...) — nd: сколько знаков после запятой пойдёт в текст
    (проверка чисел ищет в тексте значение, округлённое до nd, а также до nd-1 и nd+1).
    """

    def __init__(self, script: str):
        self.script = script
        self.items = []

    def num(self, key, value, evidence, table="", nd=1, note=""):
        if isinstance(value, (np.floating, np.integer)):
            value = value.item()
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            value = None
        self.items.append({"key": key, "value": value, "nd": nd, "evidence": evidence, "table": table,
                           "note": note, "script": self.script})
        return value

    def fig(self, key, path, evidence, note=""):
        self.items.append({"key": key, "value": str(Path(path).relative_to(ROOT)), "nd": None, "evidence": evidence,
                           "table": "", "note": note, "script": self.script, "kind": "рисунок"})

    def save(self):
        with open(REG / f"{self.script}.jsonl", "w", encoding="utf-8") as f:
            for it in self.items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
        print(f"[реестр] {self.script}: {len(self.items)} записей")


def save_tab(df: pd.DataFrame, name: str) -> str:
    path = TAB / name
    df.to_csv(path, index=False, encoding="utf-8")
    return str(path.relative_to(ROOT))


def fmt(x, nd=1) -> str:
    """Число для текста по-русски: пробел между тысячами, запятая как десятичный знак."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "н/д"
    if nd == 0:
        return f"{int(round(x)):,}".replace(",", " ")
    return f"{x:,.{nd}f}".replace(",", " ").replace(".", ",")


# ------------------------------------------------------------------ рисунки
def mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "Arial", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
        "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": False, "figure.dpi": 100, "savefig.dpi": 300,
        "axes.edgecolor": "#555555", "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "pdf.fonttype": 42,
    })
    return plt


CM = 1 / 2.54
WIDTH = 16 * CM  # ширина полосы набора


def save_fig(fig, name: str, reg: Registry | None = None, evidence: str = "", note: str = ""):
    png = FIG / f"{name}.png"
    pdf = FIG / f"{name}.pdf"
    fig.savefig(png, dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    import matplotlib.pyplot as plt
    plt.close(fig)
    if reg is not None:
        reg.fig(f"рисунок_{name}", png, evidence, note)
    print(f"[рисунок] {png.name}")
