# Bank of Russia messages in Telegram posts: message classifier

Multi-label ruBERT classifier that decides which of five Bank of Russia policy messages (2023–2024) a Russian-language Telegram post addresses. It is one of the two classifiers behind the working paper *Three Hours of Echo: Policy-Message Alignment around Bank of Russia Decisions on Telegram*; the other one, which codes whether a post aligns with a message, is [`wairado/post_direction_notator`](https://huggingface.co/wairado/post_direction_notator).

| | |
|---|---|
| Base model | `ai-forever/ruBert-base` (12 layers, hidden size 768) |
| Task | multi-label classification, sigmoid output per message |
| Language | Russian |
| Authors | Danil M. Tarasov, Gleb E. Noskov (HSE University, Moscow) |
| Paper | Tarasov, D. M., & Noskov, G. E. (2026). Three Hours of Echo: Policy-Message Alignment around Bank of Russia Decisions on Telegram. SSRN Working Paper. |
| Code and data | this repository, archived at https://doi.org/10.5281/zenodo.24711782 |
| License | MIT |

## Labels and working thresholds

| Output | Message | Working threshold |
|---|---|---:|
| t1 | rate high for long: the policy rate will stay high for an extended period | 0.80 |
| t2 | 4% target stays: the 4% inflation target is not up for revision | 0.85 |
| t3 | saving pays: saving is attractive because real rates are positive | 0.90 |
| t4 | demand-driven inflation: strong domestic demand is the main source of inflation | 0.93 |
| t5 | end of subsidized mortgages: the era of mass subsidized mortgages is ending | 0.95 |

A post carries a message if its probability is at least the working threshold. All results of the paper use these thresholds; applied to the released probabilities they reproduce the released labels exactly. The full codebook is in Appendix A.1 of the paper and in the code repository.

## Training data

66,180 posts of 95 large Telegram channels, June 2023 to August 2024, from slices around rate decisions and probe dates between them. 28,051 were labeled for relevance by Claude language models under a fixed codebook (silver labels); 3,433 carry at least one message (positives: 1,219, 506, 1,302, 648 and 738 for t1–t5). Posts rejected by the pre-filter enter as weak negatives with weight 0.2. Split: 52,946 training and 13,234 test posts, stratified by label combination, seed 42; 15% of the training part held out for validation. Post texts are not redistributed; split identifiers are in the code repository.

## Training procedure

Binary cross-entropy with `pos_weight` equal to the square root of the class ratio, capped at 15; maximum length 512 tokens; 4 epochs; learning rate 2e-5; weight decay 0.01; best checkpoint by validation macro PR-AUC.

## Evaluation

Agreement with silver labels on the 4,280 test posts passed by the pre-filter, at the working thresholds (Table A2 of the paper). The thresholds were chosen on this same sample, so these values are agreement on the threshold-selection sample, not an independent test (Table A6 of the paper).

| Message | Silver positives | Predicted | Correct | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| t1 rate high for long | 239 | 261 | 211 | 0.808 | 0.883 | 0.844 |
| t2 4% target stays | 96 | 69 | 44 | 0.638 | 0.458 | 0.533 |
| t3 saving pays | 251 | 165 | 103 | 0.624 | 0.410 | 0.495 |
| t4 demand-driven inflation | 123 | 97 | 61 | 0.629 | 0.496 | 0.555 |
| t5 end of subsidized mortgages | 142 | 137 | 119 | 0.869 | 0.838 | 0.853 |
| micro average | 851 | 729 | 538 | 0.738 | 0.632 | 0.681 |
| macro average | | | | 0.714 | 0.617 | 0.656 |

Threshold-free macro PR-AUC on the same sample is 0.685; any-message F1 is 0.769. Removing test texts that repeat a training text changes F1 by at most 0.02.

## Intended use

Aggregate, descriptive measurement of how often Russian-language Telegram posts of 2023–2024 address these five messages, as input to the direction classifier. Outputs should be reported as model labels.

## Limitations

- Evaluated against language-model labels, not human ground truth.
- Recall is low for t2, t3 and t4 (0.41–0.50), so counts of these messages miss part of the relevant posts.
- The split is random within the labeled slices; performance on rate decisions not seen in training has not been tested.
- The messages belong to the 2023–2024 tightening cycle; the model should not be applied to other periods or central banks without new labels.

## How to use

```python
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

repo = "DanilTarasov/cbr-telegram-message-classifier"
tok = AutoTokenizer.from_pretrained(repo)
model = AutoModelForSequenceClassification.from_pretrained(repo).eval()

thresholds = [0.80, 0.85, 0.90, 0.93, 0.95]
text = "ЦБ сохранит жесткую политику, пока инфляция не вернется к цели"
with torch.no_grad():
    p = torch.sigmoid(model(**tok(text, truncation=True, max_length=512, return_tensors="pt")).logits)[0]
labels = [f"t{i+1}" for i, (pi, th) in enumerate(zip(p.tolist(), thresholds)) if pi >= th]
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
