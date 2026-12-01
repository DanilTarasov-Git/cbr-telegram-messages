# Data dictionary

Every released table, with its rows and the meaning of each column. Released tables contain identifiers, timestamps, counts, flags, model probabilities and labels; they contain no post texts. Tables under about 5 MB are given as CSV next to the Parquet file (same content). Column names of the results tables are kept in Russian because the analysis scripts read them; their English meaning is given here. Throughout, t1…t5 stand for the five messages: t1 rate high for long, t2 4% target stays, t3 saving pays, t4 demand-driven inflation, t5 end of subsidized mortgages. Directions: '+' = towards the message, '-' = against.

Files not described column by column: `registry/*/*.jsonl` (one JSON object per number of the paper: key, value, nd = digits used in the text, evidence type, table, note, script), `tables/figure_inputs/hawkes_k40/*.npy` (40 × 40 fast and slow matrices) and `*.json` (model summary, meeting dates).

## `data/channels.csv`

The 95 channels of the corpus (one row per channel id; Lentach has two ids) and ten channels of the May 2026 list that are not in the corpus (in_corpus = False).

Rows: 105

| column | meaning |
|---|---|
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `username` | public @username (May 2026); empty for the seven channels identified by id only (the five with `unnamed_on_figures` = 1 and two more since version 1.0.1) |
| `name_ru` | channel title in Russian |
| `name_en` | English name used in the paper (glossary rules) |
| `gloss_en` | translation of a meaningful title, given at first mention |
| `type_ru` | channel type (Russian) |
| `type_en` | channel type: news agencies and major media; financial; banks and brokers; political and opinion; crypto; official |
| `owner_group_ru` | owner group (Russian), from public sources |
| `owner_group_en` | owner group: state media and public bodies; private media; media operating from outside Russia; banks, brokers and exchanges; authored and political channels; private financial projects; anonymous channels |
| `subscribers_may_2026` | subscribers on 26 May 2026 (TGStat); empty if not available |
| `n_posts_corpus` | posts of the channel in the corpus |
| `in_corpus` | True for the 95 channels of the corpus |
| `figure_marker` | empty since the second version (no asterisks on figures) |
| `unnamed_on_figures` | 1 for the five channels drawn without a name on the figures and listed in Table C1 as «four media channels operating from outside Russia and one aggregator channel»; in the released data they are identified only by `channel_id`, and their names are replaced by `channel_<id>` in every table |

## `data/corpus_index/corpus_index.parquet`

All 936,208 posts of the 95 channels, 1 June 2023 – 31 August 2024 (UTC bounds), without texts.

Rows: 936,208

| column | meaning |
|---|---|
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `message_id` | Telegram message id within the channel; (channel_id, message_id) identifies a post |
| `post_date` | publication time, ISO 8601, UTC |
| `views` | recorded view count at collection time (June 2026); not unique readers |
| `forwards` | Telegram's forward counter of the post at collection time |
| `prefilter_pass` | 1 if the cheap pre-filter passed the post to the topic model (topic_any OR is_econom) |
| `topic_any` | 1 if the re-implemented Polekhina–Guseva rubric classifier assigned any rubric |
| `is_econom` | 1 if the economic-news classifier marked the post as economic |
| `bert_topic_any` | 1 if the topic model assigns at least one message (the post is in the 32,573 relevant posts) |

## `data/external/10_inflation_yoy_and_rate_monthly.csv`

Annual inflation, key rate and target, monthly.

Rows: 141

| column | meaning |
|---|---|
| `месяц` | month |
| `ключевая_ставка` | key rate, % |
| `инфляция_гг` | inflation, % year on year |
| `цель` | inflation target, % |

## `data/external/10_infom_long_series_monthly.csv`

Monthly aggregates of the inFOM household survey published by the Bank of Russia (derived series; the survey workbooks themselves are not redistributed).

Rows: 163

| column | meaning |
|---|---|
| `месяц` | month |
| `инфом_наблюдаемая` | median perceived inflation, past 12 months, % |
| `инфом_ожидаемая` | median expected inflation, next 12 months, % |
| `инфом_наблюдаемая_со_сбережениями` | perceived inflation, respondents with savings |
| `инфом_наблюдаемая_без_сбережений` | perceived inflation, respondents without savings |
| `инфом_ожидаемая_со_сбережениями` | expected inflation, respondents with savings |
| `инфом_ожидаемая_без_сбережений` | expected inflation, respondents without savings |
| `инфом_ожидаемая_5_лет` | expected inflation, 5 years |
| `инфом_ипн` | consumer sentiment index |
| `инфом_индекс_ожиданий` | expectations index |
| `инфом_индекс_текущего_состояния` | current conditions index |
| `инфом_доверяют_банку_россии` | trust the Bank of Russia, % |
| `инфом_не_доверяют_банку_россии` | do not trust the Bank of Russia, % |
| `инфом_источник_сми_интернет_для_оценки_инфляции` | use media and the internet to judge inflation, % |
| `инфом_учитывают_сообщения_сми_о_росте_цен` | take media reports of price rises into account, % |

## `data/external/10_infom_noticed_price_rises_by_good.csv`

inFOM survey: share of respondents who noticed a marked price rise, by good (derived aggregates).

Rows: 5,543

| column | meaning |
|---|---|
| `месяц` | month |
| `товар_или_услуга` | good or service (Russian) |
| `доля_заметивших_рост_процент` | share noticing a marked rise, % |

## `data/external/10_key_rate_daily.csv`

Bank of Russia key rate, daily (cbr.ru).

Rows: 4,771

| column | meaning |
|---|---|
| `дата` | date |
| `ставка` | key rate, % per year |

## `data/external/10_enterprise_monitoring_monthly.csv`

Bank of Russia enterprise monitoring: firms' price expectations and business climate.

Rows: 296

| column | meaning |
|---|---|
| `месяц` | month |
| `мп_всего_ценовые_ожидания_баланс` | price expectations balance, all firms |
| `мп_всего_ожидаемый_рост_цен_3м` | expected price growth over 3 months, all firms |
| `мп_всего_индикатор_бизнес_климата` | business climate indicator, all firms |
| `мп_розница_ценовые_ожидания_баланс` | price expectations balance, retail |
| `мп_розница_ожидаемый_рост_цен_3м` | expected price growth over 3 months, retail |
| `мп_розница_индикатор_бизнес_климата` | business climate indicator, retail |

## `data/external/10_ofz_in_breakeven_inflation_daily.csv`

