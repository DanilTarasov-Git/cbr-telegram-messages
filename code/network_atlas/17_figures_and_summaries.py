"""Шаг 17. Сводные рисунки и таблицы для отчёта: связи и аудитория, категория, группа владельца,
тональность к посылам ЦБ; динамика связей по месяцам; матрицы «группа → группа».

Выход: результаты/таблицы/17_*.csv, результаты/рисунки/17_*.png
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import spearmanr

from common import FIG, FULL, LINKS, PREDS, TAB, fmt, log, register, reset_registry_for

SCRIPT = "17_figures_and_summaries.py"


def main():
    reset_registry_for(SCRIPT)
    A = pd.read_csv(TAB / "14_channel_attributes.csv")
    names = dict(zip(A.channel_id, A.channel_name))
    # тональность к посылам: доля «+» среди пар пост×посыл канала
    preds = pq.read_table(PREDS, columns=["channel_id"] + [f"t{i}_direction_pred" for i in range(1, 6)]).to_pandas()
    long = preds.melt(id_vars="channel_id", value_vars=[f"t{i}_direction_pred" for i in range(1, 6)], value_name="dir").dropna()
    tone = long.groupby("channel_id").dir.agg(пар=("size"), доля_плюс=lambda s: (s == "+").mean()).reset_index()
    A = A.merge(tone, on="channel_id", how="left")

    # связи по типам (внутренний контур): входящие и исходящие веса
    cent = pd.read_csv(TAB / "10_центральность.csv")
    c = cent[(cent.контур == "сотня") & (cent.вес == "n")]
    for t in c.тип.unique():
        x = c[c.тип == t].set_index("channel_id")
        A[f"отдал_{t}"] = A.channel_id.map(x.out_weight).fillna(0)
        A[f"взял_{t}"] = A.channel_id.map(x.in_weight).fillna(0)
        A[f"pagerank_{t}"] = A.channel_id.map(x.pagerank).fillna(0)
    A.to_csv(TAB / "17_каналы_связи_и_атрибуты.csv", index=False)
    register(SCRIPT, "файл", TAB / "17_каналы_связи_и_атрибуты.csv", "каналы: атрибуты, тональность к посылам, веса связей по типам")

    # 1. корреляции с аудиторией и тональностью
    rows = []
    types = [t for t in c.тип.unique()]
    for t in types:
        for what in ("отдал", "взял", "pagerank"):
            col = f"{what}_{t}"
            for attr, lab in [("подписчики_май_2026", "подписчики (май 2026)"), ("медиана_просмотров", "медиана просмотров"), ("постов", "число постов"), ("доля_плюс", "доля «+» к посылам ЦБ")]:
                m = A[[col, attr]].dropna()
                if len(m) >= 10:
                    r = spearmanr(m[col], m[attr])
                    rows.append(dict(тип_связи=t, мера=what, атрибут=lab, n=len(m), Спирмен=r.correlation, p=r.pvalue))
    CR = pd.DataFrame(rows)
    CR.to_csv(TAB / "17_корреляции_связей_с_атрибутами.csv", index=False)
    register(SCRIPT, "файл", TAB / "17_корреляции_связей_с_атрибутами.csv", "корреляции Спирмена между мерами связей и аудиторией, активностью, тональностью")
    for r in CR[CR.мера != "pagerank"].itertuples():
        register(SCRIPT, "число", TAB / "17_корреляции_связей_с_атрибутами.csv", f"{r.тип_связи}, {r.мера} ~ {r.атрибут}: Спирмен (n={r.n}, p={r.p:.3f})", float(r.Спирмен))

    # 2. группы владельцев: матрица пересылок «группа источника → группа получателя»
    fw = pd.read_parquet(LINKS / "пересылки_посты.parquet", columns=["src_id", "dst_id", "src_in_core", "views"])
    grp = dict(zip(A.channel_id, A.группа))
    fwc = fw[fw.src_in_core & (fw.src_id != fw.dst_id)].copy()
    fwc["g_src"] = fwc.src_id.map(grp)
    fwc["g_dst"] = fwc.dst_id.map(grp)
    M = fwc.groupby(["g_src", "g_dst"]).size().unstack(fill_value=0)
    M.to_csv(TAB / "17_матрица_групп_пересылки.csv")
    # ожидание при независимости
    tot = M.values.sum()
    exp = np.outer(M.sum(axis=1), M.sum(axis=0)) / tot
    ratio = pd.DataFrame(M.values / np.where(exp > 0, exp, np.nan), index=M.index, columns=M.columns)
    ratio.to_csv(TAB / "17_матрица_групп_пересылки_отношение_к_ожиданию.csv")
    register(SCRIPT, "файл", TAB / "17_матрица_групп_пересылки.csv", "пересылки внутри сотни: группа источника → группа получателя")
    register(SCRIPT, "файл", TAB / "17_матрица_групп_пересылки_отношение_к_ожиданию.csv", "та же матрица как отношение к ожиданию при независимости групп")
    diag = sum(M.loc[g, g] for g in M.index if g in M.columns)
    register(SCRIPT, "число", TAB / "17_матрица_групп_пересылки.csv", "доля пересылок внутри своей группы владельцев, %", float(diag / tot * 100))
    register(SCRIPT, "число", TAB / "17_матрица_групп_пересылки.csv", "ожидаемая доля внутри группы при независимости, %", float(sum(exp[i, list(M.columns).index(g)] for i, g in enumerate(M.index) if g in M.columns) / tot * 100))
    edg = fwc.groupby(["src_id", "dst_id"]).size()
    edg = edg[edg >= 2].reset_index()
    edg = edg.assign(a=edg.src_id.map(grp), b=edg.dst_id.map(grp))
    rng1 = np.random.RandomState(13)
    ids1 = list(grp)
    vals1 = np.array([grp[i] for i in ids1], dtype=object)
    nl = []
    for _ in range(500):
        perm = dict(zip(ids1, rng1.permutation(vals1)))
        nl.append((edg.src_id.map(perm) == edg.dst_id.map(perm)).mean())
    register(SCRIPT, "число", TAB / "17_матрица_групп_пересылки.csv", f"группы владельцев: доля рёбер (2+ пересылок) внутри одной группы, % (рёбер {len(edg)})", float((edg.a == edg.b).mean() * 100))
    register(SCRIPT, "число", TAB / "17_матрица_групп_пересылки.csv", "группы владельцев: перестановочный ноль по рёбрам, 97,5-й процентиль, %", float(np.quantile(nl, .975) * 100))
    fig, ax = plt.subplots(figsize=(8, 6))
    im = ax.imshow(np.log2(ratio.values.astype(float)), cmap="RdBu_r", vmin=-3, vmax=3)
    ax.set_xticks(range(len(M.columns)), M.columns, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(M.index)), M.index, fontsize=8)
    for i in range(len(M.index)):
        for j in range(len(M.columns)):
            ax.text(j, i, fmt(M.values[i, j]), ha="center", va="center", fontsize=7)
    ax.set_xlabel("группа получателя")
    ax.set_ylabel("группа источника")
    ax.set_title("Пересылки внутри сотни между группами владельцев\n(число; цвет — log2 отношения к ожиданию при независимости)")
    fig.colorbar(im, ax=ax)
    fig.tight_layout()
    fig.savefig(FIG / "17_группы_пересылки.png", dpi=150)
    register(SCRIPT, "рисунок", FIG / "17_группы_пересылки.png", "матрица пересылок между группами владельцев")

    # 2б. однородность по категории TGStat и по стороне (Kyrychenko) — доля пересылок внутри своей категории против ожидания
    for col, lab in [("tgstat_category", "категория TGStat"), ("сторона_Kyrychenko", "сторона по Kyrychenko"), ("кластер_Kyrychenko", "кластер по Kyrychenko")]:
        mp = dict(zip(A.channel_id, A[col]))
        x = fwc.assign(a=fwc.src_id.map(mp), b=fwc.dst_id.map(mp)).dropna(subset=["a", "b"])
        if len(x) == 0:
            continue
        Mx = x.groupby(["a", "b"]).size().unstack(fill_value=0)
        tot_x = Mx.values.sum()
        exp_x = np.outer(Mx.sum(axis=1), Mx.sum(axis=0)) / tot_x
        same = sum(Mx.loc[g, g] for g in Mx.index if g in Mx.columns)
        same_exp = sum(exp_x[i, list(Mx.columns).index(g)] for i, g in enumerate(Mx.index) if g in Mx.columns)
        Mx.to_csv(TAB / f"17_матрица_пересылок_{col}.csv")
        register(SCRIPT, "число", TAB / f"17_матрица_пересылок_{col}.csv", f"{lab}: доля пересылок внутри одной группы, % (пересылок с известной группой у обоих: {len(x)})", float(same / tot_x * 100))
        register(SCRIPT, "число", TAB / f"17_матрица_пересылок_{col}.csv", f"{lab}: ожидаемая доля при независимости, %", float(same_exp / tot_x * 100))
        # перестановочный ноль: перемешиваем метки по узлам
        rng0 = np.random.RandomState(9)
        ids0 = [i for i in mp if pd.notna(mp[i])]
        vals0 = np.array([mp[i] for i in ids0], dtype=object)
        nulls = []
        for _ in range(500):
            perm = dict(zip(ids0, rng0.permutation(vals0)))
            nulls.append((fwc.src_id.map(perm) == fwc.dst_id.map(perm)).sum() / len(x))
        register(SCRIPT, "число", TAB / f"17_матрица_пересылок_{col}.csv", f"{lab}: перестановочный ноль доли внутри группы (по пересылкам), 97,5-й процентиль, %", float(np.quantile(nulls, .975) * 100))
        # то же по рёбрам (пара каналов с 2+ пересылками считается один раз): устойчивее к сверхтяжёлым парам
        ed = fw[fw.src_in_core & (fw.src_id != fw.dst_id)].groupby(["src_id", "dst_id"]).size()
        ed = ed[ed >= 2].reset_index()
        ed = ed.assign(a=ed.src_id.map(mp), b=ed.dst_id.map(mp)).dropna(subset=["a", "b"])
        obs_e = (ed.a == ed.b).mean()
        nulls_e = []
        for _ in range(500):
            perm = dict(zip(ids0, rng0.permutation(vals0)))
            nulls_e.append((ed.src_id.map(perm) == ed.dst_id.map(perm)).mean())
        register(SCRIPT, "число", TAB / f"17_матрица_пересылок_{col}.csv", f"{lab}: доля рёбер (2+ пересылок) внутри одной группы, % (рёбер {len(ed)})", float(obs_e * 100))
        register(SCRIPT, "число", TAB / f"17_матрица_пересылок_{col}.csv", f"{lab}: перестановочный ноль по рёбрам, среднее, %", float(np.mean(nulls_e) * 100))
        register(SCRIPT, "число", TAB / f"17_матрица_пересылок_{col}.csv", f"{lab}: перестановочный ноль по рёбрам, 97,5-й процентиль, %", float(np.quantile(nulls_e, .975) * 100))

    # 3. тональность: пересылки между «+» и «−» каналами
    tone_map = dict(zip(A.channel_id, A.доля_плюс))
    fwc["tone_src"] = fwc.src_id.map(tone_map)
    fwc["tone_dst"] = fwc.dst_id.map(tone_map)
    m = fwc.dropna(subset=["tone_src", "tone_dst"])
    r = spearmanr(m.tone_src, m.tone_dst)
    register(SCRIPT, "число", TAB / "17_корреляции_связей_с_атрибутами.csv", f"пересылки внутри сотни: Спирмен тональности источника и получателя (n пересылок={len(m)})", float(r.correlation))
    # на уровне рёбер
    e = pd.read_csv(LINKS / "пересылки_рёбра.csv")
    e = e[e.src_in_core & (e.n >= 2)].copy()
    e["tone_src"] = e.src_id.map(tone_map)
    e["tone_dst"] = e.dst_id.map(tone_map)
    m2 = e.dropna(subset=["tone_src", "tone_dst"])
    r2 = spearmanr(m2.tone_src, m2.tone_dst)
    register(SCRIPT, "число", TAB / "17_корреляции_связей_с_атрибутами.csv", f"рёбра пересылок (2+): Спирмен тональности источника и получателя (n рёбер={len(m2)})", float(r2.correlation))
    # ноль: перестановка тональностей по узлам
    rng = np.random.RandomState(3)
    ids = list(tone_map)
    vals = np.array([tone_map[i] for i in ids])
    null = []
    for _ in range(2000):
        perm = dict(zip(ids, rng.permutation(vals)))
        a = m2.src_id.map(perm)
        b = m2.dst_id.map(perm)
        null.append(spearmanr(a, b).correlation)
    null = np.array(null)
    register(SCRIPT, "число", TAB / "17_корреляции_связей_с_атрибутами.csv", "перестановочный ноль для корреляции тональностей по рёбрам: 97,5-й процентиль", float(np.nanquantile(null, .975)))
    register(SCRIPT, "число", TAB / "17_корреляции_связей_с_атрибутами.csv", "перестановочный ноль: p-уровень наблюдаемой корреляции", float((np.abs(null) >= abs(r2.correlation)).mean()))

    # 4. динамика связей по месяцам по типам
    rows = []
    for t, path, tcol in [("пересылки", LINKS / "пересылки_посты.parquet", "dst_time"), ("ссылки", LINKS / "ссылки_посты.parquet", "dst_time"), ("копии", LINKS / "копии_посты.parquet", "dst_time"), ("смысловые", LINKS / "смысловые_посты.parquet", "dst_time")]:
        if not path.exists():
            continue
        d = pd.read_parquet(path, columns=[tcol] + (["src_in_core"] if t in ("пересылки", "ссылки") else []) + (["in_forward"] if t == "ссылки" else []) + (["common_source"] if t == "копии" else []))
        if t == "ссылки":
            d = d[~d.in_forward]
        if t == "копии":
            d = d[~d.common_source.astype(bool)]
        if "src_in_core" in d:
            d = d[d.src_in_core]
        mo = pd.to_datetime(d[tcol], utc=True).dt.strftime("%Y-%m")
        for k, v in mo.value_counts().sort_index().items():
            rows.append(dict(тип=t, месяц=k, связей=int(v)))
    DY = pd.DataFrame(rows)
    posts = pq.read_table(FULL, columns=["post_date"]).to_pandas().post_date.str[:7].value_counts().sort_index()
    DY["постов_в_корпусе"] = DY.месяц.map(posts)
    DY["связей_на_1000_постов"] = DY.связей / DY.постов_в_корпусе * 1000
    DY.to_csv(TAB / "17_динамика_связей_по_месяцам.csv", index=False)
    register(SCRIPT, "файл", TAB / "17_динамика_связей_по_месяцам.csv", "число связей каждого типа внутри сотни по месяцам, на 1 000 постов")
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for t in DY.тип.unique():
        x = DY[DY.тип == t]
        ax.plot(x.месяц, x.связей_на_1000_постов, marker="o", label=t)
    ax.set_ylabel("связей на 1 000 постов корпуса")
    ax.set_xticks(range(len(posts.index)), posts.index, rotation=45, fontsize=8)
    ax.legend()
    ax.set_title("Связи внутри сотни по месяцам")
    fig.tight_layout()
    fig.savefig(FIG / "17_динамика_связей.png", dpi=150)
    register(SCRIPT, "рисунок", FIG / "17_динамика_связей.png", "динамика связей по месяцам")
    for t in DY.тип.unique():
        x = DY[DY.тип == t].связей_на_1000_постов
        register(SCRIPT, "число", TAB / "17_динамика_связей_по_месяцам.csv", f"{t}: отношение максимума к минимуму месячной интенсивности", float(x.max() / x.min()) if x.min() > 0 else None)

    # 5. рассеяние: аудитория и исходящий вес по пересылкам
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, col, ttl in zip(axes, ["отдал_пересылки", "взял_пересылки"], ["исходящий вес (пересылают этот канал)", "входящий вес (канал пересылает других)"]):
        if col not in A:
            continue
        x = A.dropna(subset=["подписчики_май_2026"])
        ax.scatter(x.подписчики_май_2026, x[col] + 1, s=20, c=[plt.cm.tab10(hash(g) % 10) for g in x.группа], alpha=.8)
        for r in x.sort_values(col, ascending=False).head(12).itertuples():
            ax.annotate(r.channel_name[:18], (r.подписчики_май_2026, getattr(r, col) + 1), fontsize=6)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("подписчики, май 2026")
        ax.set_ylabel(ttl + " + 1")
    fig.tight_layout()
    fig.savefig(FIG / "17_аудитория_и_пересылки.png", dpi=150)
    register(SCRIPT, "рисунок", FIG / "17_аудитория_и_пересылки.png", "аудитория канала против веса связей по пересылкам")
    log("готово")


if __name__ == "__main__":
    main()
