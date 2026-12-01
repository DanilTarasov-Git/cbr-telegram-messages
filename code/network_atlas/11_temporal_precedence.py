"""Шаг 11. Зависимости во времени: кто раньше, кто следом, как быстро, с нулевыми моделями.

Часть А. «Кто первый» по цепочкам одинаковых и близких по смыслу текстов (скрипты 07 и 09):
для каждой пары каналов — сколько раз А опередил Б и наоборот; доля опережения и биномиальный
тест против 0,5 (ноль: порядок публикации случаен). По каналам — доля случаев, когда канал
был первым в кластере, и медианное запаздывание последователей.

Часть Б. Точечный процесс на часовых рядах. Для каждого канала строится часовой ряд числа
постов с посылами ЦБ (вместе и по каждому посылу) и ряд всех постов, прошедших фильтр
экономической тематики. Для упорядоченной пары (А, Б) считается число постов Б в тот же час
и в следующий час после поста А (круговая кросс-корреляция на лагах 0 и 1). Нулевое
распределение — та же статистика при сдвиге ряда А на целое число суток (все сдвиги от 1
до 456 суток, то есть 456 значений): сохраняет суточный и недельный ритм обоих каналов и
разрушает только совпадения по событиям. Мера следования: z-оценка и эмпирический p-уровень;
«избыток» — наблюдаемое минус среднее нуля. Отдельно сравнивается А→Б и Б→А.

Выход:
  результаты/таблицы/11_лидеры_последователи_пары.csv, 11_лидерство_каналов.csv,
  11_точечный_процесс_пары.csv, 11_точечный_процесс_сводка.csv
  результаты/рисунки/11_запаздывания.png, 11_точечный_процесс_тепловая.png
"""
from __future__ import annotations

import itertools

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import binomtest

from common import FIG, FULL, LINKS, TAB, TMP, fmt, log, register, reset_registry_for

SCRIPT = "11_temporal_precedence.py"
MIN_PAIR = 10
MIN_POSTS_PP = 30