Breakeven inflation from inflation-linked government bonds (OFZ-IN), daily.

Rows: 958

| column | meaning |
|---|---|
| `дата` | date |
| `вменённая_инфляция_52002` | breakeven inflation, OFZ-IN 52002 |
| `вменённая_инфляция_52003` | breakeven inflation, OFZ-IN 52003 |
| `вменённая_инфляция_52004` | breakeven inflation, OFZ-IN 52004 |
| `вменённая_инфляция_средняя` | mean of the three |

## `data/external/10_rosstat_cpi_monthly.csv`

Rosstat consumer price index, month on month (previous month = 100).

Rows: 404

| column | meaning |
|---|---|
| `месяц` | month |
| `ипц_мм_все_товары_и_услуги` | CPI, all goods and services |
| `ипц_мм_непродовольственные` | CPI, non-food goods |
| `ипц_мм_продовольственные` | CPI, food |
| `ипц_мм_услуги` | CPI, services |

## `data/external/10_rosstat_weekly_prices_by_good.csv`

Rosstat weekly average consumer prices by good (used for eggs).

Rows: 16,346

| column | meaning |
|---|---|
| `дата` | date |
| `товар` | good (Rosstat name) |
| `средняя_цена_руб` | average price, roubles |

## `data/external/11_cbr_calendar_window.csv`

Bank of Russia publications in the window (press releases, speeches, interviews, statements), from the cbr.ru events feed; used to classify spike days.

Rows: 416

