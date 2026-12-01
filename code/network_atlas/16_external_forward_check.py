"""Шаг 16. Внешняя проверка графа пересылок по открытому датасету Kyrychenko (Zenodo 16949193).

Файл post_fwd.csv: id (номер поста), peer_id (канал-получатель), fwd_from_channel_id,
fwd_from_channel_post — 18,2 млн пересланных постов, собранных независимо от нашего дампа.
Читается потоково (chunksize), берутся только строки, где получатель — один из 95 каналов.

Проверки:
  1. По совпадающим постам (тот же канал-получатель и номер поста в нашем окне): совпадает ли
     канал-источник и номер исходного поста (должно быть близко к 100 %, иначе ошибка в данных).
  2. Полнота: какую долю наших пересылок датасет вообще содержит (он покрывает не все каналы
     и не весь период) и есть ли у него пересылки, которых нет у нас.
  3. Сравнение рёбер внутри сотни: Жаккар множеств рёбер и корреляция весов по общему периоду.

Выход: результаты/таблицы/16_external_forward_check.csv (+ по каналам)
"""
from __future__ import annotations

import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import spearmanr

from common import EXT, FULL, LINKS, TAB, fmt, log, register, reset_registry_for

SCRIPT = "16_external_forward_check.py"
PATH = EXT / "zenodo_kyrychenko_2025" / "post_fwd.csv"


def main():
    reset_registry_for(SCRIPT)
    if not PATH.exists():
        log("нет файла post_fwd.csv, проверка пропущена")
        return
    full = pq.read_table(FULL, columns=["channel_id", "channel_name", "message_id"]).to_pandas()
    core = set(full.channel_id)
    names = dict(zip(full.channel_id, full.channel_name))
    names[1059815658] = "Лентач (@lentachold)"
    names[1060302681] = "Лентач (@oldlentach)"
    parts = []
    n_total = 0
    for ch in pd.read_csv(PATH, chunksize=2_000_000, dtype={"id": "int64", "peer_id": "int64", "fwd_from_channel_id": "float64", "fwd_from_channel_post": "float64"}):
        n_total += len(ch)
        parts.append(ch[ch.peer_id.isin(core)])
    K = pd.concat(parts, ignore_index=True)
    log(f"строк в датасете {fmt(n_total)}, с получателем из сотни {fmt(len(K))}, каналов-получателей {K.peer_id.nunique()}")
    K = K.rename(columns={"peer_id": "dst_id", "id": "dst_message_id", "fwd_from_channel_id": "k_src_id", "fwd_from_channel_post": "k_src_post"})
    # наши пересылки
    F = pd.read_parquet(LINKS / "пересылки_посты.parquet", columns=["src_id", "src_message_id", "dst_id", "dst_message_id", "src_in_core", "dst_time"])
    # ограничим датасет нашим окном: посты получателя, которые есть в корпусе (любые, не только пересылки)
    inwin = K.merge(full[["channel_id", "message_id"]].rename(columns={"channel_id": "dst_id", "message_id": "dst_message_id"}), on=["dst_id", "dst_message_id"])
    M = inwin.merge(F, on=["dst_id", "dst_message_id"], how="outer", indicator=True)
    both = M[M._merge == "both"]
    same_src = (both.k_src_id == both.src_id)
    same_post = (both.k_src_post == both.src_message_id)
    only_k = M[M._merge == "left_only"]
    only_f = M[M._merge == "right_only"]
    # только наши — но у каналов, которые датасет вообще покрывает в окне
    covered = set(inwin.dst_id)
    only_f_cov = only_f[only_f.dst_id.isin(covered)]
    rows = [
        dict(показатель="строк датасета с получателем из сотни", значение=len(K)),
        dict(показатель="из них пост есть в нашем корпусе (окно и канал)", значение=len(inwin)),
        dict(показатель="каналов сотни, по которым датасет содержит пересылки в окне", значение=len(covered)),
        dict(показатель="совпадающих постов-пересылок (есть и у нас, и в датасете)", значение=len(both)),
        dict(показатель="из них совпал канал-источник", значение=int(same_src.sum())),
        dict(показатель="из них совпал и номер исходного поста", значение=int((same_src & same_post).sum())),
        dict(показатель="пересылки в датасете, которых нет у нас (пост в корпусе есть)", значение=len(only_k)),
        dict(показатель="наши пересылки, которых нет в датасете, по покрытым каналам", значение=len(only_f_cov)),
        dict(показатель="наши пересылки всего по покрытым каналам", значение=int(F.dst_id.isin(covered).sum())),
    ]
    # рёбра внутри сотни по покрытым получателям
    Fe = F[F.src_in_core & F.dst_id.isin(covered)].groupby(["src_id", "dst_id"]).size()
    Ke = inwin[inwin.k_src_id.isin(core)].groupby(["k_src_id", "dst_id"]).size()
    Ke.index = Ke.index.set_names(["src_id", "dst_id"])
    Ke.index = pd.MultiIndex.from_tuples([(int(a), int(b)) for a, b in Ke.index], names=["src_id", "dst_id"])
    ea, eb = set(Fe.index), set(Ke.index)
    inter = ea & eb
    jac = len(inter) / len(ea | eb) if (ea | eb) else float("nan")
    rho = spearmanr([Fe[e] for e in inter], [Ke[e] for e in inter]).correlation if len(inter) >= 5 else float("nan")
    rows += [dict(показатель="рёбер внутри сотни у нас (покрытые получатели)", значение=len(ea)), dict(показатель="рёбер внутри сотни в датасете", значение=len(eb)),
             dict(показатель="общих рёбер", значение=len(inter)), dict(показатель="Жаккар рёбер", значение=jac), dict(показатель="Спирмен весов общих рёбер", значение=rho)]
    R = pd.DataFrame(rows)
    R.to_csv(TAB / "16_external_forward_check.csv", index=False)
    byc = pd.DataFrame({"канал": [names[c] for c in covered], "в_датасете": [int((inwin.dst_id == c).sum()) for c in covered], "у_нас": [int((F.dst_id == c).sum()) for c in covered], "совпало": [int((both.dst_id == c).sum()) for c in covered]}).sort_values("в_датасете", ascending=False)
    byc.to_csv(TAB / "16_внешняя_проверка_по_каналам.csv", index=False)
    register(SCRIPT, "файл", TAB / "16_external_forward_check.csv", "сверка наших пересылок с независимым датасетом Kyrychenko")
    register(SCRIPT, "файл", TAB / "16_внешняя_проверка_по_каналам.csv", "сверка по каналам-получателям")
    for r in R.itertuples():
        register(SCRIPT, "число", TAB / "16_external_forward_check.csv", r.показатель, float(r.значение) if isinstance(r.значение, float) else int(r.значение))
    log(R.to_string())


if __name__ == "__main__":
    main()
