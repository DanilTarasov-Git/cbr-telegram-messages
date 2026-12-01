"""Стратифицированная выборка постов для независимой ручной валидации меток (протокол: валидация/PROTOCOL.md, третья версия).

Генеральная совокупность: ВСЕ 936 208 постов корпуса (репозиторий/data/corpus_index/corpus_index.parquet), без отсева по длине
текста: слишком короткие и нечитаемые посты разметчик помечает флагом, а не теряет заранее. Так у каждого поста корпуса
положительная вероятность отбора, и взвешенные оценки относятся ко всему корпусу (исправление по разбору протокола второй версии:
там 888 постов с меткой посыла о спросе, 13,9%, лежали вне рамки).

Страты: фаза относительно заседаний × статус поста в конвейере статьи.
  Фазы (якорь плановых заседаний 13:30 по Москве, внеочередного 15 августа 2023 10:30):
    «первые 3 часа» [0; 3 ч), «часы 3–24» [3; 24 ч), «сутки 2–3» [24; 72 ч) от десяти плановых релизов;
    «около заседаний, прочие часы»: остальное время в окне [−72 ч; +120 ч) вокруг плановых релизов (сутки до, сутки 4–5 и т. п.)
      и окно [−72 ч; +72 ч) вокруг внеочередного решения;
    «обычные дни»: всё остальное. Определение одно и то же в протоколе и в коде.
  Статусы: отобран моделями с меткой посыла о спросе (t4); отобран с другими посылами; прошёл префильтр, но не отобран; отсечён префильтром.
Объёмы по стратам заданы в ALLOC (400 постов) и обоснованы в протоколе. Отбор случайный без возвращения, зерно 2026.
Вероятность отбора = n/N по страте, вес = N/n.

Выходы:
  валидация/sample_identifiers.csv  — идентификаторы, страты, вероятности и веса (без текстов; для аналитика);
  валидация/strata_summary.csv           — N и n по стратам;
  валидация/для_разметчиков/тексты_для_разметки.csv — sample_id и текст в случайном порядке (без канала, даты, страты и предсказаний);
  валидация/для_разметчиков/ключ_sample_id.csv — соответствие sample_id ↔ (канал, сообщение); хранится у аналитика, разметчикам не выдаётся.
Папка для_разметчиков содержит тексты постов и не публикуется (условия Telegram); в репозиторий не входит.
Корпус проекта читается только для файла разметчиков: ЦБ_статья_итог/2_данные/корпус/ПОЛНЫЙ.parquet.
Выборка второй версии сохранена как v2_sample_identifiers.csv (объяснение замены в WHAT_CHANGED.md).
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT / "репозиторий" / "data"
CORPUS = ROOT.parent / "ЦБ_статья_итог" / "2_данные" / "корпус" / "ПОЛНЫЙ.parquet"
SEED = 2026
MSK = "Europe/Moscow"
SCHEDULED = ["2023-06-09", "2023-07-21", "2023-09-15", "2023-10-27", "2023-12-15",
             "2024-02-16", "2024-03-22", "2024-04-26", "2024-06-07", "2024-07-26"]
UNSCHEDULED = ("2023-08-15", "10:30")
PH = ["первые 3 часа", "часы 3–24", "сутки 2–3", "около заседаний, прочие часы", "обычные дни"]
ST = ["отобран, посыл о спросе", "отобран, другие посылы", "прошёл префильтр, не отобран", "отсечён префильтром"]
# объёмы по стратам: (фаза, статус) -> n; всего 400
ALLOC = {
    ("первые 3 часа", ST[0]): 25, ("первые 3 часа", ST[1]): 35, ("первые 3 часа", ST[2]): 20, ("первые 3 часа", ST[3]): 10,
    ("часы 3–24", ST[0]): 25, ("часы 3–24", ST[1]): 30, ("часы 3–24", ST[2]): 20, ("часы 3–24", ST[3]): 10,
    ("сутки 2–3", ST[0]): 25, ("сутки 2–3", ST[1]): 30, ("сутки 2–3", ST[2]): 20, ("сутки 2–3", ST[3]): 10,
    ("около заседаний, прочие часы", ST[0]): 10, ("около заседаний, прочие часы", ST[1]): 10,
    ("около заседаний, прочие часы", ST[2]): 5, ("около заседаний, прочие часы", ST[3]): 5,
    ("обычные дни", ST[0]): 25, ("обычные дни", ST[1]): 35, ("обычные дни", ST[2]): 35, ("обычные дни", ST[3]): 15,
}
assert sum(ALLOC.values()) == 400

idx = pd.read_parquet(REPO / "corpus_index" / "corpus_index.parquet")
lab = pd.read_parquet(REPO / "labels" / "relevant_posts_labels.parquet", columns=["channel_id", "message_id", "pred_t4"])
df = idx.merge(lab, on=["channel_id", "message_id"], how="left")
df["dt"] = pd.to_datetime(df.post_date, utc=True).dt.tz_convert(MSK)
assert len(df) == 936208, len(df)

phase = pd.Series(PH[4], index=df.index)
near = pd.Series(False, index=df.index)
for d in SCHEDULED:
    t0 = pd.Timestamp(d + " 13:30", tz=MSK)
    near |= (df.dt >= t0 - pd.Timedelta(hours=72)) & (df.dt < t0 + pd.Timedelta(hours=120))
t0 = pd.Timestamp(UNSCHEDULED[0] + " " + UNSCHEDULED[1], tz=MSK)
near |= (df.dt >= t0 - pd.Timedelta(hours=72)) & (df.dt < t0 + pd.Timedelta(hours=72))
phase[near] = PH[3]
for d in SCHEDULED:
    t0 = pd.Timestamp(d + " 13:30", tz=MSK)
    h = (df.dt - t0).dt.total_seconds() / 3600
    phase[(h >= 0) & (h < 3)] = PH[0]
    phase[(h >= 3) & (h < 24)] = PH[1]
    phase[(h >= 24) & (h < 72)] = PH[2]
df["фаза"] = phase
status = pd.Series(ST[3], index=df.index)
status[df.prefilter_pass == 1] = ST[2]
status[(df.bert_topic_any == 1) & (df.pred_t4.fillna(0) == 0)] = ST[1]
status[(df.bert_topic_any == 1) & (df.pred_t4.fillna(0) == 1)] = ST[0]
df["статус"] = status
assert int((df["статус"] == ST[0]).sum()) == 6388, int((df["статус"] == ST[0]).sum())   # все посты с меткой посыла о спросе в рамке

rng = np.random.default_rng(SEED)
rows = []
for (ph, st), n in ALLOC.items():
    pool = df[(df["фаза"] == ph) & (df["статус"] == st)]
    N = len(pool)
    take = min(n, N)
    pick = pool.iloc[rng.choice(N, size=take, replace=False)] if N > 0 else pool
    for _, r in pick.iterrows():
        rows.append({"фаза": ph, "статус": st, "channel_id": int(r.channel_id), "message_id": int(r.message_id),
                     "post_date": r.post_date, "N_страты": N, "n_страты": take, "вероятность_отбора": take / N, "вес": N / take})
out = pd.DataFrame(rows)
out = out.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
out.insert(0, "sample_id", [f"V{i+1:03d}" for i in range(len(out))])
out.to_csv(HERE / "sample_identifiers.csv", index=False, encoding="utf-8")
summary = df.groupby(["фаза", "статус"]).size().rename("N").reset_index()
summary["n"] = [ALLOC.get((a, b), 0) for a, b in zip(summary["фаза"], summary["статус"])]
summary["вес"] = summary["N"] / summary["n"].replace(0, np.nan)
summary.to_csv(HERE / "strata_summary.csv", index=False, encoding="utf-8")
assert summary["N"].sum() == 936208 and (summary["n"] > 0).all(), "каждая страта должна иметь положительный объём"
# тексты для разметчиков (непубликуемые)
texts = pq.read_table(CORPUS, columns=["channel_id", "message_id", "text"]).to_pandas()
texts["text"] = texts["text"].fillna("").astype(str)
ann_dir = HERE / "для_разметчиков"; ann_dir.mkdir(exist_ok=True)
t = out.merge(texts, on=["channel_id", "message_id"], how="left")
t[["sample_id", "text"]].to_csv(ann_dir / "тексты_для_разметки.csv", index=False, encoding="utf-8")
out[["sample_id", "channel_id", "message_id", "post_date"]].to_csv(ann_dir / "ключ_sample_id.csv", index=False, encoding="utf-8")
print(summary.to_string(index=False))
print("отобрано:", len(out), "постов;", out.sample_id.nunique(), "идентификаторов;", out[["channel_id", "message_id"]].drop_duplicates().shape[0], "уникальных постов")
