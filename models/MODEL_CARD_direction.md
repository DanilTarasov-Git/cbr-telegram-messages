# Bank of Russia messages in Telegram posts: direction classifier

Binary ruBERT classifier that codes whether a Russian-language Telegram post moves the reader towards (`+`) or against (`-`) one of five Bank of Russia policy messages (2023–2024). It is applied to post–message pairs selected by the message classifier [`DanilTarasov/cbr-telegram-message-classifier`](https://huggingface.co/DanilTarasov/cbr-telegram-message-classifier) and is one of the two classifiers behind the working paper *Three Hours of Echo: Policy-Message Alignment around Bank of Russia Decisions on Telegram*. The share of pairs coded `+` is what the paper calls echo.

| | |
|---|---|
| Base model | `ai-forever/ruBert-base` (12 layers, hidden size 768) |
| Task | binary classification of a post–message pair |
| Input | `[TOPIC=t_i] <post text>`, one row per post and message, so one post can get different directions for different messages |
| Labels | `-` (0): against the message; `+` (1): towards it; no neutral class |
| Language | Russian |
| Authors | Gleb E. Noskov, Danil M. Tarasov (HSE University, Moscow) |
| Paper | Tarasov, D. M., & Noskov, G. E. (2026). Three Hours of Echo: Policy-Message Alignment around Bank of Russia Decisions on Telegram. SSRN Working Paper. |
| Code and data | this repository, archived at https://doi.org/10.5281/zenodo.24711782 |
| License | MIT |

## Messages

t1 rate high for long; t2 4% target stays; t3 saving pays; t4 demand-driven inflation; t5 end of subsidized mortgages. The codebook states, for each message, what counts as moving the reader towards or against it (Appendix A.1 of the paper). Direction is alignment with the codebook's frame, not the author's intent or the reader's response.

## Training data

4,413 post–message pairs labeled for direction by Claude language models under a fixed codebook (silver labels): 2,627 towards and 1,786 against. Split into 3,022 training, 526 validation and 865 test pairs. Post texts are not redistributed; split identifiers are in the code repository.

## Training procedure

Cross-entropy with class weights 1.254 (`-`) and 0.832 (`+`); maximum length 512 tokens; 4 epochs; learning rate 2e-5; weight decay 0.01; best checkpoint by validation macro-F1 (epoch 2).

## Evaluation

On the 865 held-out silver-labeled test pairs: accuracy 0.762, macro-F1 0.756, ROC-AUC 0.828 (Table A3 of the paper).

| | predicted `-` | predicted `+` |
|---|---:|---:|
| silver `-` | 263 | 89 |
| silver `+` | 117 | 396 |

| Message | Test pairs | Accuracy | Macro-F1 |
|---|---:|---:|---:|
| t1 rate high for long | 240 | 0.788 | 0.744 |
| t2 4% target stays | 98 | 0.735 | 0.723 |
| t3 saving pays | 256 | 0.746 | 0.741 |
| t4 demand-driven inflation | 128 | 0.844 | 0.829 |
| t5 end of subsidized mortgages | 143 | 0.692 | 0.688 |

In an author-led blind check of 133 message-level observations, the annotator judged 34 neutral; where the annotator gave a sign, it agreed with this classifier in 41 of 50 comparable cases (82%; 95% Wilson interval 0.69–0.90). The check was carried out mainly by the lead author and is not an independent validation.

## Intended use

Aggregate shares of posts that retell one of the five messages in the regulator's frame, reported as model labels with the error rates above.

## Limitations

- Binary scale: weakly charged or neutral posts are forced to a side; about a quarter of the blind-check observations were judged neutral.
- Trained and evaluated on language-model labels; the test split is random within the labeled slices.
- For the demand message the against class mixes competing explanations, mixed explanations and news about single prices (Section 4.1 of the paper).
- Tied to the five messages of the 2023–2024 cycle; not a general stance or sentiment model.

## How to use

```python
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

repo = "wairado/post_direction_notator"
tok = AutoTokenizer.from_pretrained(repo)
model = AutoModelForSequenceClassification.from_pretrained(repo).eval()

text = "[TOPIC=t3] " + "Ставки по вкладам выросли до 16%: самое время откладывать"
with torch.no_grad():
    p_towards = torch.softmax(model(**tok(text, truncation=True, max_length=512, return_tensors="pt")).logits, -1)[0, 1].item()
direction = "+" if p_towards >= 0.5 else "-"
```

## Citation

```bibtex
@techreport{tarasov_noskov_2026_echo,
  author      = {Tarasov, Danil M. and Noskov, Gleb E.},
  title       = {Three Hours of Echo: Policy-Message Alignment around Bank of Russia Decisions on Telegram},
  institution = {SSRN},
  type        = {Working Paper},
  year        = {2026}
}
```