| column | meaning |
|---|---|
| `doc_htm` | cbr.ru document id |
| `DT` | event date |
| `dateupdate` | publication time |
| `TBLType` | cbr.ru feed type |
| `type_query` | cbr.ru feed type code |
| `name_doc` | title of the publication (Russian, public) |
| `Important` | cbr.ru 'important' flag |
| `Video` | cbr.ru video flag |
| `url` | link |
| `дата` | date |
| `категория` | category assigned by the authors (press release, speech, interview, summary of the key-rate discussion, material on monetary policy and prices, ...) |
| `про_дкп` | 1 if the publication concerns monetary policy or prices (authors' coding) |

## `data/labels/direction_model_split.parquet` (also as .csv)

Posts of the direction model's training data with the declared train/test split (the validation pairs were split off the training part inside the notebook).

Rows: 3,433

| column | meaning |
|---|---|
| `split` | train or test part of the declared split |
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `message_id` | Telegram message id within the channel; (channel_id, message_id) identifies a post |
| `post_date` | publication time, ISO 8601, UTC |
| `source` | labelling slice the post comes from: dec15 (around the 15 Dec 2023 meeting), 5days / 7days / 7days2 (±5 or ±7 days around other meetings and probe dates), apr26 (around the 26 Apr 2024 meeting) |
| `t1_relevant` | reference (language-model) label: post carries message t1 |
| `t2_relevant` | reference (language-model) label: post carries message t2 |
| `t3_relevant` | reference (language-model) label: post carries message t3 |
| `t4_relevant` | reference (language-model) label: post carries message t4 |
| `t5_relevant` | reference (language-model) label: post carries message t5 |
| `t1_direction` | reference (language-model) direction for message t1: '+', '-' or empty |
| `t2_direction` | reference (language-model) direction for message t2: '+', '-' or empty |
| `t3_direction` | reference (language-model) direction for message t3: '+', '-' or empty |
| `t4_direction` | reference (language-model) direction for message t4: '+', '-' or empty |
| `t5_direction` | reference (language-model) direction for message t5: '+', '-' or empty |

## `data/labels/reference_sample_labels.parquet` (also as .csv)

The 5,257-post reference sample: language-model relevance and direction labels after the revision of t1 and t4 (silver labels, not human ground truth).

Rows: 5,257

| column | meaning |
|---|---|
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `message_id` | Telegram message id within the channel; (channel_id, message_id) identifies a post |
| `post_date` | publication time, ISO 8601, UTC |
| `source` | labelling slice the post comes from: dec15 (around the 15 Dec 2023 meeting), 5days / 7days / 7days2 (±5 or ±7 days around other meetings and probe dates), apr26 (around the 26 Apr 2024 meeting) |
| `annotated` | True if the post was labelled for relevance by a language model; False = weak negative (rejected by the pre-filter, relevance 0 by construction) |
| `t1_relevant` | reference (language-model) label: post carries message t1 |
| `t2_relevant` | reference (language-model) label: post carries message t2 |
| `t3_relevant` | reference (language-model) label: post carries message t3 |
| `t4_relevant` | reference (language-model) label: post carries message t4 |
| `t5_relevant` | reference (language-model) label: post carries message t5 |
| `relevant` | 1 if the post carries at least one of the five messages (reference labels) |
| `t1_direction` | reference (language-model) direction for message t1: '+', '-' or empty |
| `t2_direction` | reference (language-model) direction for message t2: '+', '-' or empty |
| `t3_direction` | reference (language-model) direction for message t3: '+', '-' or empty |
| `t4_direction` | reference (language-model) direction for message t4: '+', '-' or empty |
| `t5_direction` | reference (language-model) direction for message t5: '+', '-' or empty |

## `data/labels/relevant_posts_labels.parquet` (also as .csv)

The 32,573 posts with at least one message (topic model), with topic probabilities and direction labels. t1…t5 stand for the five messages: t1 rate high for long, t2 4% target stays, t3 saving pays, t4 demand-driven inflation, t5 end of subsidized mortgages.

Rows: 32,573

| column | meaning |
|---|---|
| `post_uid` | post identifier "<channel_id>_<message_id>" |
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `channel_name` | channel title in Russian as of the collection (English names: data/channels.csv) |
| `message_id` | Telegram message id within the channel; (channel_id, message_id) identifies a post |
| `post_date` | publication time, ISO 8601, UTC |
| `views` | recorded view count at collection time (June 2026); not unique readers |
| `forwards` | Telegram's forward counter of the post at collection time |
| `prob_t1` | topic model probability that the post carries message t1 |
| `prob_t2` | topic model probability that the post carries message t2 |
| `prob_t3` | topic model probability that the post carries message t3 |
| `prob_t4` | topic model probability that the post carries message t4 |
| `prob_t5` | topic model probability that the post carries message t5 |
| `pred_t1` | 1 if prob_t1 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t2` | 1 if prob_t2 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t3` | 1 if prob_t3 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t4` | 1 if prob_t4 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t5` | 1 if prob_t5 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `bert_topic_any` | 1 if the topic model assigns at least one message (the post is in the 32,573 relevant posts) |
| `t1_direction_pred` | direction model label for message t1: '+' towards, '-' against; empty if pred_t1 = 0 |
| `t2_direction_pred` | direction model label for message t2: '+' towards, '-' against; empty if pred_t2 = 0 |
| `t3_direction_pred` | direction model label for message t3: '+' towards, '-' against; empty if pred_t3 = 0 |
| `t4_direction_pred` | direction model label for message t4: '+' towards, '-' against; empty if pred_t4 = 0 |
| `t5_direction_pred` | direction model label for message t5: '+' towards, '-' against; empty if pred_t5 = 0 |
| `t1_prob_plus` | direction model probability of 'towards' for message t1 |
| `t2_prob_plus` | direction model probability of 'towards' for message t2 |
| `t3_prob_plus` | direction model probability of 'towards' for message t3 |
| `t4_prob_plus` | direction model probability of 'towards' for message t4 |
| `t5_prob_plus` | direction model probability of 'towards' for message t5 |

## `data/labels/topic_model_split.parquet`

The 66,180-post training corpus of the topic model with its declared train/test split (20% test, stratified by the label combination, seed 42).

Rows: 66,180

| column | meaning |
|---|---|
| `split` | train or test part of the declared split |
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `message_id` | Telegram message id within the channel; (channel_id, message_id) identifies a post |
| `post_date` | publication time, ISO 8601, UTC |
| `source` | labelling slice the post comes from: dec15 (around the 15 Dec 2023 meeting), 5days / 7days / 7days2 (±5 or ±7 days around other meetings and probe dates), apr26 (around the 26 Apr 2024 meeting) |
| `annotated` | True if the post was labelled for relevance by a language model; False = weak negative (rejected by the pre-filter, relevance 0 by construction) |
| `t1_relevant` | reference (language-model) label: post carries message t1 |
| `t2_relevant` | reference (language-model) label: post carries message t2 |
| `t3_relevant` | reference (language-model) label: post carries message t3 |
| `t4_relevant` | reference (language-model) label: post carries message t4 |
| `t5_relevant` | reference (language-model) label: post carries message t5 |
| `relevant` | 1 if the post carries at least one of the five messages (reference labels) |
| `text_in_train` | True if the post's text (lower-cased, whitespace collapsed) also occurs verbatim in the training part; computed from texts before release; empty for training rows |

## `data/labels/topic_test_candidates_predictions.parquet` (also as .csv)

Topic-model predictions on the 4,280 test posts passed by the pre-filter (Table A2 of the paper).

Rows: 4,280

| column | meaning |
|---|---|
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `message_id` | Telegram message id within the channel; (channel_id, message_id) identifies a post |
| `post_date` | publication time, ISO 8601, UTC |
| `prefilter_topic_any` | pre-filter: any rubric of the rubric classifier |
| `prefilter_nbp` | pre-filter: the rubric 'НБП' (national payment system) of the rubric classifier |
| `prefilter_is_econom` | pre-filter: economic-news classifier |
| `prefilter_union` | pre-filter decision (union) |
| `source` | labelling slice the post comes from: dec15 (around the 15 Dec 2023 meeting), 5days / 7days / 7days2 (±5 or ±7 days around other meetings and probe dates), apr26 (around the 26 Apr 2024 meeting) |
| `annotated` | True if the post was labelled for relevance by a language model; False = weak negative (rejected by the pre-filter, relevance 0 by construction) |
| `relevant` | 1 if the post carries at least one of the five messages (reference labels) |
| `t1_relevant` | reference (language-model) label: post carries message t1 |
| `t2_relevant` | reference (language-model) label: post carries message t2 |
| `t3_relevant` | reference (language-model) label: post carries message t3 |
| `t4_relevant` | reference (language-model) label: post carries message t4 |
| `t5_relevant` | reference (language-model) label: post carries message t5 |
| `prob_t1` | topic model probability that the post carries message t1 |
| `prob_t2` | topic model probability that the post carries message t2 |
| `prob_t3` | topic model probability that the post carries message t3 |
| `prob_t4` | topic model probability that the post carries message t4 |
| `prob_t5` | topic model probability that the post carries message t5 |
| `pred_t1` | 1 if prob_t1 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t2` | 1 if prob_t2 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t3` | 1 if prob_t3 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t4` | 1 if prob_t4 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t5` | 1 if prob_t5 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `bert_topic_any` | 1 if the topic model assigns at least one message (the post is in the 32,573 relevant posts) |
| `text_in_train` | True if the post's text (lower-cased, whitespace collapsed) also occurs verbatim in the training part; computed from texts before release; empty for training rows |

## `data/links/copies_edges.csv`

Channel-level copy edges between the 95 channels (atlas).

Rows: 1,729

| column | meaning |
|---|---|
| `src_id` | source channel id |
| `src_name` | source channel title |
| `dst_id` | receiving channel id |
| `dst_name` | receiving channel title |
| `n` | number of links (forwards or copies) from source to receiver |
| `n_exact` | verbatim copies |
| `n_near` | near copies |
| `n_common_source` | pairs inside shared-source clusters |
| `views_sum` | sum of views of the later posts |
| `views_median` | median views |
| `lag_median_h` | median delay, hours |
| `share_dst_cbr` | share of later posts that carry a message |
| `n_quarters` | quarters with at least one copy |
| `n_2023Q2` | copies in 2023Q2 |
| `n_2023Q3` | copies in 2023Q3 |
| `n_2023Q4` | copies in 2023Q4 |
| `n_2024Q1` | copies in 2024Q1 |
| `n_2024Q2` | copies in 2024Q2 |
| `n_2024Q3` | copies in 2024Q3 |

## `data/links/copies_posts.parquet`

Post-level text reuse between the 95 channels (network atlas): verbatim copies (identical normalised text of at least 12 words within seven days, no forward header) and near copies (at least 20 words, word-trigram Jaccard ≥ 0.5). Texts were used only to detect the pairs.

Rows: 36,939

| column | meaning |
|---|---|
| `kind` | дословно = verbatim copy; близко = near copy |
| `src_id` | source channel id |
| `src_message_id` | earlier post |
| `src_time` | time of the earlier post (UTC) |
| `dst_id` | receiving channel id |
| `dst_message_id` | later post |
| `dst_time` | time of the later post (UTC) |
| `lag_hours` | delay in hours |
| `views` | recorded view count at collection time (June 2026); not unique readers |
| `n_words` | words in the copied text |
| `jaccard` | word-trigram Jaccard similarity |
| `cluster` | id of the group of identical texts |
| `cluster_size` | channels in the group |
| `common_source` | True if the same text appeared in three or more channels within two minutes (shared-source cluster; excluded from links in the paper) |
| `first_in_cluster` | True for the earliest post of the group |
| `src_name` | source channel title |
| `dst_name` | receiving channel title |
| `src_cbr_topic` | 1 if the earlier post carries a message |
| `src_cbr_labels` | messages of the earlier post |
| `dst_cbr_topic` | 1 if the later post carries a message |
| `dst_cbr_labels` | messages of the later post |
| `quarter` | calendar quarter |

## `data/links/forward_headers.parquet`

Forward headers of the 60,618 posts that carry one, from the raw Telethon dump (source ids only for forwards from channels).

Rows: 60,618

| column | meaning |
|---|---|
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `message_id` | Telegram message id within the channel; (channel_id, message_id) identifies a post |
| `date` | publication time, ISO 8601, UTC |
| `views` | recorded view count at collection time (June 2026); not unique readers |
| `fwd` | True: the message carries a forward header |
| `fwd_from_type` | 'channel' if the forward source is a channel; empty otherwise (source not disclosed) |
| `fwd_from_id` | source channel id (channels only) |
| `fwd_channel_post` | message id of the source post in the source channel |

## `data/links/forwards_edges.csv`

Channel-level forward edges (atlas), including sources outside the 95 channels.

Rows: 5,590

| column | meaning |
|---|---|
| `src_id` | source channel id |
| `src_username` | source username |
| `src_name` | source channel title |
| `src_in_core` | source among the 95 channels |
| `dst_id` | receiving channel id |
| `dst_name` | receiving channel title |
| `n` | number of links (forwards or copies) from source to receiver |
| `views_sum` | sum of views of the forwarding posts |
| `views_median` | median views |
| `lag_median_h` | median delay, hours |
| `lag_p10_h` | 10th percentile of the delay, hours |
| `share_dst_cbr` | share of forwarding posts that carry a message |
| `n_dst_cbr` | forwarding posts that carry a message |
| `first` | first forward (UTC) |
| `last` | last forward (UTC) |
| `n_quarters` | quarters with at least one forward |
| `n_2023Q2` | forwards in 2023Q2 |
| `n_2023Q3` | forwards in 2023Q3 |
| `n_2023Q4` | forwards in 2023Q4 |
| `n_2024Q1` | forwards in 2024Q1 |
| `n_2024Q2` | forwards in 2024Q2 |
| `n_2024Q3` | forwards in 2024Q3 |

## `data/links/forwards_posts.parquet`

Post-level forwards from channels (network atlas): one row per forwarded post.

Rows: 60,157

| column | meaning |
|---|---|
| `self_forward` | True if a channel forwards its own post |
| `src_id` | source channel id |
| `src_username` | source channel username |
| `src_name` | source channel title |
| `src_in_core` | True if the source is one of the 95 channels |
| `dst_id` | receiving channel id |
| `dst_name` | receiving channel title |
| `dst_username_file` | username of the receiving channel (dump file name) |
| `dst_message_id` | forwarding post id |
| `src_message_id` | source post id |
| `src_time` | source post time (UTC) |
| `dst_time` | forwarding post time (UTC) |
| `lag_hours` | delay in hours |
| `views` | recorded view count at collection time (June 2026); not unique readers |
| `quarter` | calendar quarter of the receiving post |
| `dst_prefilter` | pre-filter flag of the receiving post |
| `dst_cbr_topic` | 1 if the receiving post carries a message (topic model) |
| `dst_cbr_labels` | messages of the receiving post (comma-separated t1…t5) |
| `src_post_in_corpus` | True if the source post is in the corpus |
| `src_prefilter` | pre-filter flag of the source post |
| `src_cbr_topic` | 1 if the source post carries a message |
| `src_cbr_labels` | messages of the source post |

## `data/tables/figure_inputs/hawkes_k40/events_full.parquet`

June 2026 event table of relevant posts used by the 40-channel Hawkes estimation (identifiers, times, labels; no texts).

Rows: 32,573

| column | meaning |
|---|---|
| `post_uid` | post identifier "<channel_id>_<message_id>" |
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `channel_name` | channel title in Russian as of the collection (English names: data/channels.csv) |
| `dt` | time (Moscow) |
| `t_days` | days since the first event |
| `pred_t1` | 1 if prob_t1 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t2` | 1 if prob_t2 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t3` | 1 if prob_t3 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t4` | 1 if prob_t4 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `pred_t5` | 1 if prob_t5 ≥ working threshold (t1 0.80, t2 0.85, t3 0.90, t4 0.93, t5 0.95) |
| `prob_t1` | topic model probability that the post carries message t1 |
| `prob_t2` | topic model probability that the post carries message t2 |
| `prob_t3` | topic model probability that the post carries message t3 |
| `prob_t4` | topic model probability that the post carries message t4 |
| `prob_t5` | topic model probability that the post carries message t5 |
| `views` | recorded view count at collection time (June 2026); not unique readers |
| `forwards` | Telegram's forward counter of the post at collection time |
| `reactions_total` | reactions at collection |
| `has_reactions` | reactions enabled |
| `forwarded_from_id` | forward source id from the exported corpus (mostly empty) |
| `t1_direction_pred` | direction model label for message t1: '+' towards, '-' against; empty if pred_t1 = 0 |
| `t1_prob_plus` | direction model probability of 'towards' for message t1 |
| `t1_prob_minus` | direction model probability of 'against' for t1 |
| `t1_direction_margin_abs` | |prob_plus − prob_minus| for t1 |
| `t2_direction_pred` | direction model label for message t2: '+' towards, '-' against; empty if pred_t2 = 0 |
| `t2_prob_plus` | direction model probability of 'towards' for message t2 |
| `t2_prob_minus` | direction model probability of 'against' for t2 |
| `t2_direction_margin_abs` | |prob_plus − prob_minus| for t2 |
| `t3_direction_pred` | direction model label for message t3: '+' towards, '-' against; empty if pred_t3 = 0 |
| `t3_prob_plus` | direction model probability of 'towards' for message t3 |
| `t3_prob_minus` | direction model probability of 'against' for t3 |
| `t3_direction_margin_abs` | |prob_plus − prob_minus| for t3 |
| `t4_direction_pred` | direction model label for message t4: '+' towards, '-' against; empty if pred_t4 = 0 |
| `t4_prob_plus` | direction model probability of 'towards' for message t4 |
| `t4_prob_minus` | direction model probability of 'against' for t4 |
| `t4_direction_margin_abs` | |prob_plus − prob_minus| for t4 |
| `t5_direction_pred` | direction model label for message t5: '+' towards, '-' against; empty if pred_t5 = 0 |
| `t5_prob_plus` | direction model probability of 'towards' for message t5 |
| `t5_prob_minus` | direction model probability of 'against' for t5 |
| `t5_direction_margin_abs` | |prob_plus − prob_minus| for t5 |
| `subscriber_count` | subscribers (June 2026 source) |
| `dt_naive` | time without time zone |
| `days_from_meeting` | days from the nearest meeting |
| `is_meeting_day` | 1 on meeting days |
| `month` | calendar month, Moscow time (YYYY-MM) |

## `data/tables/figure_inputs/hawkes_k40/h2_rank_all_k40_2comp.csv`

June 2026 estimates of the 40-channel two-kernel Hawkes model (Figure 8): channel summary. The matrices are in the .npy files next to it (40 × 40, rows = receiving channel, columns = source channel, channels in sorted order of the names in this table).

Rows: 40

| column | meaning |
|---|---|
| `channel` | channel title |
| `posts` | events (relevant posts) |
| `subs` | subscribers (June 2026 source; may differ from channels.csv) |
| `mean_views` | mean views |
| `mu` | baseline intensity |
| `out_slow` | column sum of the slow matrix (off-diagonal) |
| `out_fast` | column sum of the fast matrix |
| `in_slow` | row sum of the slow matrix |
| `in_fast` | row sum of the fast matrix |
| `gamma_cb` | weight of the meeting kernel |
| `eig_slow` | eigenvector centrality in the slow matrix |

## `data/tables/figure_inputs/fig03_net_tone_data.csv`

Net tone by message, 21-day rolling window (Figure 3).

Rows: 458

| column | meaning |
|---|---|
| `Unnamed: 0` | date (first, unnamed column) |
| `t1` | value for message t1 |
| `t2` | value for message t2 |
| `t3` | value for message t3 |
| `t4` | value for message t4 |
| `t5` | value for message t5 |

## `data/tables/paper/01_posts_by_threshold.csv`

Posts per message at alternative thresholds.

Rows: 20

| column | meaning |
|---|---|
| `посыл` | message key t1…t5 (or 'все' = all messages) |
| `порог` | threshold |
| `постов` | number of posts |

## `data/tables/paper/01_channel_types_corpus.csv`

Corpus by channel type.

Rows: 6

| column | meaning |
|---|---|
| `тип` | channel type (Russian): агентства и СМИ = news agencies and major media; финансовые = financial; банковские = banks and brokers; политические = political and opinion; криптовалютные = crypto; официальные = official |
| `каналов` | channels |
| `постов` | number of posts |
| `просмотров` | views |
| `доля_постов_%` | share of posts, % |
| `доля_просмотров_%` | share of views, % |

## `data/tables/paper/02_echo_by_month.csv`

Echo by message and month.

Rows: 75

| column | meaning |
|---|---|
| `theme` | message key t1…t5 |
| `month` | calendar month, Moscow time (YYYY-MM) |
| `пар` | number of post-message pairs |
| `эхо` | echo: share of pairs towards the message (0–1) |

## `data/tables/paper/02_echo_by_message.csv`

Echo by message (Table 1, Figure 2) with robustness checks.

Rows: 5

| column | meaning |
|---|---|
| `посыл` | message key t1…t5 (or 'все' = all messages) |
| `имя` | short Russian name |
| `пар` | number of post-message pairs |
| `доля_пар_%` | share of all pairs, % |
| `доля_просмотров_%` | share of views, % |
| `эхо_посты_%` | echo by pairs, % |
| `ниж_%` | lower bound, channel bootstrap 95% |
| `верх_%` | upper bound |
| `эхо_просмотры_%` | echo weighted by views, % |
| `эхо_уверенные_%` | echo among confident pairs (|2p−1| ≥ 0.5), % |
| `уверенных_пар` | confident pairs |
| `эхо_поправка_%` | echo corrected for direction-model error (Rogan–Gladen), % |
| `эхо_порог95_%` | echo at topic threshold ≥ 0.95, % |
| `эхо_порог99_%` | echo at threshold 0.99, % |
| `макс_сдвиг_без_канала_пп` | largest shift when one channel is dropped, pp |
| `макс_сдвиг_без_канала_просм_пп` | same, view-weighted |
| `макс_сдвиг_без_месяца_пп` | largest shift when one month is dropped, pp |
| `разница_просм_минус_посты_пп` | view-weighted minus unweighted echo, pp |

## `data/tables/paper/03_days_and_background.csv`

Daily relevant posts relative to the same-weekday background (spike days).

Rows: 458

| column | meaning |
|---|---|
| `день` | day |
| `n` | relevant posts |
| `wd` | weekday (0 = Monday) |
| `near` | within ±3 days of a meeting |
| `к_фону` | ratio to the same-weekday median outside meeting windows |
| `заседание` | meeting date (YYYY-MM-DD) or, in 03_days_and_background, True on meeting days |
| `коммуникация` | day of other monetary-policy communication |
| `любой_материал_цб` | day with any Bank of Russia material on policy or prices |
| `обычный` | no meeting and no material |

## `data/tables/paper/03_bank_of_russia_channel_reaction.csv`

Relevant posts of other channels within three hours after posts of the Bank of Russia's channel (needs texts to rebuild).

Rows: 725

| column | meaning |
|---|---|
| `dt` | post time |
| `про_дкп` | post is about monetary policy (dictionary) |
| `день_заседания` | meeting day |
| `наблюдаемо` | observed relevant posts |
| `ожидаемо` | expected from the background |
| `отношение` | observed / expected |

## `data/tables/paper/03_first_posts.csv`

First posts after each release by channel.

Rows: 693

| column | meaning |
|---|---|
| `channel_name` | channel title in Russian as of the collection (English names: data/channels.csv) |
| `тип` | channel type (Russian): агентства и СМИ = news agencies and major media; финансовые = financial; банковские = banks and brokers; политические = political and opinion; криптовалютные = crypto; официальные = official |
| `минут` | minutes after the release |
| `заседание` | meeting date (YYYY-MM-DD) or, in 03_days_and_background, True on meeting days |

## `data/tables/paper/03_placebo_tone_gap.csv`

Gap in echo between the first hours and days 2–3, with the random-Friday placebo.

Rows: 6

| column | meaning |
|---|---|
| `посыл` | message key t1…t5 (or 'все' = all messages) |
| `разрыв_пп` | gap, pp |
| `плацебо_медиана_пп` | placebo median, pp |
| `плацебо_95_пп` | placebo 95th percentile, pp |
| `p` | p-value |

## `data/tables/paper/03_hourly_profile.csv`

Hourly profile around the release, calendar hours (the version used in the Russian edition).

Rows: 145

| column | meaning |
|---|---|
| `час_от_релиза` | hour relative to the press release (0 = first hour) |
| `пар` | number of post-message pairs |
| `фон` | same-weekday, same-hour background: mean count outside ±3 days of any meeting |

## `data/tables/paper/03_hourly_profile_by_meeting.csv`

Same, by meeting.

Rows: 1,450

| column | meaning |
|---|---|
| `заседание` | meeting date (YYYY-MM-DD) or, in 03_days_and_background, True on meeting days |
| `час_от_релиза` | hour relative to the press release (0 = first hour) |
| `пар` | number of post-message pairs |
| `просмотров` | sum of views |
| `фон` | same-weekday, same-hour background: mean count outside ±3 days of any meeting |

## `data/tables/paper/03_echo_by_phase.csv`

Echo by phase after the release.

Rows: 30

| column | meaning |
|---|---|
| `фаза` | phase (first 3 hours, rest of day 1, days 2–3, ...) |
| `посыл` | message key t1…t5 (or 'все' = all messages) |
| `пар` | number of post-message pairs |
| `эхо_%` | echo, % |
| `эхо_просм_%` | view-weighted echo, % |
| `доля_агентств_%` | share of pairs from news agencies and major media, % |
| `доля_финансовых_%` | share from financial channels, % |
| `доля_политических_%` | share from political and opinion channels, % |

## `data/tables/paper/05_channel_clusters.csv`

Network group of each channel.

Rows: 95

| column | meaning |
|---|---|
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `канал` | channel title (Russian) |
| `контур` | network group (Russian): банки, брокеры и РБК = banks, brokers and the RBC group; сетка взаимных копий = the mutual-copy cluster; агентства и СМИ = news agencies and major media; политические = political and opinion; прочие финансовые и крипто = other financial and crypto; Банк России = the Bank of Russia's own channel |

## `data/tables/paper/05_copies_edges_panel.csv`

Copy edges between the 95 channels (shared-source clusters excluded).

Rows: 440

| column | meaning |
|---|---|
| `src_id` | source channel id |
| `dst_id` | receiving channel id |
| `n` | number of links (forwards or copies) from source to receiver |
| `src_name` | source channel title |
| `dst_name` | receiving channel title |

## `data/tables/paper/05_sign_flips.csv`

Sign flips along links: share of linked pairs whose direction differs, with a permutation null.

Rows: 5

| column | meaning |
|---|---|
| `посыл` | message key t1…t5 (or 'все' = all messages) |
| `связанных_пар` | linked pairs |
| `переворотов_%` | flips, % |
| `нуль_%` | null mean, % |
| `нуль_25_%` | null 2.5th percentile, % |
| `p_меньше` | p-value (fewer flips than null) |
| `переворотов_пересылка_%` | flips among forwards, % |
| `переворотов_дословная копия_%` | flips among verbatim copies, % |
| `переворотов_близкая копия_%` | flips among near copies, % |

## `data/tables/paper/05_forwards_edges_panel.csv`

Forward edges between the 95 channels.

Rows: 393

| column | meaning |
|---|---|
| `src` | source channel id |
| `channel_id` | receiving channel id |
| `n` | number of links (forwards or copies) from source to receiver |
| `src_name` | source channel title |
| `dst_name` | receiving channel title |

## `data/tables/paper/05_messages_by_cluster.csv`

Messages by network group.

Rows: 30

| column | meaning |
|---|---|
| `посыл` | message key t1…t5 (or 'все' = all messages) |
| `контур` | network group (Russian): банки, брокеры и РБК = banks, brokers and the RBC group; сетка взаимных копий = the mutual-copy cluster; агентства и СМИ = news agencies and major media; политические = political and opinion; прочие финансовые и крипто = other financial and crypto; Банк России = the Bank of Russia's own channel |
| `доля_пар_%` | share of pairs, % |
| `доля_просмотров_%` | share of views, % |
| `эхо_%` | echo, % |

## `data/tables/paper/05_messages_by_cluster_links.csv`

Messages in forwarded and copied posts by the source's network group (Figure 7).

Rows: 30

| column | meaning |
|---|---|
| `посыл` | message key t1…t5 (or 'все' = all messages) |
| `контур_источника` | source's network group |
| `доля_производных_%` | share of derived posts, % |
| `доля_просмотров_производных_%` | share of their views, % |
| `внутри_контура_%` | share within the same group, % |

## `data/tables/paper/05_channel_network_weight.csv`

Out-weight of each channel in the observed network.

Rows: 93

| column | meaning |
|---|---|
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `пересылают` | forwards taken by others |
| `копируют` | copies taken by others |
| `подписчики` | subscribers, May 2026 (TGStat) |

## `data/tables/paper/05_nodes.csv`

Nodes of Figure 6.

Rows: 95

| column | meaning |
|---|---|
| `channel_id` | Telegram channel id (positive form, without the -100 prefix) |
| `канал` | channel title (Russian) |
| `контур` | network group (Russian): банки, брокеры и РБК = banks, brokers and the RBC group; сетка взаимных копий = the mutual-copy cluster; агентства и СМИ = news agencies and major media; политические = political and opinion; прочие финансовые и крипто = other financial and crypto; Банк России = the Bank of Russia's own channel |
| `эхо` | echo: share of pairs towards the message (0–1) |
| `пар` | number of post-message pairs |
| `подписчики` | subscribers, May 2026 (TGStat) |

## `data/tables/paper/06_channels_model_and_network.csv`

Hawkes model versus observed network, 25 channels.

Rows: 25

| column | meaning |
|---|---|
| `канал` | channel title (Russian) |
| `тип` | channel type (Russian): агентства и СМИ = news agencies and major media; финансовые = financial; банковские = banks and brokers; политические = political and opinion; криптовалютные = crypto; официальные = official |
| `постов` | number of posts |
| `влияние_модели` | fitted excitation per source post (column sum without diagonal) |
| `исходящий_сетевой_вес` | observed out-weight (forwards + copies) |
| `подписчики` | subscribers, May 2026 (TGStat) |
| `ранг_модели` | rank by the model |
| `ранг_сети` | rank by the network |
| `gamma_заседания` | weight of the meeting kernel |

## `data/tables/paper/06_pairs_model_and_network.csv`

Channel pairs: model excitation versus network links.

Rows: 600

| column | meaning |
|---|---|
| `берёт` | receiving channel (takes posts) |
| `у_кого` | source channel |
| `модель` | fitted excitation α (fast + slow) from the source to the receiver (Hawkes model) |
| `сеть` | observed links |
| `тип_берёт` | type of the receiving channel |
| `тип_у_кого` | type of the source channel |

## `data/tables/paper/06_hawkes_parameters.npz`

Saved Hawkes parameters: af, as_ (fast and slow 25 × 25 matrices, rows = receiver, columns = source), mu, gamma, chans (channel ids in matrix order).



## `data/tables/paper/06_hawkes_event_decomposition.csv`

Decomposition of each event's intensity.

Rows: 20,206

| column | meaning |
|---|---|
| `channel_name` | channel title in Russian as of the collection (English names: data/channels.csv) |
| `dt` | event time (Moscow) |
| `P_bg` | probability of baseline |
| `P_cb` | of the meeting node |
| `P_f` | of the fast kernel |
| `P_s` | of the slow kernel |

## `data/tables/paper/07_long_series_rolling_link.csv`

Rolling correlation of expected and perceived inflation, long inFOM series.

Rows: 110

| column | meaning |
|---|---|
| `начало` | window start |
| `r` | correlation |

## `data/tables/paper/07_monthly_panel.csv`

Monthly panel of the expectations analysis (released instead of the inFOM workbooks).

Rows: 15

| column | meaning |
|---|---|
| `month` | calendar month, Moscow time (YYYY-MM) |
| `exp` | inFOM median expected inflation, % |
| `obs` | inFOM median perceived inflation, % |
| `cpi_prev` | Rosstat CPI m/m of the previous month, % change |
| `cpi_same` | same month |
| `rate` | key rate on the 10th |
| `firms` | firms' price expectations balance |
| `market` | OFZ-IN breakeven inflation, 30-day mean |
| `контр_посты_все` | share of pairs against, all messages |
| `контр_просм_все` | same, view-weighted |
| `лог_пар_все` | log number of pairs |
| `лог_просм_все` | log views of pairs |
| `контр_посты_t4` | share against, t4 |
| `контр_просм_t4` | same, view-weighted |
| `лог_пар_t4` | log pairs, t4 |
| `лог_просм_t4` | log views, t4 |

## `data/tables/paper/07_main_leave_one_month_out.csv`

Main specification dropping one month at a time.

Rows: 13

| column | meaning |
|---|---|
| `без_месяца` | month dropped |
| `коэф` | coefficient |
| `p` | p-value |

## `data/tables/paper/07_regressions_24.csv`

The 24 regressions of the first difference of expected inflation on media measures.

Rows: 24

| column | meaning |
|---|---|
| `мера` | media measure |
| `контроль` | control set |
| `коэф` | coefficient |
| `t` | t-statistic |
| `p` | p-value |
| `R2` | R squared |
| `p_BH` | Benjamini–Hochberg adjusted p |
| `p_семейство` | family-wise permutation p (max |t|) |

## `data/tables/paper/07_regressions_24_calendar_month.csv`

Same with calendar-month media windows.

Rows: 24

| column | meaning |
|---|---|
| `мера` | media measure |
| `контроль` | control set |
| `коэф` | coefficient |
| `p` | p-value |
| `p_BH` | Benjamini–Hochberg adjusted p |

## `data/tables/paper/08_eggs_by_month.csv`

Eggs as a symbolic good, monthly (Figure 12).

Rows: 15

| column | meaning |
|---|---|
| `month` | calendar month, Moscow time (YYYY-MM) |
| `постов_против` | posts with a pair against |
| `с_яйцами` | of which mention eggs |
| `доля_%` | share, % |
| `доля_просм_%` | view-weighted share, % |
| `заметили_рост_цен_на_яйца_%` | inFOM: noticed a rise in egg prices, % |
| `цена_10_яиц_руб` | Rosstat: price of 10 eggs, roubles |

## `data/tables/paper/08_eggs_by_week.csv`

Same, weekly.

Rows: 66

| column | meaning |
|---|---|
| `week` | week |
| `постов` | number of posts |
| `о_яйцах` | posts mentioning eggs |
| `доля_о_яйцах_%` | share, % |
| `цена` | price of 10 eggs |
| `рост_цены_к_прошлой_неделе_%` | price change on previous week, % |

## `data/tables/paper/09_awareness.csv`

inFOM: awareness of the target and information sources.

Rows: 15

| column | meaning |
|---|---|
| `month` | calendar month, Moscow time (YYYY-MM) |
| `знают_цель_%` | name the 4% target, % |
| `не_задавался_%` | never thought about it, % |
| `личный_опыт_%` | rely on personal experience, % |
| `сми_о_росте_цен_%` | rely on media reports of price rises, % |
| `официальные_данные_%` | rely on official data, % |

## `data/tables/paper/10_fig04_types_shares.csv`

Shares of pairs and views by channel type (Figure 5).

Rows: 6

| column | meaning |
|---|---|
| `тип` | channel type (Russian): агентства и СМИ = news agencies and major media; финансовые = financial; банковские = banks and brokers; политические = political and opinion; криптовалютные = crypto; официальные = official |
| `n` | pairs |
| `v` | views |
| `доля_пар` | share of pairs, % |
| `доля_просм` | share of views, % |

## `data/tables/paper/10_fig04_types_echo.csv`

Echo by channel type and message, % (Figure 5).

Rows: 6

| column | meaning |
|---|---|
| `тип` | channel type (Russian): агентства и СМИ = news agencies and major media; финансовые = financial; банковские = banks and brokers; политические = political and opinion; криптовалютные = crypto; официальные = official |
| `t1` | value for message t1 |
| `t2` | value for message t2 |
| `t3` | value for message t3 |
| `t4` | value for message t4 |
| `t5` | value for message t5 |

## `data/tables/paper/13_window_by_meeting.csv`

First-hours echo by meeting, with the quotation check.

Rows: 80

| column | meaning |
|---|---|
| `заседание` | meeting date (YYYY-MM-DD) or, in 03_days_and_background, True on meeting days |
| `фаза` | phase |
| `theme` | message key t1…t5 |
| `пар` | number of post-message pairs |
| `эхо` | echo: share of pairs towards the message (0–1) |
| `цитат` | pairs whose post shares ≥ 0.15 of word 4-grams with the release or statement |

## `data/tables/paper/13_causes_in_t4_pairs.csv`

Causes named in pairs on inflation causes (dictionary on texts).

Rows: 3

| column | meaning |
|---|---|
| `множество` | subset of pairs |
| `пар` | number of post-message pairs |
| `спрос_%` | demand, % |
| `курс_%` | exchange rate, % |
| `санкции и внешние_%` | sanctions and external, % |
| `продавцы и монополии_%` | sellers and monopolies, % |
| `государство_%` | the state, % |
| `никакой_%` | none, % |

## `data/tables/paper/13_echo_by_owner_group.csv`

Echo by owner group.

Rows: 7

| column | meaning |
|---|---|
| `группа` | owner group (Russian, see channels.csv) |
| `каналов` | channels |
| `пар` | number of post-message pairs |
| `эхо_t1_%` | echo for t1, % (empty if fewer than 30 pairs) |
| `пар_t1` | pairs for t1 |
| `эхо_t2_%` | echo for t2, % (empty if fewer than 30 pairs) |
| `пар_t2` | pairs for t2 |
| `эхо_t3_%` | echo for t3, % (empty if fewer than 30 pairs) |
| `пар_t3` | pairs for t3 |
| `эхо_t4_%` | echo for t4, % (empty if fewer than 30 pairs) |
| `пар_t4` | pairs for t4 |
| `эхо_t5_%` | echo for t5, % (empty if fewer than 30 pairs) |
| `пар_t5` | pairs for t5 |

## `data/tables/preprint_en/00_footnote_checks.csv`

Numbers for footnotes of the English version (key, value, evidence type).

Rows: 26

| column | meaning |
|---|---|
| `key` | registry key (Russian) |
| `value` | value |
| `evidence` | evidence type (Russian) |

## `data/tables/preprint_en/03_hourly_profile_from_release.csv`

Hourly profile counted from 13:30 (Figure 4, top panel).

Rows: 145

| column | meaning |
|---|---|
| `час_от_релиза` | hour relative to the press release (0 = first hour) |
| `пар` | number of post-message pairs |
| `фон` | same-weekday, same-hour background: mean count outside ±3 days of any meeting |
| `просмотров` | sum of views |
| `фон_просмотров` | background of views |

## `data/tables/preprint_en/03_hourly_profile_from_release_by_meeting.csv`

Same, by meeting.

Rows: 1,450

| column | meaning |
|---|---|
| `заседание` | meeting date (YYYY-MM-DD) or, in 03_days_and_background, True on meeting days |
| `час_от_релиза` | hour relative to the press release (0 = first hour) |
| `пар` | number of post-message pairs |
| `просмотров` | sum of views |
| `фон` | same-weekday, same-hour background: mean count outside ±3 days of any meeting |
| `фон_просмотров` | background of views |

## `data/tables/preprint_en/06a_sensitivity_model_and_network.csv`

Sensitivity of the model-versus-network comparison to normalisation.

Rows: 3

| column | meaning |
|---|---|
| `сравнение` | comparison (Russian) |
| `спирмен` | Spearman rank correlation |
| `p` | p-value |
| `общих_в_первой_пятёрке` | channels shared in both top fives |

## `data/tables/preprint_en/06b_channels_model_and_network_aligned.csv`

Aligned comparison on the same post universe, by channel (Appendix B).

Rows: 25

| column | meaning |
|---|---|
| `канал` | channel title (Russian) |
| `тип` | channel type (Russian): агентства и СМИ = news agencies and major media; финансовые = financial; банковские = banks and brokers; политические = political and opinion; криптовалютные = crypto; официальные = official |
| `релевантных_постов` | relevant posts (events) |
| `влияние_модели_на_пост` | fitted excitation per source post |
| `влияние_модели_x_объём` | fitted excitation × posts |
| `сеть_пересылки_сырой` | forwards, raw |
| `сеть_дословные_сырой` | verbatim copies, raw |
| `сеть_близкие_сырой` | near copies, raw |
| `сеть_все_сырой` | all links, raw |
| `сеть_пересылки_на_пост` | forwards per source post |
| `сеть_дословные_на_пост` | verbatim copies per source post |
| `сеть_близкие_на_пост` | near copies per source post |
| `сеть_все_на_пост` | all links per source post |
| `ранг_модели` | rank by the model |
| `ранг_сети_на_пост` | rank by links per post |
| `ранг_сети_сырой` | rank by raw links |
| `сеть_все_посты_сырой_НИРС` | raw links on all posts (as in the Russian version) |

## `data/tables/preprint_en/06b_pairs_model_and_network_aligned.csv`

Aligned comparison, channel pairs.

Rows: 600

| column | meaning |
|---|---|
| `берёт` | receiving channel (takes posts) |
| `у_кого` | source channel |
| `модель` | fitted excitation α (fast + slow) from the source to the receiver (Hawkes model) |
| `сеть_связей` | links |
| `сеть_на_пост_источника` | links per source post |

## `data/tables/preprint_en/06b_correlation_summary.csv`

Aligned comparison, summary of correlations.

Rows: 11

| column | meaning |
|---|---|
| `слой` | link layer |
| `нормировка` | normalisation |
| `спирмен` | Spearman rank correlation |
| `p` | p-value |
| `общих_в_первой_пятёрке` | shared in top five |
| `связей` | links |

## `data/tables/preprint_en/A_text_repeats_and_F1.csv`

Topic-model F1 with and without test texts repeated in training (Table A2).

Rows: 10

| column | meaning |
|---|---|
| `посыл` | message key t1…t5 (or 'все' = all messages) |
| `подмножество` | subset: all candidates / without repeated texts |
| `строк` | rows |
| `положительных` | reference positives |
| `tp` | true positives |
| `fp` | false positives |
| `fn` | false negatives |
| `точность` | precision |
| `полнота` | recall |
| `F1` | F1 |

