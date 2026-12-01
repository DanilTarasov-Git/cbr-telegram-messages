"""Build the dehydrated tables of data/ from the authors' private working copy of the project.

This script documents how every released table was produced. It cannot be run from the public
repository (the inputs contain post texts and are not released); it is kept for provenance.

Rules applied here:
  * no post text, text entities, web-page previews, LLM reasoning or any other text-bearing column is written;
  * only identifiers (channel_id, message_id), timestamps, counts, flags, model probabilities and labels;
  * forward source ids are kept only for forwards from channels (no user ids);
  * two derived flags (`text_in_train`) are computed from texts here, so that the train/test overlap check of
    Appendix A can be repeated without texts.

Usage (authors only):
    python -I build_release_data.py --project-root <folder with ЦБ_статья_итог, ЦБ_Telegram, ЦБ_связи_каналов> \
        --preprint-root <folder ЦБ_препринт_EN> --out <repository>/data
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

TEXT_LIKE = {"text", "text_entities", "webpage", "webpage_url", "reasoning", "direction_reasoning", "title", "author",
             "from_name", "post", "poll", "inline_bot_buttons", "file_name", "reactions", "fwd_from_name", "reply_quote"}
OWNER_GROUP_EN = {
    "анонимные": "anonymous channels",
    "частные СМИ": "private media",
    "авторские и политические": "authored and political channels",
    "государственные СМИ и органы": "state media and public bodies",
    "банки, брокеры, биржи": "banks, brokers and exchanges",
    "независимые СМИ вне РФ": "media operating from outside Russia",
    "частные финансовые проекты": "private financial projects",
}


def write(df: pd.DataFrame, path: Path, csv: bool):
    bad = TEXT_LIKE & set(df.columns)
    assert not bad, f"text-bearing columns in {path.name}: {bad}"
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path.with_suffix(".parquet"), index=False, compression="zstd")
    if csv:
        df.to_csv(path.with_suffix(".csv"), index=False, encoding="utf-8")
    print(f"{path.name}: {len(df):,} rows, {len(df.columns)} columns")


def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s).lower()).strip()


def main(a):
    P = Path(a.project_root); EN = Path(a.preprint_root); OUT = Path(a.out)
    ART = P / "ЦБ_статья_итог"
    D = ART / "2_данные"
    ATLAS = ART / "1_что_сделано_раньше" / "4_связи_каналов_окт_2026" / "результаты"
    EXT = ART / "1_что_сделано_раньше" / "5_новые_данные_и_инсайты_окт_2026" / "результаты" / "таблицы"
    BERT = P / "ЦБ_Telegram" / "1_данные" / "3_разметка_и_предсказания"

    # ---------------------------------------------------------------- corpus index (936,208 posts)
    keep = ["channel_id", "message_id", "post_date", "views", "forwards", "prefilter_pass", "topic_any", "is_econom", "bert_topic_any"]
    ci = pq.read_table(D / "корпус" / "ПОЛНЫЙ.parquet", columns=keep).to_pandas()
    write(ci, OUT / "corpus_index" / "corpus_index", csv=False)

    # ---------------------------------------------------------------- channels
    names = pq.read_table(D / "корпус" / "ПОЛНЫЙ.parquet", columns=["channel_id", "channel_name"]).to_pandas()
    nposts = names.groupby(["channel_id", "channel_name"]).size().rename("n_posts_corpus").reset_index()
    en = pd.read_csv(EN / "рисунки" / "channel_names_en.csv")
    en1 = en.drop(columns=["username", "channel_id", "subscribers_may_2026"]).drop_duplicates("name_ru")
    subs = pd.read_excel(D / "каналы" / "100subs.xlsx", sheet_name="ТОП 100", header=1)
    subs["channel_id"] = pd.to_numeric(subs.channel_id, errors="coerce").astype("Int64")
    subs.loc[subs.channel_username == "@channel_1036240821", "channel_id"] = 1036240821   # id missing in the TGStat sheet; id from the corpus
    s1 = subs.dropna(subset=["channel_id"]).drop_duplicates("channel_id").set_index("channel_id")
    att = pd.read_csv(ATLAS / "таблицы" / "14_channel_attributes.csv")[["channel_id", "username", "группа"]]
    ch = nposts.merge(en1, left_on="channel_name", right_on="name_ru", how="left").drop(columns="name_ru")
    ch = ch.rename(columns={"channel_name": "name_ru"})
    ch = ch.merge(att, on="channel_id", how="left")
    ch["username"] = ch.username.where(ch.username.isna(), "@" + ch.username.astype(str))
    ch["username"] = ch.username.fillna(ch.channel_id.map(s1.channel_username))
    ch["subscribers_may_2026"] = ch.channel_id.map(s1.subscriber_count).astype("Int64")
    ch = ch.rename(columns={"группа": "owner_group_ru"})
    ch["owner_group_en"] = ch.owner_group_ru.map(OWNER_GROUP_EN)
    ch["in_corpus"] = True
    # channels of the May 2026 list that are not in the corpus (dumps empty or outside the 95)
    extra = subs[~subs.channel_id.isin(ch.channel_id)][["channel_username", "channel_id", "channel_name", "subscriber_count"]]
    extra = extra.rename(columns={"channel_username": "username", "channel_name": "name_ru", "subscriber_count": "subscribers_may_2026"})
    extra["in_corpus"] = False; extra["n_posts_corpus"] = 0
    cols = ["channel_id", "username", "name_ru", "name_en", "gloss_en", "type_ru", "type_en", "owner_group_ru", "owner_group_en",
            "subscribers_may_2026", "n_posts_corpus", "in_corpus", "figure_marker"]  # designation column not released (v5)
    ch = pd.concat([ch, extra], ignore_index=True)[cols].sort_values(["in_corpus", "type_en", "name_en"], ascending=[False, True, True])
    ch.to_csv(OUT / "channels.csv", index=False, encoding="utf-8")
    print("channels.csv:", len(ch), "rows,", int(ch.in_corpus.sum()), "in corpus")

    # ---------------------------------------------------------------- labels of the 32,573 relevant posts
    T = [f"t{i}" for i in range(1, 6)]
    keep = (["post_uid", "channel_id", "channel_name", "message_id", "post_date", "views", "forwards"]
            + [f"prob_{t}" for t in T] + [f"pred_{t}" for t in T] + ["bert_topic_any"]
            + [f"{t}_direction_pred" for t in T] + [f"{t}_prob_plus" for t in T])
    lab = pq.read_table(D / "корпус" / "preds.parquet", columns=keep).to_pandas()
    write(lab, OUT / "labels" / "relevant_posts_labels", csv=True)   # about 6 MB as CSV: kept because it is the main label table

    # ---------------------------------------------------------------- reference sample (5,257 posts)
    keep = ["channel_id", "message_id", "post_date", "source", "annotated"] + [f"{t}_relevant" for t in T] + ["relevant"] + [f"{t}_direction" for t in T]
    g = pq.read_table(D / "эталон_разметки" / "annotated_direct_revised.parquet", columns=keep).to_pandas()
    write(g, OUT / "labels" / "reference_sample_labels", csv=True)

    # ---------------------------------------------------------------- topic-model split (66,180 posts) with the overlap flag
    base = BERT / "3_корпуса_для_BERT" / "bert_corpus_v3_revised_t1t4"
    cols = ["channel_id", "message_id", "post_date", "source", "annotated"] + [f"{t}_relevant" for t in T] + ["relevant"]
    tr = pq.read_table(base / "corpus_train.parquet", columns=cols + ["text"]).to_pandas()
    te = pq.read_table(base / "corpus_test.parquet", columns=cols + ["text"]).to_pandas()
    trn = set(tr.text.fillna("").map(norm))
    te_norm = te.text.fillna("").map(norm)
    te["text_in_train"] = te_norm.isin(trn) & te_norm.str.len().gt(0)
    tr["text_in_train"] = pd.NA
    tr["split"] = "train"; te["split"] = "test"
    sp = pd.concat([tr, te], ignore_index=True).drop(columns="text")
    sp["text_in_train"] = sp.text_in_train.astype("boolean")
    write(sp[["split"] + cols + ["text_in_train"]], OUT / "labels" / "topic_model_split", csv=False)

    # ---------------------------------------------------------------- topic-stage predictions on the 4,280 test candidates
    can_f = BERT / "4_предсказания_BERT" / "на_тестовых_кандидатах" / "bert_candidates_topic_predictions_optimum.parquet"
    cc = (["channel_id", "message_id", "post_date", "prefilter_topic_any", "prefilter_nbp", "prefilter_is_econom", "prefilter_union",
           "source", "annotated", "relevant"] + [f"{t}_relevant" for t in T] + [f"prob_{t}" for t in T] + [f"pred_{t}" for t in T]
          + ["bert_topic_any"])
    can = pq.read_table(can_f, columns=cc + ["text"]).to_pandas()
    can["text_in_train"] = can.text.fillna("").map(norm).isin(trn)
    write(can.drop(columns="text"), OUT / "labels" / "topic_test_candidates_predictions", csv=True)

    # ---------------------------------------------------------------- direction-model split (3,433 posts)
    dbase = BERT / "3_корпуса_для_BERT" / "bert_direction_corpus"
    dcols = ["channel_id", "message_id", "post_date", "source"] + [f"{t}_relevant" for t in T] + [f"{t}_direction" for t in T]
    dtr = pq.read_table(dbase / "direction_train.parquet", columns=dcols).to_pandas(); dtr.insert(0, "split", "train")
    dte = pq.read_table(dbase / "direction_test.parquet", columns=dcols).to_pandas(); dte.insert(0, "split", "test")
    write(pd.concat([dtr, dte], ignore_index=True), OUT / "labels" / "direction_model_split", csv=True)

    # ---------------------------------------------------------------- links
    raw = pq.read_table(ATLAS / "промежуточные" / "поля_сырья.parquet",
                        columns=["channel_id", "message_id", "date", "views", "fwd", "fwd_from_type", "fwd_from_id", "fwd_channel_post"]).to_pandas()
    raw = raw[raw.fwd].copy()                                    # only messages with a forward header
    raw.loc[raw.fwd_from_type != "channel", ["fwd_from_id", "fwd_channel_post"]] = np.nan
    write(raw, OUT / "links" / "forward_headers", csv=False)
    fp = pd.read_parquet(ATLAS / "связи" / "пересылки_посты.parquet").drop(columns=["fwd_from_name"])
    write(fp, OUT / "links" / "forwards_posts", csv=False)
    cp = pd.read_parquet(ATLAS / "связи" / "копии_посты.parquet")
    write(cp, OUT / "links" / "copies_posts", csv=False)
    for f, name in [("пересылки_рёбра.csv", "forwards_edges.csv"), ("копии_рёбра.csv", "copies_edges.csv")]:
        shutil.copyfile(ATLAS / "связи" / f, OUT / "links" / name)

    # ---------------------------------------------------------------- results tables
    for f in sorted((ART / "результаты" / "таблицы").iterdir()):
        if f.suffix in (".csv", ".npz"):
            shutil.copyfile(f, OUT / "tables" / "paper" / f.name)
    for f in sorted((EN / "результаты").glob("*.csv")):
        shutil.copyfile(f, OUT / "tables" / "preprint_en" / f.name)
    shutil.copyfile(ART / "статья_v2_стиль_курсовой" / "рисунки" / "fig03_net_tone_data.csv",
                    OUT / "tables" / "figure_inputs" / "fig03_net_tone_data.csv")
    hv = ART / "1_что_сделано_раньше" / "2_анализ_июнь_2026" / "4_результаты" / "хоукс_v2"
    for f in ["h2_rank_all_k40_2comp.csv", "h2_alpha_fast_all_k40_2comp.npy", "h2_alpha_slow_all_k40_2comp.npy", "h2_summary_all_k40_2comp.json"]:
        shutil.copyfile(hv / f, OUT / "tables" / "figure_inputs" / "hawkes_k40" / f)

    # ---------------------------------------------------------------- number registries (every number of the paper with its script)
    for src, dst in [(ART / "результаты" / "реестр", OUT / "registry" / "paper"), (EN / "результаты" / "реестр", OUT / "registry" / "preprint_en")]:
        dst.mkdir(parents=True, exist_ok=True)
        for f in sorted(src.glob("*.jsonl")):
            if f.name != "все.jsonl":
                shutil.copyfile(f, dst / f.name)

    # ---------------------------------------------------------------- public macro series (no survey micro files)
    for f in ["10_key_rate_daily.csv", "11_cbr_calendar_window.csv", "10_rosstat_cpi_monthly.csv",
              "10_enterprise_monitoring_monthly.csv", "10_ofz_in_breakeven_inflation_daily.csv", "10_inflation_yoy_and_rate_monthly.csv",
              "10_rosstat_weekly_prices_by_good.csv",
              # derived monthly aggregates of the inFOM survey (not the survey workbooks themselves)
              "10_infom_long_series_monthly.csv", "10_infom_noticed_price_rises_by_good.csv"]:
        shutil.copyfile(EXT / f, OUT / "external" / f)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project-root", required=True)
    ap.add_argument("--preprint-root", required=True)
    ap.add_argument("--out", required=True)
    main(ap.parse_args())
