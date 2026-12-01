"""Write data/DATA_DICTIONARY.md and codebook/COLUMN_DICTIONARY.md (identical) from the released files.

Every column of every released table must have an English description here; the script stops if one is missing,
so the dictionary cannot silently fall behind the data. Run from the repository root:
    python -I code/dehydrate/make_data_dictionary.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"
T = "t1…t5 stand for the five messages: t1 rate high for long, t2 4% target stays, t3 saving pays, t4 demand-driven inflation, t5 end of subsidized mortgages"

# ---------------------------------------------------------------- shared column meanings
COMMON = {
    "channel_id": "Telegram channel id (positive form, without the -100 prefix)",
    "message_id": "Telegram message id within the channel; (channel_id, message_id) identifies a post",
    "post_uid": "post identifier \"<channel_id>_<message_id>\"",
    "post_date": "publication time, ISO 8601, UTC",
    "channel_name": "channel title in Russian as of the collection (English names: data/channels.csv)",
    "views": "recorded view count at collection time (June 2026); not unique readers",
    "forwards": "Telegram's forward counter of the post at collection time",
    "date": "publication time, ISO 8601, UTC",
    "source": "labelling slice the post comes from: dec15 (around the 15 Dec 2023 meeting), 5days / 7days / 7days2 (±5 or ±7 days around other meetings and probe dates), apr26 (around the 26 Apr 2024 meeting)",
    "annotated": "True if the post was labelled for relevance by a language model; False = weak negative (rejected by the pre-filter, relevance 0 by construction)",
    "relevant": "1 if the post carries at least one of the five messages (reference labels)",
    "split": "train or test part of the declared split",
    "text_in_train": "True if the post's text (lower-cased, whitespace collapsed) also occurs verbatim in the training part; computed from texts before release; empty for training rows",
    "month": "calendar month, Moscow time (YYYY-MM)",
    "theme": "message key t1…t5",
    "посыл": "message key t1…t5 (or 'все' = all messages)",
    "канал": "channel title (Russian)",
    "тип": "channel type (Russian): агентства и СМИ = news agencies and major media; финансовые = financial; банковские = banks and brokers; политические = political and opinion; криптовалютные = crypto; официальные = official",
    "контур": "network group (Russian): банки, брокеры и РБК = banks, brokers and the RBC group; сетка взаимных копий = the mutual-copy cluster; агентства и СМИ = news agencies and major media; политические = political and opinion; прочие финансовые и крипто = other financial and crypto; Банк России = the Bank of Russia's own channel",
    "подписчики": "subscribers, May 2026 (TGStat)",
    "пар": "number of post-message pairs",
    "постов": "number of posts",
    "заседание": "meeting date (YYYY-MM-DD) or, in 03_days_and_background, True on meeting days",
    "час_от_релиза": "hour relative to the press release (0 = first hour)",
    "фон": "same-weekday, same-hour background: mean count outside ±3 days of any meeting",
    "просмотров": "sum of views",
    "p": "p-value",
    "спирмен": "Spearman rank correlation",
    "эхо": "echo: share of pairs towards the message (0–1)",
    "берёт": "receiving channel (takes posts)",
    "у_кого": "source channel",
    "модель": "fitted excitation α (fast + slow) from the source to the receiver (Hawkes model)",
    "src_id": "source channel id", "dst_id": "receiving channel id",
    "src_name": "source channel title", "dst_name": "receiving channel title",
    "src": "source channel id", "n": "number of links (forwards or copies) from source to receiver",
    "t1": "value for message t1", "t2": "value for message t2", "t3": "value for message t3", "t4": "value for message t4", "t5": "value for message t5",
}
for t in ["t1", "t2", "t3", "t4", "t5"]:
    COMMON[f"prob_{t}"] = f"topic model probability that the post carries message {t}"
    COMMON[f"pred_{t}"] = f"1 if prob_{t} ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95)"
    COMMON[f"{t}_direction_pred"] = f"direction model label for message {t}: '+' towards, '-' against; empty if pred_{t} = 0"
    COMMON[f"{t}_prob_plus"] = f"direction model probability of 'towards' for message {t}"
    COMMON[f"{t}_relevant"] = f"reference (language-model) label: post carries message {t}"
    COMMON[f"{t}_direction"] = f"reference (language-model) direction for message {t}: '+', '-' or empty"
COMMON["bert_topic_any"] = "1 if the topic model assigns at least one message (the post is in the 32,573 relevant posts)"

TABLES: dict[str, tuple[str, dict]] = {
    # ------------------------------------------------------------ core
    "channels.csv": ("The 95 channels of the corpus (one row per channel id; Lentach has two ids) and ten channels of the May 2026 list that are not in the corpus (in_corpus = False).", {
        "username": "public @username (May 2026)", "name_ru": "channel title in Russian", "name_en": "English name used in the paper (glossary rules)",
        "gloss_en": "translation of a meaningful title, given at first mention", "type_ru": "channel type (Russian)", "type_en": "channel type: news agencies and major media; financial; banks and brokers; political and opinion; crypto; official",
        "owner_group_ru": "owner group (Russian), from public sources", "owner_group_en": "owner group: state media and public bodies; private media; media operating from outside Russia; banks, brokers and exchanges; authored and political channels; private financial projects; anonymous channels",
        "subscribers_may_2026": "subscribers on 26 May 2026 (TGStat); empty if not available", "n_posts_corpus": "posts of the channel in the corpus",
        "in_corpus": "True for the 95 channels of the corpus",
        "figure_marker": "asterisk used on Figures 6 and 8 for designated outlets"}),
    "corpus_index/corpus_index.parquet": ("All 936,208 posts of the 95 channels, 1 June 2023 – 31 August 2024 (UTC bounds), without texts.", {
        "prefilter_pass": "1 if the cheap pre-filter passed the post to the topic model (topic_any OR is_econom)",
        "topic_any": "1 if the re-implemented Polekhina–Guseva rubric classifier assigned any rubric", "is_econom": "1 if the economic-news classifier marked the post as economic"}),
    "labels/relevant_posts_labels.parquet": (f"The 32,573 posts with at least one message (topic model), with topic probabilities and direction labels. {T}.", {}),
    "labels/reference_sample_labels.parquet": ("The 5,257-post reference sample: language-model relevance and direction labels after the revision of t1 and t4 (silver labels, not human ground truth).", {}),
    "labels/topic_model_split.parquet": ("The 66,180-post training corpus of the topic model with its declared train/test split (20% test, stratified by the label combination, seed 42).", {}),
    "labels/topic_test_candidates_predictions.parquet": ("Topic-model predictions on the 4,280 test posts passed by the pre-filter (Table A2 of the paper).", {
        "prefilter_topic_any": "pre-filter: any rubric of the rubric classifier", "prefilter_nbp": "pre-filter: the rubric 'НБП' (national payment system) of the rubric classifier",
        "prefilter_is_econom": "pre-filter: economic-news classifier", "prefilter_union": "pre-filter decision (union)"}),
    "labels/direction_model_split.parquet": ("Posts of the direction model's training data with the declared train/test split (the validation pairs were split off the training part inside the notebook).", {}),
    "links/forward_headers.parquet": ("Forward headers of the 60,618 posts that carry one, from the raw Telethon dump (source ids only for forwards from channels).", {
        "fwd": "True: the message carries a forward header", "fwd_from_type": "'channel' if the forward source is a channel; empty otherwise (source not disclosed)",
        "fwd_from_id": "source channel id (channels only)", "fwd_channel_post": "message id of the source post in the source channel"}),
    "links/forwards_posts.parquet": ("Post-level forwards from channels (network atlas): one row per forwarded post.", {
        "self_forward": "True if a channel forwards its own post", "src_username": "source channel username", "src_in_core": "True if the source is one of the 95 channels",
        "dst_username_file": "username of the receiving channel (dump file name)", "dst_message_id": "forwarding post id", "src_message_id": "source post id", "src_time": "source post time (UTC)",
        "dst_time": "forwarding post time (UTC)", "lag_hours": "delay in hours", "quarter": "calendar quarter of the receiving post",
        "dst_prefilter": "pre-filter flag of the receiving post", "dst_cbr_topic": "1 if the receiving post carries a message (topic model)",
        "dst_cbr_labels": "messages of the receiving post (comma-separated t1…t5)", "src_post_in_corpus": "True if the source post is in the corpus",
        "src_prefilter": "pre-filter flag of the source post", "src_cbr_topic": "1 if the source post carries a message", "src_cbr_labels": "messages of the source post"}),
    "links/copies_posts.parquet": ("Post-level text reuse between the 95 channels (network atlas): verbatim copies (identical normalised text of at least 12 words within seven days, no forward header) and near copies (at least 20 words, word-trigram Jaccard ≥ 0.5). Texts were used only to detect the pairs.", {
        "kind": "дословно = verbatim copy; близко = near copy", "src_message_id": "earlier post", "dst_message_id": "later post",
        "src_time": "time of the earlier post (UTC)", "dst_time": "time of the later post (UTC)", "lag_hours": "delay in hours", "n_words": "words in the copied text",
        "jaccard": "word-trigram Jaccard similarity", "cluster": "id of the group of identical texts", "cluster_size": "channels in the group",
        "common_source": "True if the same text appeared in three or more channels within two minutes (shared-source cluster; excluded from links in the paper)",
        "first_in_cluster": "True for the earliest post of the group", "src_cbr_topic": "1 if the earlier post carries a message", "src_cbr_labels": "messages of the earlier post",
        "dst_cbr_topic": "1 if the later post carries a message", "dst_cbr_labels": "messages of the later post", "quarter": "calendar quarter"}),
    "links/forwards_edges.csv": ("Channel-level forward edges (atlas), including sources outside the 95 channels.", {
        "src_username": "source username", "src_in_core": "source among the 95 channels", "views_sum": "sum of views of the forwarding posts",
        "views_median": "median views", "lag_median_h": "median delay, hours", "lag_p10_h": "10th percentile of the delay, hours",
        "share_dst_cbr": "share of forwarding posts that carry a message", "n_dst_cbr": "forwarding posts that carry a message",
        "first": "first forward (UTC)", "last": "last forward (UTC)", "n_quarters": "quarters with at least one forward",
        "n_2023Q2": "forwards in 2023Q2", "n_2023Q3": "forwards in 2023Q3", "n_2023Q4": "forwards in 2023Q4", "n_2024Q1": "forwards in 2024Q1", "n_2024Q2": "forwards in 2024Q2", "n_2024Q3": "forwards in 2024Q3"}),
    "links/copies_edges.csv": ("Channel-level copy edges between the 95 channels (atlas).", {
        "n_exact": "verbatim copies", "n_near": "near copies", "n_common_source": "pairs inside shared-source clusters", "views_sum": "sum of views of the later posts",
        "views_median": "median views", "lag_median_h": "median delay, hours", "share_dst_cbr": "share of later posts that carry a message",
        "n_quarters": "quarters with at least one copy", "n_2023Q2": "copies in 2023Q2", "n_2023Q3": "copies in 2023Q3", "n_2023Q4": "copies in 2023Q4",
        "n_2024Q1": "copies in 2024Q1", "n_2024Q2": "copies in 2024Q2", "n_2024Q3": "copies in 2024Q3"}),
    # ------------------------------------------------------------ public series
    "external/10_key_rate_daily.csv": ("Bank of Russia key rate, daily (cbr.ru).", {"дата": "date", "ставка": "key rate, % per year"}),
    "external/11_cbr_calendar_window.csv": ("Bank of Russia publications in the window (press releases, speeches, interviews, statements), from the cbr.ru events feed; used to classify spike days.", {
        "doc_htm": "cbr.ru document id", "DT": "event date", "dateupdate": "publication time", "TBLType": "cbr.ru feed type", "type_query": "cbr.ru feed type code",
        "name_doc": "title of the publication (Russian, public)", "Important": "cbr.ru 'important' flag", "Video": "cbr.ru video flag", "url": "link",
        "дата": "date", "категория": "category assigned by the authors (press release, speech, interview, summary of the key-rate discussion, material on monetary policy and prices, ...)",
        "про_дкп": "1 if the publication concerns monetary policy or prices (authors' coding)"}),
    "external/10_rosstat_cpi_monthly.csv": ("Rosstat consumer price index, month on month (previous month = 100).", {"месяц": "month", "ипц_мм_все_товары_и_услуги": "CPI, all goods and services",
        "ипц_мм_непродовольственные": "CPI, non-food goods", "ипц_мм_продовольственные": "CPI, food", "ипц_мм_услуги": "CPI, services"}),
    "external/10_enterprise_monitoring_monthly.csv": ("Bank of Russia enterprise monitoring: firms' price expectations and business climate.", {"месяц": "month",
        "мп_всего_ценовые_ожидания_баланс": "price expectations balance, all firms", "мп_всего_ожидаемый_рост_цен_3м": "expected price growth over 3 months, all firms",
        "мп_всего_индикатор_бизнес_климата": "business climate indicator, all firms", "мп_розница_ценовые_ожидания_баланс": "price expectations balance, retail",
        "мп_розница_ожидаемый_рост_цен_3м": "expected price growth over 3 months, retail", "мп_розница_индикатор_бизнес_климата": "business climate indicator, retail"}),
    "external/10_ofz_in_breakeven_inflation_daily.csv": ("Breakeven inflation from inflation-linked government bonds (OFZ-IN), daily.", {"дата": "date",
        "вменённая_инфляция_52002": "breakeven inflation, OFZ-IN 52002", "вменённая_инфляция_52003": "breakeven inflation, OFZ-IN 52003",
        "вменённая_инфляция_52004": "breakeven inflation, OFZ-IN 52004", "вменённая_инфляция_средняя": "mean of the three"}),
    "external/10_inflation_yoy_and_rate_monthly.csv": ("Annual inflation, key rate and target, monthly.", {"месяц": "month", "ключевая_ставка": "key rate, %", "инфляция_гг": "inflation, % year on year", "цель": "inflation target, %"}),
    "external/10_rosstat_weekly_prices_by_good.csv": ("Rosstat weekly average consumer prices by good (used for eggs).", {"дата": "date", "товар": "good (Rosstat name)", "средняя_цена_руб": "average price, roubles"}),
    "external/10_infom_long_series_monthly.csv": ("Monthly aggregates of the inFOM household survey published by the Bank of Russia (derived series; the survey workbooks themselves are not redistributed).", {
        "месяц": "month", "инфом_наблюдаемая": "median perceived inflation, past 12 months, %", "инфом_ожидаемая": "median expected inflation, next 12 months, %",
        "инфом_наблюдаемая_со_сбережениями": "perceived inflation, respondents with savings", "инфом_наблюдаемая_без_сбережений": "perceived inflation, respondents without savings",
        "инфом_ожидаемая_со_сбережениями": "expected inflation, respondents with savings", "инфом_ожидаемая_без_сбережений": "expected inflation, respondents without savings",
        "инфом_ожидаемая_5_лет": "expected inflation, 5 years", "инфом_ипн": "consumer sentiment index", "инфом_индекс_ожиданий": "expectations index",
        "инфом_индекс_текущего_состояния": "current conditions index", "инфом_доверяют_банку_россии": "trust the Bank of Russia, %", "инфом_не_доверяют_банку_россии": "do not trust the Bank of Russia, %",
        "инфом_источник_сми_интернет_для_оценки_инфляции": "use media and the internet to judge inflation, %", "инфом_учитывают_сообщения_сми_о_росте_цен": "take media reports of price rises into account, %"}),
    "external/10_infom_noticed_price_rises_by_good.csv": ("inFOM survey: share of respondents who noticed a marked price rise, by good (derived aggregates).", {
        "месяц": "month", "товар_или_услуга": "good or service (Russian)", "доля_заметивших_рост_процент": "share noticing a marked rise, %"}),
    # ------------------------------------------------------------ figure inputs
    "tables/figure_inputs/fig03_net_tone_data.csv": ("Net tone by message, 21-day rolling window (Figure 3).", {"Unnamed: 0": "date (first, unnamed column)"}),
    "tables/figure_inputs/hawkes_k40/h2_rank_all_k40_2comp.csv": ("June 2026 estimates of the 40-channel two-kernel Hawkes model (Figure 8): channel summary. The matrices are in the .npy files next to it (40 × 40, rows = receiving channel, columns = source channel, channels in sorted order of the names in this table).", {
        "channel": "channel title", "posts": "events (relevant posts)", "subs": "subscribers (June 2026 source; may differ from channels.csv)", "mean_views": "mean views",
        "mu": "baseline intensity", "out_slow": "column sum of the slow matrix (off-diagonal)", "out_fast": "column sum of the fast matrix", "in_slow": "row sum of the slow matrix",
        "in_fast": "row sum of the fast matrix", "gamma_cb": "weight of the meeting kernel", "eig_slow": "eigenvector centrality in the slow matrix"}),
    "tables/figure_inputs/hawkes_k40/events_full.parquet": ("June 2026 event table of relevant posts used by the 40-channel Hawkes estimation (identifiers, times, labels; no texts).", {
        "dt": "time (Moscow)", "t_days": "days since the first event", "reactions_total": "reactions at collection", "has_reactions": "reactions enabled",
        "forwarded_from_id": "forward source id from the exported corpus (mostly empty)", "subscriber_count": "subscribers (June 2026 source)",
        "dt_naive": "time without time zone", "days_from_meeting": "days from the nearest meeting", "is_meeting_day": "1 on meeting days",
        **{f"{t}_prob_minus": f"direction model probability of 'against' for {t}" for t in ["t1", "t2", "t3", "t4", "t5"]},
        **{f"{t}_direction_margin_abs": f"|prob_plus − prob_minus| for {t}" for t in ["t1", "t2", "t3", "t4", "t5"]}}),
}

# ------------------------------------------------------------ results tables of the paper (Russian column names kept: the scripts read them)
PAPER = {
    "01_posts_by_threshold.csv": ("Posts per message at alternative thresholds.", {"порог": "threshold"}),
    "01_channel_types_corpus.csv": ("Corpus by channel type.", {"каналов": "channels", "просмотров": "views", "доля_постов_%": "share of posts, %", "доля_просмотров_%": "share of views, %"}),
    "02_echo_by_month.csv": ("Echo by message and month.", {}),
    "02_echo_by_message.csv": ("Echo by message (Table 1, Figure 2) with robustness checks.", {"имя": "short Russian name", "доля_пар_%": "share of all pairs, %", "доля_просмотров_%": "share of views, %",
        "эхо_посты_%": "echo by pairs, %", "ниж_%": "lower bound, channel bootstrap 95%", "верх_%": "upper bound", "эхо_просмотры_%": "echo weighted by views, %",
        "эхо_уверенные_%": "echo among confident pairs (|2p−1| ≥ 0.5), %", "уверенных_пар": "confident pairs", "эхо_поправка_%": "echo corrected for direction-model error (Rogan–Gladen), %",
        "эхо_порог95_%": "echo at topic threshold ≥ 0.95, %", "эхо_порог99_%": "echo at threshold 0.99, %", "макс_сдвиг_без_канала_пп": "largest shift when one channel is dropped, pp",
        "макс_сдвиг_без_канала_просм_пп": "same, view-weighted", "макс_сдвиг_без_месяца_пп": "largest shift when one month is dropped, pp", "разница_просм_минус_посты_пп": "view-weighted minus unweighted echo, pp"}),
    "03_days_and_background.csv": ("Daily relevant posts relative to the same-weekday background (spike days).", {"день": "day", "n": "relevant posts", "wd": "weekday (0 = Monday)", "near": "within ±3 days of a meeting",
        "к_фону": "ratio to the same-weekday median outside meeting windows", "коммуникация": "day of other monetary-policy communication", "любой_материал_цб": "day with any Bank of Russia material on policy or prices", "обычный": "no meeting and no material"}),
    "03_bank_of_russia_channel_reaction.csv": ("Relevant posts of other channels within three hours after posts of the Bank of Russia's channel (needs texts to rebuild).", {"dt": "post time", "про_дкп": "post is about monetary policy (dictionary)",
        "день_заседания": "meeting day", "наблюдаемо": "observed relevant posts", "ожидаемо": "expected from the background", "отношение": "observed / expected"}),
    "03_first_posts.csv": ("First posts after each release by channel.", {"минут": "minutes after the release"}),
    "03_placebo_tone_gap.csv": ("Gap in echo between the first hours and days 2–3, with the random-Friday placebo.", {"разрыв_пп": "gap, pp", "плацебо_медиана_пп": "placebo median, pp", "плацебо_95_пп": "placebo 95th percentile, pp"}),
    "03_hourly_profile.csv": ("Hourly profile around the release, calendar hours (the version used in the Russian edition).", {}),
    "03_hourly_profile_by_meeting.csv": ("Same, by meeting.", {}),
    "03_echo_by_phase.csv": ("Echo by phase after the release.", {"фаза": "phase (first 3 hours, rest of day 1, days 2–3, ...)", "эхо_%": "echo, %", "эхо_просм_%": "view-weighted echo, %",
        "доля_агентств_%": "share of pairs from news agencies and major media, %", "доля_финансовых_%": "share from financial channels, %", "доля_политических_%": "share from political and opinion channels, %"}),
    "05_channel_clusters.csv": ("Network group of each channel.", {}),
    "05_copies_edges_panel.csv": ("Copy edges between the 95 channels (shared-source clusters excluded).", {}),
    "05_sign_flips.csv": ("Sign flips along links: share of linked pairs whose direction differs, with a permutation null.", {"связанных_пар": "linked pairs", "переворотов_%": "flips, %",
        "нуль_%": "null mean, %", "нуль_25_%": "null 2.5th percentile, %", "p_меньше": "p-value (fewer flips than null)", "переворотов_пересылка_%": "flips among forwards, %",
        "переворотов_дословная копия_%": "flips among verbatim copies, %", "переворотов_близкая копия_%": "flips among near copies, %"}),
    "05_forwards_edges_panel.csv": ("Forward edges between the 95 channels.", {"channel_id": "receiving channel id"}),
    "05_messages_by_cluster.csv": ("Messages by network group.", {"доля_пар_%": "share of pairs, %", "доля_просмотров_%": "share of views, %", "эхо_%": "echo, %"}),
    "05_messages_by_cluster_links.csv": ("Messages in forwarded and copied posts by the source's network group (Figure 7).", {"контур_источника": "source's network group",
        "доля_производных_%": "share of derived posts, %", "доля_просмотров_производных_%": "share of their views, %", "внутри_контура_%": "share within the same group, %"}),
    "05_channel_network_weight.csv": ("Out-weight of each channel in the observed network.", {"пересылают": "forwards taken by others", "копируют": "copies taken by others"}),
    "05_nodes.csv": ("Nodes of Figure 6.", {}),
    "06_channels_model_and_network.csv": ("Hawkes model versus observed network, 25 channels.", {"влияние_модели": "fitted excitation per source post (column sum without diagonal)",
        "исходящий_сетевой_вес": "observed out-weight (forwards + copies)", "ранг_модели": "rank by the model", "ранг_сети": "rank by the network", "gamma_заседания": "weight of the meeting kernel"}),
    "06_pairs_model_and_network.csv": ("Channel pairs: model excitation versus network links.", {"сеть": "observed links", "тип_берёт": "type of the receiving channel", "тип_у_кого": "type of the source channel"}),
    "06_hawkes_parameters.npz": ("Saved Hawkes parameters: af, as_ (fast and slow 25 × 25 matrices, rows = receiver, columns = source), mu, gamma, chans (channel ids in matrix order).", {}),
    "06_hawkes_event_decomposition.csv": ("Decomposition of each event's intensity.", {"dt": "event time (Moscow)", "P_bg": "probability of baseline", "P_cb": "of the meeting node", "P_f": "of the fast kernel", "P_s": "of the slow kernel"}),
    "07_long_series_rolling_link.csv": ("Rolling correlation of expected and perceived inflation, long inFOM series.", {"начало": "window start", "r": "correlation"}),
    "07_monthly_panel.csv": ("Monthly panel of the expectations analysis (released instead of the inFOM workbooks).", {"exp": "inFOM median expected inflation, %", "obs": "inFOM median perceived inflation, %",
        "cpi_prev": "Rosstat CPI m/m of the previous month, % change", "cpi_same": "same month", "rate": "key rate on the 10th", "firms": "firms' price expectations balance",
        "market": "OFZ-IN breakeven inflation, 30-day mean", "контр_посты_все": "share of pairs against, all messages", "контр_просм_все": "same, view-weighted",
        "лог_пар_все": "log number of pairs", "лог_просм_все": "log views of pairs", "контр_посты_t4": "share against, t4", "контр_просм_t4": "same, view-weighted",
        "лог_пар_t4": "log pairs, t4", "лог_просм_t4": "log views, t4"}),
    "07_main_leave_one_month_out.csv": ("Main specification dropping one month at a time.", {"без_месяца": "month dropped", "коэф": "coefficient"}),
    "07_regressions_24.csv": ("The 24 regressions of the first difference of expected inflation on media measures.", {"мера": "media measure", "контроль": "control set",
        "коэф": "coefficient", "t": "t-statistic", "R2": "R squared", "p_BH": "Benjamini–Hochberg adjusted p", "p_семейство": "family-wise permutation p (max |t|)"}),
    "07_regressions_24_calendar_month.csv": ("Same with calendar-month media windows.", {"мера": "media measure", "контроль": "control set", "коэф": "coefficient", "p_BH": "Benjamini–Hochberg adjusted p"}),
    "08_eggs_by_month.csv": ("Eggs as a symbolic good, monthly (Figure 12).", {"постов_против": "posts with a pair against", "с_яйцами": "of which mention eggs", "доля_%": "share, %",
        "доля_просм_%": "view-weighted share, %", "заметили_рост_цен_на_яйца_%": "inFOM: noticed a rise in egg prices, %", "цена_10_яиц_руб": "Rosstat: price of 10 eggs, roubles"}),
    "08_eggs_by_week.csv": ("Same, weekly.", {"week": "week", "о_яйцах": "posts mentioning eggs", "доля_о_яйцах_%": "share, %", "цена": "price of 10 eggs", "рост_цены_к_прошлой_неделе_%": "price change on previous week, %"}),
    "09_awareness.csv": ("inFOM: awareness of the target and information sources.", {"знают_цель_%": "name the 4% target, %", "не_задавался_%": "never thought about it, %",
        "личный_опыт_%": "rely on personal experience, %", "сми_о_росте_цен_%": "rely on media reports of price rises, %", "официальные_данные_%": "rely on official data, %"}),
    "10_fig04_types_shares.csv": ("Shares of pairs and views by channel type (Figure 5).", {"n": "pairs", "v": "views", "доля_пар": "share of pairs, %", "доля_просм": "share of views, %"}),
    "10_fig04_types_echo.csv": ("Echo by channel type and message, % (Figure 5).", {}),
    "13_window_by_meeting.csv": ("First-hours echo by meeting, with the quotation check.", {"фаза": "phase", "цитат": "pairs whose post shares ≥ 0.15 of word 4-grams with the release or statement"}),
    "13_causes_in_t4_pairs.csv": ("Causes named in pairs on inflation causes (dictionary on texts).", {"множество": "subset of pairs", "спрос_%": "demand, %", "курс_%": "exchange rate, %",
        "санкции и внешние_%": "sanctions and external, %", "продавцы и монополии_%": "sellers and monopolies, %", "государство_%": "the state, %", "никакой_%": "none, %"}),
    "13_echo_by_owner_group.csv": ("Echo by owner group.", {"группа": "owner group (Russian, see channels.csv)", "каналов": "channels",
        **{f"эхо_{t}_%": f"echo for {t}, % (empty if fewer than 30 pairs)" for t in ["t1", "t2", "t3", "t4", "t5"]}, **{f"пар_{t}": f"pairs for {t}" for t in ["t1", "t2", "t3", "t4", "t5"]}}),
}
PREPRINT = {
    "00_footnote_checks.csv": ("Numbers for footnotes of the English version (key, value, evidence type).", {"key": "registry key (Russian)", "value": "value", "evidence": "evidence type (Russian)"}),
    "03_hourly_profile_from_release.csv": ("Hourly profile counted from 13:30 (Figure 4, top panel).", {"фон_просмотров": "background of views"}),
    "03_hourly_profile_from_release_by_meeting.csv": ("Same, by meeting.", {"фон_просмотров": "background of views"}),
    "06a_sensitivity_model_and_network.csv": ("Sensitivity of the model-versus-network comparison to normalisation.", {"сравнение": "comparison (Russian)", "общих_в_первой_пятёрке": "channels shared in both top fives"}),
    "06b_channels_model_and_network_aligned.csv": ("Aligned comparison on the same post universe, by channel (Appendix B).", {"релевантных_постов": "relevant posts (events)",
        "влияние_модели_на_пост": "fitted excitation per source post", "влияние_модели_x_объём": "fitted excitation × posts", "сеть_пересылки_сырой": "forwards, raw",
        "сеть_дословные_сырой": "verbatim copies, raw", "сеть_близкие_сырой": "near copies, raw", "сеть_все_сырой": "all links, raw", "сеть_пересылки_на_пост": "forwards per source post",
        "сеть_дословные_на_пост": "verbatim copies per source post", "сеть_близкие_на_пост": "near copies per source post", "сеть_все_на_пост": "all links per source post",
        "ранг_модели": "rank by the model", "ранг_сети_на_пост": "rank by links per post", "ранг_сети_сырой": "rank by raw links", "сеть_все_посты_сырой_НИРС": "raw links on all posts (as in the Russian version)"}),
    "06b_pairs_model_and_network_aligned.csv": ("Aligned comparison, channel pairs.", {"сеть_связей": "links", "сеть_на_пост_источника": "links per source post"}),
    "06b_correlation_summary.csv": ("Aligned comparison, summary of correlations.", {"слой": "link layer", "нормировка": "normalisation", "общих_в_первой_пятёрке": "shared in top five", "связей": "links"}),
    "A_text_repeats_and_F1.csv": ("Topic-model F1 with and without test texts repeated in training (Table A2).", {"подмножество": "subset: all candidates / without repeated texts",
        "строк": "rows", "положительных": "reference positives", "tp": "true positives", "fp": "false positives", "fn": "false negatives", "точность": "precision", "полнота": "recall", "F1": "F1"}),
}
for k, v in PAPER.items():
    TABLES[f"tables/paper/{k}"] = v
for k, v in PREPRINT.items():
    TABLES[f"tables/preprint_en/{k}"] = v


def columns(path: Path) -> list[str]:
    if path.suffix == ".parquet":
        return pq.ParquetFile(path).schema_arrow.names
    if path.suffix == ".csv":
        return list(pd.read_csv(path, nrows=0).columns)
    return []


def nrows(path: Path):
    if path.suffix == ".parquet":
        return pq.ParquetFile(path).metadata.num_rows
    if path.suffix == ".csv":
        return sum(1 for _ in open(path, encoding="utf-8")) - 1
    return ""


released = sorted(p for p in DATA.rglob("*") if p.is_file() and p.suffix in (".csv", ".parquet", ".npz", ".npy", ".json", ".jsonl"))
lines = ["# Data dictionary", "",
         "Every released table, with its rows and the meaning of each column. Released tables contain identifiers, timestamps, counts, flags, model probabilities and labels; they contain no post texts. "
         "Tables under about 5 MB are given as CSV next to the Parquet file (same content). Column names of the results tables are kept in Russian because the analysis scripts read them; their English meaning is given here. "
         f"Throughout, {T}. Directions: '+' = towards the message, '-' = against.", "",
         "Files not described column by column: `registry/*/*.jsonl` (one JSON object per number of the paper: key, value, nd = digits used in the text, evidence type, table, note, script), "
         "`tables/figure_inputs/hawkes_k40/*.npy` (40 × 40 fast and slow matrices) and `*.json` (model summary, meeting dates).", ""]
missing = []
seen = set()
for p in released:
    rel = p.relative_to(DATA).as_posix()
    key = rel if rel in TABLES else rel.replace(".csv", ".parquet") if rel.replace(".csv", ".parquet") in TABLES else None
    if p.suffix == ".csv" and (p.with_suffix(".parquet")).exists():
        continue  # CSV twin of a parquet table
    if p.suffix in (".npy", ".json", ".jsonl"):
        continue
    if key is None:
        missing.append(f"{rel}: no table description")
        continue
    desc, cols = TABLES[key]
    seen.add(key)
    twin = " (also as .csv)" if p.suffix == ".parquet" and p.with_suffix(".csv").exists() else ""
    lines += [f"## `data/{rel}`{twin}", "", desc, "", f"Rows: {nrows(p):,}" if p.suffix != ".npz" else "", ""]
    cl = columns(p)
    if cl:
        lines += ["| column | meaning |", "|---|---|"]
        for c in cl:
            m = cols.get(c, COMMON.get(c))
            if m is None:
                missing.append(f"{rel}: {c}")
                m = "?"
            lines.append(f"| `{c}` | {m} |")
        lines.append("")
if missing:
    sys.exit("undocumented:\n" + "\n".join(missing))
text = "\n".join(lines) + "\n"
(DATA / "DATA_DICTIONARY.md").write_text(text, encoding="utf-8")
(REPO / "codebook" / "COLUMN_DICTIONARY.md").write_text(text.replace("# Data dictionary", "# Column dictionary of the released tables\n\n(Identical to data/DATA_DICTIONARY.md.)", 1), encoding="utf-8")
print(f"documented {len(seen)} tables")
