# Labelling prompts: English summary

The reference labels were produced by language-model agents (Anthropic Claude models run through Claude Code)
that executed fixed Russian instructions over chunks of 20–25 posts. The original instruction files are in
`prompts_ru/` (unchanged except that nothing in them was secret: they contain no keys and no post texts); the
orchestration scripts that cut the posts into chunks and assemble the outputs are in `code/annotate/`. The labels
themselves are released by identifier in `data/labels/reference_sample_labels.parquet`. Post texts are not released;
to rerun a step, rehydrate the texts first (`code/rehydrate/`).

Language-model output is not deterministic, and the models used in May–June 2026 may no longer be available in the
same version, so rerunning the prompts gives similar but not identical labels. This is the one stage of the
pipeline that cannot be reproduced exactly; everything downstream starts from the released labels.

## The four instruction sets

| Folder in `prompts_ru/` | Step | Model named in the instructions | Unit | What it outputs |
|---|---|---|---|---|
| `1_relevance_reference_run_dec15/` (`prompt.md`, `AGENTS.md`, `CONTEXT_CBR.md`) | relevance and direction (+/−/0) for the five messages on the 6,007 posts around the 15 December 2023 meeting; the comparison run of Table A1 | Opus in this folder (the reference run of Table A1); according to Appendix A.2 of the paper, the dec15 slice of the reference sample used the same instructions run on Sonnet | chunks of 25 posts | per post and message: relevant, direction, reasoning |
| `2_relevance_skill_other_meetings/` (`SKILL.md`, `AGENTS_TEMPLATE.md`) | relevance only, slices around the other meetings and probe dates | Haiku, recall-oriented | chunks of 20–25 posts | per post and message: relevant |
| `3_direction/` (`AGENTS.md`, `CONTEXT_THEMES.md`) | direction (+/− only) for the messages already marked relevant, 5,257 posts | Sonnet | chunks of 20 posts, 263 chunks in 5 batches | one reasoning per post; '+' or '-' per listed message |
| `4_revision_t1_t4/` (`REVISE_AGENTS.md`) | revision of relevance for t1 (rate high for long) and t4 (demand-driven inflation) | Sonnet | chunks | keep or drop each t1/t4 label |

`CONTEXT_THEMES.md` is the codebook (`../codebook_ru.md`, translated in `../CODEBOOK_EN.md`). `CONTEXT_CBR.md`
gives the context of the 15 December 2023 decision and the same five subjects.

## Relevance instruction (translated excerpt)

> *Role.* You are an ordinary person scrolling a Telegram feed. Your task is to judge honestly how each post
> affects your own view on five subjects raised by the Bank of Russia. You do not classify the post by topic; you
> assess its effect on the perception of an ordinary reader.
>
> *Step 1, relevance.* "If I, as an ordinary person, read this post, would my view on subject X change in some
> way?" Indirect effects count.

## Direction instruction (translated excerpt)

> All posts in your chunk have already been judged relevant, and each post lists the messages it relates to. For
> each listed message decide in which direction the post shifts your personal perception relative to the Bank of
> Russia's message: towards it ("+") or against it ("-"). Do not redefine relevance and do not add or remove
> messages.
>
> Read the post as a living person and ask, for each listed message: after this post, did my feeling on the subject
> swing towards what the Bank wants to convey, or against it? What matters is the effect on perception, not the
> subject of the post. Decide for each message separately; one post can be "+" for one message and "-" for
> another. The scale is strictly binary: choose the side the post leans to more strongly and note doubt in the
> reasoning. Do not invent facts about the post.
>
> First write one reasoning for the whole post (one to three sentences, from the reader's point of view), then the
> directions. Output: a JSON array, one object per post in chunk order: `{"pk": ..., "reasoning": "...",
> "directions": {"t1": "+", "t4": "-"}}`, with exactly the listed messages as keys.

## Revision rule (translated excerpt)

> If the link between the post and the message has to be built through a chain of several assumptions, drop the
> label. A mere mention of the word "rate" is not enough for the rate message; the demand message requires that the
> post address the causes or nature of inflation or of price formation.

## Where the outputs went

The relevance and direction runs were merged by `code/annotate/*/build_output.py` into the reference sample; the
revision was applied by `code/annotate/4_revision_t1_t4/apply_revise.py` (statistics in `revise_stats.json`). The
LLM reasoning texts are not released: they paraphrase the posts.
