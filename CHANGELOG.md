# Changelog

## v1.0.1 — December 2026

Registry check of all named channels on 1 December 2026. Two more channels are identified by id only (`channel_<id>`
in every table and script, no username): one personal channel of the panel (1399268912) and one channel of the May 2026
list outside the corpus (1140809683). Results are unchanged: the full run reproduces the same 903 numbers. Version
1.0.0 should no longer be used.

## v1.0.0 (public release) — December 2026

Release that accompanies version 5 of the working paper (SSRN). Changes relative to the repository of the third
version:

1. **Figure numbers follow the paper.** `figures_en.py` keys and output files are the paper's figure numbers (1–12, B1,
   E1, E2). New Figure 1 (key rate, consumer price inflation and household expectations), drawn from
   `data/external/10_inflation_yoy_and_rate_monthly.csv` and `data/tables/paper/07_monthly_panel.csv`. Three paths in
   `figures_en.py` that pointed to the authors' working folders now point to the released tables, so all figures are
   drawn from the repository alone.
2. **English file names.** All files with Russian names were renamed (for example `05_узлы.csv` → `05_nodes.csv`) and the
   scripts updated. Column names and registry keys stay in Russian. The full run reproduces the same 903 numbers as
   before the renaming.
3. **Five channels identified by id only.** The four media channels operating from outside Russia and one aggregator
   channel are named `channel_<id>` in every table and script; their usernames are not released. The column
   `designation_footnote` was removed from `data/channels.csv`.
4. **Sources outside the panel identified by id only** in `data/links/forwards_posts.parquet` and
   `data/links/forwards_edges.csv`.
5. **Interactive channel network** with channel ids instead of names: `code/figures/interactive_network.py`,
   `docs/interactive_network.html`.
6. **Author-led blind check** behind Table A5: `validation/author_led_blind_check_A5.csv`.
7. **Model cards** updated to the paper's version 5 (Table A6 numbering, working thresholds in
   `models/message_classifier_working_thresholds.json`); the message classifier is published as
   `DanilTarasov/cbr-telegram-message-classifier`.
8. `data/tables/paper/03_first_posts.csv` is written in the row order the scripts now produce (same content).

## v3.0 — November 2026

Third version of the English working paper (working paper in preparation; not peer-reviewed). The main text was written
anew around three results (concentration of coverage in the first hours after a decision; the within-channel part of
the fall in echo; which network groups carry which message); numbers and definitions are those of v2.0. Changes that
touch the repository:

1. **Owner groups renamed neutrally.** `owner_group_ru` «независимые СМИ вне РФ» → «СМИ, работающие из-за рубежа»;
   `owner_group_en` «state media and public bodies» → «state-owned media and public bodies»; «authored and political
   channels» → «personal and political commentary channels».
2. **Five channels are not named on figures** (`unnamed_on_figures` in `data/channels.csv`; neutral codes on Figure B1,
   unlabelled circles on Figures 7 and C1); `figure_marker` is empty. The paper describes them as "four outlets
   operating from outside Russia and one aggregator channel" (Table C1) and does not reproduce legal designations;
   `designation_footnote` stays in the data for completeness.
3. **New table C2 and Figure 7.** `en_15_network_group_matrix.py` writes the matrix of forwards and copies between the
   six network groups (`data/tables/preprint_en/15_network_group_matrix.csv`); Figure 7 of the paper now draws only the
   nine flows of at least 200 links (89% of between-group links).
4. **New Figure 5.** `figures_en.py` key `5b` draws the four Kitagawa components of the fall in echo of the demand
   message from `07_t4_decline_decomposition.csv`; the former Figures 5–7 are now Figures 6–8.
5. **Validation protocol corrected** (`validation/`): the sampling frame is the whole corpus (every post has a positive
   selection probability; 20 strata, five phases including "other hours near meetings"), the definition of ordinary
   days is the same in the protocol and the code (anchor 10:30 for the unscheduled decision), the demand message is
   coded with four observable fields instead of one category, recall is estimated as recall, intervals follow the
   stratified design, and every threshold allows the outcome "insufficient data". The v2 sample is kept as
   `v2_sample_identifiers.csv`; `WHAT_CHANGED.md` explains the change.
6. **Model cards synchronized with the paper**: the topic card states that the working thresholds were chosen on the
   4,280 test candidates on which the F1 values are reported; the direction card reports the chained accuracy only
   together with the split intersection (433 of 538 covered pairs in its training pool) and as a historical diagnostic.
7. **Codebook**: the Purpose fields are marked as the authors' reading of the regulator's public communication and
   reworded ("explain the rationale for tight policy", "explain the wind-down of the programmes").

## v2.0 — November 2026

Second version of the English working paper, now titled *Three Hours of Echo: Policy-Message Alignment around Bank of
Russia Decisions on Telegram* (working paper in preparation; not peer-reviewed). Changes relative to v1.0:

1. **Metric provenance disclosed.** The working thresholds of the message classifier were chosen on the 4,280 test
   candidates on which its F1 is reported; the chained accuracy was computed on pairs of which 433 of 538 lie in the
   direction classifier's training pool. Table 3 of the paper and `data/tables/preprint_en/09_metric_provenance.csv`
   record the status of every metric (`en_08_split_intersection.py`, `en_09_metric_provenance.py`).
2. **All five phases around a meeting reported** for every message (Table 4; `en_12_echo_by_phase.py`,
   `12_echo_phases_by_message.csv`): for the demand message 16% the day before, 82% in the first three hours, 42% in hours
   3–24, 16% on days 2–3, 12% on days 4–5.
