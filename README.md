# cbr-telegram-messages

Code, dehydrated data, codebook and model cards for the working paper

> Danil M. Tarasov and Gleb E. Noskov (2026). **Three Hours of Echo: Policy-Message Alignment around Bank of Russia
> Decisions on Telegram.** SSRN Working Paper. Not peer-reviewed.

The paper follows five messages that the Bank of Russia repeated at its rate decisions in 2023–2024 through 936,208
posts of 95 large Russian-language Telegram channels (June 2023 to August 2024): a pre-filter, two fine-tuned ruBERT
classifiers (which message a post addresses, and whether it aligns with the message), an event analysis around rate
decisions, the observed network of forwards and text copies between channels, a multivariate Hawkes process on posting
times and a comparison with household inflation expectations.

- Archived release: Zenodo, concept DOI https://doi.org/10.5281/zenodo.24711782 (all versions); use version 1.0.1 or later
- Licenses: code MIT (`LICENSE`); data, codebook and documentation CC BY 4.0 (`LICENSE-DATA`)
- How to cite: `CITATION.cff`
- Changes between versions: `CHANGELOG.md`
- Interactive channel network: `docs/interactive_network.html` (also published with GitHub Pages)

## Data policy

**No post texts.** The texts belong to the channels, and Telegram's terms do not allow their republication. The
repository contains identifiers (`channel_id`, `message_id`), publication times, recorded view and forward counts,
pre-filter flags, model probabilities and labels, the language-model (silver) labels, link tables and the results
tables of the paper. Texts can be retrieved by identifier with `code/rehydrate/rehydrate.py`; posts deleted or edited
since the collection (June 2026) will be missing or differ.

**Seven channels are identified by id only.** Four media channels operating from outside Russia and one aggregator
channel (`unnamed_on_figures = 1` in `data/channels.csv`) are not named in the paper. Two more channels were checked
against the Russian registers on 1 December 2026 and are identified by id only from version 1.0.1: one personal channel of
the panel and one channel of the May 2026 list that is not in the corpus. In the released data the names of all seven
are replaced by `channel_<id>` in every table and script, and their usernames are not given. The pseudonymization was
applied after `code/dehydrate/build_release_data.py` and does not change any result (`run_all.sh` reproduces the same
numbers before and after it). Their posts cannot be rehydrated by username from this repository.

**Sources outside the panel are identified by id only.** Of the 60,157 forwards in `data/links/forwards_posts.parquet`,
most come from about 2,900 channels outside the panel; for those sources only `src_id` is released, without username or
title. No analysis of the paper uses them.