def main():
    reset_registry_for(SCRIPT)
    full = pq.read_table(FULL, columns=["channel_id", "channel_name", "message_id", "post_date", "prefilter_pass", "bert_topic_any", "pred_t1", "pred_t2", "pred_t3", "pred_t4", "pred_t5"]).to_pandas()
    names = dict(zip(full.channel_id, full.channel_name))
    names[1059815658] = "Лентач (@lentachold)"
    names[1060302681] = "Лентач (@oldlentach)"

    # ---------- Часть А
    C = pd.read_parquet(LINKS / "копии_посты.parquet", columns=["kind", "src_id", "dst_id", "lag_hours", "common_source", "views"])
    S = pd.read_parquet(LINKS / "смысловые_посты.parquet", columns=["src_id", "dst_id", "lag_hours", "views"]) if (LINKS / "смысловые_посты.parquet").exists() else pd.DataFrame(columns=["src_id", "dst_id", "lag_hours", "views"])
    S["kind"] = "смысловая"
    S["common_source"] = False
    A = pd.concat([C, S], ignore_index=True)
    A = A[~A.common_source.astype(bool)]
    pair_rows = []
    for kind in ["дословно", "близко", "смысловая", "все"]:
        X = A if kind == "все" else A[A.kind == kind]
        cnt = X.groupby(["src_id", "dst_id"]).agg(n=("lag_hours", "size"), lag_median=("lag_hours", "median"), views=("views", "sum")).to_dict("index")
        done = set()
        for (a, b) in list(cnt):
            if (b, a) in done or (a, b) in done:
                continue
            done.add((a, b))
            nab = cnt[(a, b)]["n"]
            nba = cnt.get((b, a), {"n": 0, "lag_median": np.nan, "views": 0})["n"]
            tot = nab + nba
            if tot < MIN_PAIR:
                continue
            lead, follow = (a, b) if nab >= nba else (b, a)
            nl, nf = max(nab, nba), min(nab, nba)
            p = binomtest(nl, tot, 0.5).pvalue
            pair_rows.append(dict(тип=kind, лидер=names[lead], последователь=names[follow], лидер_id=lead, последователь_id=follow, лидер_раньше=nl, последователь_раньше=nf,
                                  доля_лидера=nl / tot, p_биномиальный=p, медианное_запаздывание_ч=cnt[(lead, follow)]["lag_median"], просмотры_последователя=cnt[(lead, follow)]["views"]))
    PR = pd.DataFrame(pair_rows).sort_values(["тип", "лидер_раньше"], ascending=[True, False])
    PR.to_csv(TAB / "11_лидеры_последователи_пары.csv", index=False)
    register(SCRIPT, "файл", TAB / "11_лидеры_последователи_пары.csv", "пары каналов: кто чаще публикует первым одинаковый или близкий текст, биномиальный тест")
    allk = PR[PR.тип == "все"]
    register(SCRIPT, "число", TAB / "11_лидеры_последователи_пары.csv", "пар каналов с 10+ совпадениями текстов (все виды)", int(len(allk)))
    register(SCRIPT, "число", TAB / "11_лидеры_последователи_пары.csv", "из них с устойчивым порядком (доля лидера ≥ 0,8 и p < 0,01)", int(((allk.доля_лидера >= 0.8) & (allk.p_биномиальный < 0.01)).sum()))
    register(SCRIPT, "число", TAB / "11_лидеры_последователи_пары.csv", "из них симметричных (доля лидера < 0,6)", int((allk.доля_лидера < 0.6).sum()))
    # по каналам
    rows = []
    for cid in names:
        asl = A[A.src_id == cid]
        asf = A[A.dst_id == cid]
        n = len(asl) + len(asf)
        if n == 0:
            continue
        rows.append(dict(канал=names[cid], channel_id=cid, раньше_других=len(asl), позже_других=len(asf), доля_первым=len(asl) / n,
                         медианное_запаздывание_последователей_ч=asl.lag_hours.median(), медианное_своё_запаздывание_ч=asf.lag_hours.median(),
                         последователей_каналов=asl.dst_id.nunique(), источников_каналов=asf.src_id.nunique(), просмотры_последователей=asl.views.sum()))
    CH = pd.DataFrame(rows).sort_values("раньше_других", ascending=False)
    CH.to_csv(TAB / "11_лидерство_каналов.csv", index=False)
    register(SCRIPT, "файл", TAB / "11_лидерство_каналов.csv", "по каналам: сколько раз публиковал первым и последним, запаздывания, число последователей")
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for k, lab in [("дословно", "дословные копии"), ("близко", "близкие копии"), ("смысловая", "смысловая близость")]:
        x = A[A.kind == k].lag_hours
        if len(x):
            ax[0].hist(np.clip(x, 0, 72), bins=72, histtype="step", label=f"{lab} (n={len(x)})", density=True)
    ax[0].set_xlabel("запаздывание, часов (обрезано на 72)")
    ax[0].set_ylabel("плотность")
    ax[0].legend()
    x = A[A.kind == "дословно"].lag_hours
    ax[1].hist(np.clip(x * 60, 0, 120), bins=60, color="C0")
    ax[1].set_xlabel("запаздывание дословной копии, минут (первые два часа)")
    ax[1].set_ylabel("пар")
    fig.tight_layout()
    fig.savefig(FIG / "11_запаздывания.png", dpi=150)
    register(SCRIPT, "рисунок", FIG / "11_запаздывания.png", "распределение запаздываний копий и близких постов")
    for k in ["дословно", "близко", "смысловая"]:
        x = A[A.kind == k].lag_hours
        if len(x):
            register(SCRIPT, "число", TAB / "11_лидеры_последователи_пары.csv", f"{k}: медиана запаздывания, ч", float(x.median()))
            register(SCRIPT, "число", TAB / "11_лидеры_последователи_пары.csv", f"{k}: доля в первый час, %", float((x <= 1).mean() * 100))
            register(SCRIPT, "число", TAB / "11_лидеры_последователи_пары.csv", f"{k}: доля в первые сутки, %", float((x <= 24).mean() * 100))

    # ---------- Часть Б: точечный процесс
    full["dt"] = pd.to_datetime(full.post_date, utc=True)
    t0 = full.dt.min().floor("D")
    full["hour"] = ((full.dt - t0).dt.total_seconds() // 3600).astype(int)
    H = int(full.hour.max()) + 1
    streams = {"посылы ЦБ (все)": full.bert_topic_any == 1, "экономическая тематика (фильтр)": full.prefilter_pass == 1}
    for t in range(1, 6):
        streams[f"посыл t{t}"] = full[f"pred_t{t}"] == 1
    pp_rows = []
    summary = []
    for sname, mask in streams.items():
        sub = full[mask]
        cnts = sub.groupby("channel_id").size()
        chans = [c for c in cnts.index if cnts[c] >= MIN_POSTS_PP]
        series = {}
        for c in chans:
            s = np.zeros(H)
            np.add.at(s, sub.hour[sub.channel_id == c].values, 1)
            series[c] = s
        F = {c: np.fft.rfft(s) for c, s in series.items()}
        ndays = H // 24
        shifts = np.arange(1, ndays) * 24
        nsig = 0
        for a, b in itertools.permutations(chans, 2):
            # cc[k] = sum_t a[t] * b[t+k] (круговая)
            cc = np.fft.irfft(np.conj(F[a]) * F[b], n=H)
            obs = cc[0] + cc[1]
            null = cc[(shifts) % H] + cc[(shifts + 1) % H]
            mu, sd = null.mean(), null.std()
            z = (obs - mu) / sd if sd > 0 else np.nan
            p = float((null >= obs).mean())
            pp_rows.append(dict(ряд=sname, A=names[a], B=names[b], A_id=a, B_id=b, постов_A=int(cnts[a]), постов_B=int(cnts[b]), наблюдаемо=float(obs), ноль_среднее=float(mu), ноль_сд=float(sd), избыток=float(obs - mu), z=z, p_эмп=p))
            if p < 0.01 and z > 3:
                nsig += 1
        summary.append(dict(ряд=sname, каналов=len(chans), пар=len(chans) * (len(chans) - 1), значимых_пар_p001_z3=nsig))
        log(f"{sname}: каналов {len(chans)}, значимых пар {nsig}")
    PP = pd.DataFrame(pp_rows)
    # сравнение направлений
    PP = PP.merge(PP[["ряд", "A_id", "B_id", "избыток", "z", "p_эмп"]].rename(columns={"A_id": "B_id", "B_id": "A_id", "избыток": "избыток_обратно", "z": "z_обратно", "p_эмп": "p_обратно"}), on=["ряд", "A_id", "B_id"], how="left")
    PP["асимметрия"] = PP["избыток"] - PP["избыток_обратно"]
    PP = PP.sort_values(["ряд", "z"], ascending=[True, False])
    PP.to_csv(TAB / "11_точечный_процесс_пары.csv", index=False)
    SM = pd.DataFrame(summary)
    SM.to_csv(TAB / "11_точечный_процесс_сводка.csv", index=False)
    register(SCRIPT, "файл", TAB / "11_точечный_процесс_пары.csv", "пары каналов: совпадения постов в тот же и следующий час против сдвигового нуля (все сдвиги на целые сутки)")
    register(SCRIPT, "файл", TAB / "11_точечный_процесс_сводка.csv", "сводка по рядам: число каналов, пар, значимых пар")
    for r in SM.itertuples():
        register(SCRIPT, "число", TAB / "11_точечный_процесс_сводка.csv", f"{r.ряд}: каналов {r.каналов}, пар {r.пар}, значимых (p<0,01, z>3)", int(r.значимых_пар_p001_z3))
    # тепловая карта для ряда «посылы ЦБ (все)» по топ-30 каналов по постам
    X = PP[PP.ряд == "посылы ЦБ (все)"]
    top = X.groupby("A").постов_A.first().sort_values(ascending=False).head(30).index.tolist()
    M = X[X.A.isin(top) & X.B.isin(top)].pivot(index="A", columns="B", values="z").reindex(index=top, columns=top)
    fig, ax = plt.subplots(figsize=(12, 10))
    im = ax.imshow(M.values, cmap="RdBu_r", vmin=-6, vmax=6)
    ax.set_xticks(range(len(top)), [t[:18] for t in top], rotation=90, fontsize=7)
    ax.set_yticks(range(len(top)), [t[:18] for t in top], fontsize=7)
    ax.set_xlabel("Б (публикует в тот же или следующий час)")
    ax.set_ylabel("А (публикует первым)")
    fig.colorbar(im, ax=ax, label="z-оценка против сдвигового нуля")
    ax.set_title("Посты с посылами ЦБ: кто публикует в течение часа после кого")
    fig.tight_layout()
    fig.savefig(FIG / "11_точечный_процесс_тепловая.png", dpi=150)
    register(SCRIPT, "рисунок", FIG / "11_точечный_процесс_тепловая.png", "тепловая карта z-оценок следования в пределах часа по постам с посылами ЦБ, 30 самых активных каналов")
    log("готово")


if __name__ == "__main__":
    main()