3. **Channel-level decomposition of the fall in echo** between the first three hours and days 2–3 (Kitagawa, within
   channels present in both phases / composition / entry / exit; `en_07_t4_decomposition.py`,
   `07_t4_decline_decomposition.csv`): about 60% of the fall within common channels.
4. **Base of the 34%/62% first-day shares** stated (pooled over the ten meetings; `en_10_first_day_share_base.py`).
5. **Table A1 aggregation** reconstructed from the labeler run files and stated in the table note
   (`en_11_table_A1_f1_check.py`, `11_A1_F1_check.csv`).
6. **Aligned Hawkes-versus-network comparison** is now the main one; the earlier comparison on different post universes
   is kept as the history of the check (Appendix B.4).
7. **Echo defined as classifier-coded alignment** with the codebook; psychological wording removed; the heterogeneity of
   the "against" category of the demand message described (Section 4.1).
8. **Expectations analysis and the egg episode moved to Appendix E; the fourth hypothesis to Appendix F** as exploratory.
9. **Figures redrawn** with neutral titles; Figure 1 is a compact labelling scheme; Figure 6 aggregates links by network
   group and the full graph is Figure C1; no asterisks on figures (designations in captions); Rogan–Gladen correction
   only in Appendix A.8.
10. **Validation protocol** for an independent manual check of the labels released in `validation/` (prepared, not
    carried out).

## v1.0 — November 2026

First version, companion to the first English working paper draft (*Three Hours of Echo: Message-Level Pass-Through of Bank of
Russia Communication on Telegram*, Danil M. Tarasov and Gleb E. Noskov, November 2026; not peer-reviewed; superseded by v2.0).

Contents: dehydrated data (identifiers, metadata, model labels, link tables; no post texts), the codebook and
labelling prompts, code for collection, pre-filter, model training, analysis and figures, a rehydration script,
model cards, and the results tables and number registries behind the paper.

### Corrections and additions relative to the Russian competition version (October 2026)

The English working paper is a revised version of a Russian paper prepared for the HSE student research
competition in October 2026. The analysis is the same; the following points were corrected or added. Scripts are
in `code/analysis/` (files starting with `en_`), tables in `data/tables/preprint_en/`.

1. **First hour after the press release.** The Russian version reported that post-message pairs in the first hour
   after the release were about 15 times the background of the same hour on an ordinary Friday. The hourly grid ran
   from 13:00 while the release is published at 13:30. Counted from 13:30, the first hour has 95.2 pairs against a
   background of 5.3, about 18 times (`en_03_hourly_profile_from_release.py`).
2. **Figure 4, top panel.** Calendar hours replaced by intervals counted from 13:30; the second and third hours are
   6.9 and 5.5 times the background (same script).
3. **Size of the labelled data.** The Russian version described "a reference set of 28,051 labelled posts, each with
   at least one topic label". Corrected: 28,051 posts were labelled for relevance by language models; 3,433 of them
   carry at least one of the five messages; direction was labelled on the 5,257-post reference sample, giving 4,413
   post-message pairs (2,627 towards, 1,786 against) (`en_00_footnote_checks.py`, `en_A_train_test_text_overlap.py`).
4. **Outdated caveat on the Hawkes model removed.** The Russian version said that impulses of the meeting node were
   tied to dates without intraday time. In the estimation code they are placed at 13:30 (10:30 for the unscheduled
   meeting of 15 August 2023); the caveat was removed. The meeting impulse matters little to the model because the
   burst is absorbed by the fast kernel (`code/analysis/hawkes_fit.py`).
5. **Author-led check of direction with full denominators.** Instead of "two blind samples of 100 pairs, 78% and 82%
   agreement": an author-led blind check of 133 message-level pairs, 34 judged neutral; 60 of 77 comparable pairs
   agree with the reference label (78%) and 41 of 50 with the fine-tuned model (82%). The check is not an
   independent validation.
6. **Quotation check of the first hours.** Stated precisely: it covers eight of the ten scheduled meetings (release
   and statement texts for 9 June and 21 July 2023 are not in the collected archive), uses a threshold of 0.15 of
   word 4-grams, and does not exclude paraphrase.
7. **Hawkes model versus the observed network.** The channel-level rank correlation of 0.12 (p = 0.55) is now
   qualified "in the evaluated specification", with a sensitivity analysis on the saved table (0.12; 0.38 when the
   model's per-post influence is multiplied by the channel's volume, p = 0.06; 0.12 when the network is divided by
   volume; `en_06a_hawkes_network_sensitivity.py`) and an aligned comparison on the same post universe (0.16,
   p = 0.45 per source post; 0.39, p = 0.051 in raw volumes; 1,183 links; `en_06b_hawkes_network_aligned.py`).
   The conclusion is kept with a caveat about its sensitivity to normalisation.
8. **New in Appendix A: train/test overlap.** Post keys of the training and test parts do not overlap; 269 test texts
   occur verbatim in training (19 of the 685 relevant test posts); on candidates without repeated texts F1 changes by
   at most 0.02; generalization to new meetings was not tested (`en_A_train_test_text_overlap.py`).
9. **New footnotes.** Corpus bounds are in UTC (87 posts fall on 1 September 2024 Moscow time, none relevant);
   58 Hawkes events (29 pairs) share a timestamp; the working thresholds 0.80/0.85/0.90/0.93/0.95 reproduce the stored
   labels exactly (`en_00_footnote_checks.py`).
10. **Reproduction of the Polekhina and Guseva classifier.** One neutral sentence: using the released data and code,
    the reproduction reaches a macro F1 of 0.70 (bootstrap 95% interval 0.66–0.73) against the reported 0.78 over
    eight categories; here the classifier serves only as a cheap pre-filter (`code/prefilter/`, `GOALS_AND_RESEARCH.md`).