Also not redistributed: the raw Telethon dump, the collector's Telegram login file and any API credentials; the inFOM
survey workbooks and the Bank of Russia's meeting documents, which are public at
[cbr.ru](https://www.cbr.ru/analytics/dkp/inflationary_expectations/) (monthly `stat_Infl_exp_YY-MM.xlsx`) and
[cbr.ru/press](https://www.cbr.ru/press/keypr/). Derived monthly aggregates used by the scripts are released
(`data/external/`, `data/tables/paper/07_monthly_panel.csv`).

## Where each quality metric comes from

Table A6 of the paper; full version in `data/tables/preprint_en/09_metric_provenance.csv`.

- **Message classifier F1** (0.844 / 0.533 / 0.495 / 0.555 / 0.853 for the five messages) is computed on the 4,280
  post-filter candidates of the test part (`data/labels/topic_test_candidates_predictions.parquet`). The working
  thresholds 0.80 / 0.85 / 0.90 / 0.93 / 0.95 were **chosen on this same sample**
  (`code/train/topic_thresholds_on_test_candidates.ipynb`), so these values are agreement on the threshold-selection
  sample, not an independent test. The threshold-free macro PR-AUC on the same sample is 0.685. Exact text repeats
  between training and test change F1 by at most 0.02; near duplicates were not removed; no meeting was held out.
- **Direction classifier** accuracy 0.762, macro-F1 0.756 on 865 held-out test pairs (checkpoint chosen on 526
  validation pairs); random split of the same labeled slices.
- **Chained pipeline** accuracy 0.846 on 538 covered pairs (0.535 counting missed pairs as errors) is a historical
  diagnostic: 433 of the 538 pairs lie in the direction classifier's training pool
  (`data/tables/preprint_en/08_split_intersection.csv`, Table A4).
- **Author-led blind check**: 133 message-level observations, 34 judged neutral; agreement with the silver label in 60 of
  77 comparable observations and with the direction classifier in 41 of 50 (`validation/author_led_blind_check_A5.csv`,
  Table A5). Carried out mainly by the lead author; not an independent validation.
- **Labeler-run comparisons** (Table A1) are agreement between language-model runs on the 15 December 2023 slice, not
  accuracy (`data/tables/preprint_en/11_A1_F1_check.csv`).

A protocol for coding by annotators outside the project (stratified sample of 400 posts, neutral class, fields for the
causes a post names) is in `validation/`; Section 8 of the paper describes it as the next step.

## Reproducibility levels

| Level | From → to | What you need | Status |
|---|---|---|---|
| 1 | released tables → figures | this repository | **reached**: `code/figures/figures_en.py` draws all figures of the paper from `data/tables/` |
| 2 | released labels and link metadata → the paper's numbers and tables | this repository | **reached for Sections 3–6 and Appendices A–D** except the steps marked below; checked number by number by `code/check_against_released.py` |
| 3 | texts → labels | rehydrated texts, the two models on Hugging Face, the pre-filter model | possible, not tested here: rehydrate and run the inference notebooks with the working thresholds |
| 4 | texts + silver labels → trained models | rehydrated texts, a GPU | possible, not exact: split identifiers and silver labels are released (`data/labels/`); deleted posts and GPU non-determinism prevent an exact copy |

Test run on the released data (1 December 2026, macOS, Python 3.13.5): every number that the level-2 scripts regenerate
(903 registry entries of scripts 01–06, 12 and the `en_` checks) equals the released value, and 34 of the 35 regenerated
tables equal the released ones; the footnote table lacks two rows that need the meeting documents. Items that need texts,
the inFOM workbooks or the Bank of Russia documents are reported as "not regenerated".

### Figures of the paper

| Paper | `figures_en.py` key | Output file (`outputs/figures_en/`) |
|---|---|---|
| Figure 1. Key rate, inflation and household expectations | `1` | `fig01_context` |
| Figure 2. Labeling scheme | `2` | `fig02_labelling_scheme` |
| Figure 3. Echo by message | `3` | `fig03_echo_by_message` |
| Figure 4. Net tone over time | `4` | `fig04_net_tone` |
| Figure 5. Coverage and alignment around decisions | `5` | `fig05_first_hours` |
| Figure 6. Decomposition of the decline in demand-message echo | `6` | `fig06_decomposition` |
| Figure 7. Coverage and echo by channel type | `7` | `fig07_channel_types` |
| Figure 8. Forwards and copies within the panel | `8` | `fig08_network` (interactive version: `code/figures/interactive_network.py`) |
| Figure 9. Flows between network groups | `9` | `fig09_network_groups` |
| Figure 10. Reuse links by message and source group | `10` | `fig10_links_by_message` |
| Figure 11. Timing model on a decision day and against the network | `11` | `fig11_dec15_and_ranks` |
| Figure 12. The egg-price episode | `12` | `fig12_eggs` |
| Figure B1. Hawkes excitation matrices, 40 channels | `B1` | `figB1_influence_matrices` |
| Figure E1. Household expectations series | `E1` | `figE1_infom` |
| Figure E2. Expectations and media measures | `E2` | `figE2_expectations_links` |

### Scripts behind each part of the paper

| Part of the paper | Script(s) | Level with this repository alone |
|---|---|---|
| Data and corpus counts (Section 3, Table 1, Table D1) | `01_data_and_labels.py`, `12_table_1.py` | 2 |
| Echo by message and robustness (Section 6.1, Figures 3–4) | `02_echo_by_message.py` | 2 |
| First hours after the release, placebo, phases, spike days (Section 6.2, Table 2, Figure 5) | `03_first_hours_window.py`, `en_03_hourly_profile_from_release.py`, `en_10_first_day_share_base.py`, `en_12_echo_by_phase.py` | 2 |
| — Rosstat-Wednesday check and the Bank of Russia's own channel | last two blocks of `03_first_hours_window.py` | needs rehydrated texts |
| Within-channel decomposition (Section 6.3, Figure 6) | `en_07_t4_decomposition.py` | 2 |
| Quotation check of the first hours, causes named (Table D4), echo by owner group (Table D3) | `13_additional_checks.py` | needs rehydrated texts and release texts; output tables released |
| Channel types (Section 6.4, Figure 7, Table D2) | `02_echo_by_message.py`, `05_link_network.py` | 2 |
| Observed network, mutual-copy cluster, sign flips (Section 6.5, Figures 8–10, Appendix C, Tables C1–C2, D5) | `05_link_network.py`, `en_15_network_group_matrix.py` | 2 |
| Hawkes model and comparison with the network (Section 6.6, Figure 11, Appendix B) | `06_hawkes_and_network.py`, `en_06a_…`, `en_06b_…`, `hawkes_fit.py` | 2 (`06` re-estimates the model; `en_06b` uses the saved parameters) |
| 40-channel matrices (Figure B1, Table B1) | `june2026_hawkes40/` | 2 |
| Household expectations (Section 6.7, Appendix E) | `07_expectations_link.py`, `09_awareness_infom.py` | 2 after downloading the inFOM workbooks from cbr.ru into `data/external/infom/` |
| Egg-price episode (Section 6.8, Figure 12) | `08_symbolic_good_eggs.py` | needs rehydrated texts; output tables released |
| Labeling quality (Appendix A, Tables A1–A6) | `en_08_split_intersection.py`, `en_09_metric_provenance.py`, `en_11_table_A1_f1_check.py`, `en_A_train_test_text_overlap.py`, stored predictions in `data/labels/` | 2, except Table A1, which needs the labeler run files |
| Exploratory follow-up regression (Appendix F) | `04_response_volume.py` | 2 |

## How to run

Requirements: Python 3.13 (tested with Python 3.13.5, pandas 2.2.3, numpy 2.1.3, scipy 1.15.3, pyarrow 24.0.0,
matplotlib 3.10.0, networkx 3.4.2, statsmodels 0.14.4); `pip install -r requirements.txt`. Figure 2 is HTML rendered
with playwright and Google Chrome when available, otherwise drawn with matplotlib. Rehydration needs Telethon; inference
and training need torch and transformers (see the notebooks).

```bash
# from the repository root
PY=python3 bash code/run_all.sh            # levels 1 and 2, then a comparison with the released numbers
PY=python3 bash code/run_all.sh figures    # level 1 only
PY=python3 bash code/run_all.sh analysis   # level 2 only
python3 -I code/analysis/02_echo_by_message.py      # any single script
python3 -I code/figures/figures_en.py 6             # one figure
```

Everything is written to `outputs/` (not part of the repository). `code/check_against_released.py` compares every
regenerated number (`outputs/registry/`) and table with the released ones (`data/registry/`, `data/tables/`) and writes
`outputs/check_against_released.csv`. The full run takes about 15 minutes on a laptop, most of it the Hawkes estimation
and the network layout.

### Rehydrating texts (optional)

```bash
pip install telethon
export TG_API_ID=...            # your own credentials from https://my.telegram.org
export TG_API_HASH=...
export TG_SESSION_PATH=~/.cbr_rehydrate/telegram   # Telethon's login file is kept outside the repository
python3 code/rehydrate/rehydrate.py --subset relevant     # 32,573 posts; or: reference, topic_split, all
```

The script writes `data/rehydrated/texts.parquet` (ignored by git). Never commit it, the login file or the credentials.
After rehydration, `run_all.sh` also runs the text-dependent scripts.

## Repository layout

```
README.md  LICENSE  LICENSE-DATA  CITATION.cff  CHANGELOG.md  requirements.txt
codebook/   CODEBOOK_EN.md (five messages, direction rules), codebook_ru.md (original),
            PROMPTS_EN.md (summary of the labeling instructions), prompts_ru/ (original instructions, unchanged),
            COLUMN_DICTIONARY.md (same as data/DATA_DICTIONARY.md)
data/       channels.csv, DATA_DICTIONARY.md
            corpus_index/   936,208 posts: ids, time, views, forwards, pre-filter and relevance flags
            labels/         32,573 selected posts with probabilities and directions; 5,257 silver-labeled posts;
                            message- and direction-classifier splits; message-classifier predictions on test candidates
            links/          forward headers, post-level forwards and copies, channel-level edges
            tables/         paper/ (results tables and saved Hawkes parameters), preprint_en/ (checks added in the
                            English version), figure_inputs/
            registry/       every number of the paper with the script that produces it (jsonl)
            external/       public series used by the scripts (key rate, Bank of Russia calendar, Rosstat CPI and weekly
                            prices, enterprise monitoring, OFZ-IN breakeven inflation, inFOM aggregates)
code/       analysis/       the paper's scripts (common.py: paths and shared definitions), en_* checks, hawkes_fit.py,
                            june2026_hawkes40/ (Figure B1 estimates)
            figures/        figures_en.py (all figures), interactive_network.py; ru/ (Russian figures of earlier versions)
            collect/        Telethon collector
            prefilter/      re-implemented topic classifier and economic-news classifier (pre-filter)
            train/          BERT training and inference notebooks (outputs stripped), split and evaluation scripts
            annotate/       orchestration of the language-model labeling (chunking, assembly, revision)
            network_atlas/  scripts that built the link tables from the raw dump (provenance; need the raw dump)
            dehydrate/      how the released tables were built from the private working copy (provenance)
            (provenance scripts in prefilter/, train/ and network_atlas/ expect their private inputs under ./work/)
            rehydrate/      rehydrate.py
            run_all.sh, check_against_released.py
docs/       interactive_network.html
models/     MODEL_CARD_topic.md, MODEL_CARD_direction.md
validation/ protocol for outside annotators, sample identifiers, author-led blind check (Table A5)
```

File names are in English. Column names of the results tables and keys of the number registry stay in Russian because
the scripts read them; `data/DATA_DICTIONARY.md` gives the English meaning of every column. In code and tables, t1…t5
are the five messages: t1 rate high for long, t2 4% target stays, t3 saving pays, t4 demand-driven inflation, t5 end of
subsidized mortgages.

## Models

| Model | Hugging Face | Base | Card |
|---|---|---|---|
| Message classifier (which of the five messages) | [`DanilTarasov/cbr-telegram-message-classifier`](https://huggingface.co/DanilTarasov/cbr-telegram-message-classifier) | `ai-forever/ruBert-base` | `models/MODEL_CARD_topic.md` |
| Direction classifier (towards / against, per message) | [`wairado/post_direction_notator`](https://huggingface.co/wairado/post_direction_notator) | `ai-forever/ruBert-base` | `models/MODEL_CARD_direction.md` |

Revisions: message classifier `45868f4a6ec592846aff4e7d57b46fff618c01ec`; direction classifier
`69bcd50ab6a373361515fdc1570a08da92db58ca`. Load with `revision=...`; later revisions change only the model cards.

The pre-filter's trained topic classifier (`final_mixture.joblib`, 98 MB) is not included because of its size; it can be
retrained with `code/prefilter/topic_classifier_production/src/training/` from the training data released by Polekhina
and Guseva (2025), or obtained from the authors. The pre-filter decisions for every post are released (`prefilter_pass`,
`topic_any`, `is_econom` in `data/corpus_index/`).

## Collector

`code/collect/tg_cb_signal_searcher/` is a copy of the Telethon collector written by Gleb E. Noskov
([github.com/GlebSeverniy/tg_cb_signal_searcher](https://github.com/GlebSeverniy/tg_cb_signal_searcher), commit
`d550925`, May 2026, with later local changes to `download_tg_channels.py` and `extract_posts.py`). Changes in this copy:
no login file, logs, archives or data; a hard-coded local data path replaced by the current directory;
`configs/channels.txt` regenerated from `data/channels.csv` without the channels identified by id only;
`requirements.txt` converted to UTF-8. Credentials are read from the environment variables `TG_API_ID` and
`TG_API_HASH`. Channels were selected by subscribers in May 2026; views and forwards are counts at collection
(9–10 June 2026).

## Licenses

- Code: MIT, © 2026 Danil M. Tarasov and Gleb E. Noskov (`LICENSE`). The collector keeps its own MIT license.
- Data, codebook, prompt documentation, model cards: CC BY 4.0 (`LICENSE-DATA`).
- Not covered: post texts (not included), Bank of Russia and Rosstat source data, the inFOM survey files.

## Citation

```
Tarasov, D. M., & Noskov, G. E. (2026). Three Hours of Echo: Policy-Message Alignment around Bank of Russia Decisions
on Telegram. SSRN Working Paper.
Replication package: https://doi.org/10.5281/zenodo.24711782
```

## Notes

- All message and direction labels are model-generated, with the error rates above. Results about echo are statements
  about model-labeled posts, not about the true content of every post.
- Users who redistribute the channel list should check the current Russian registers before publication.
- Contact: Danil M. Tarasov, tarasoff.danil@gmail.com.
