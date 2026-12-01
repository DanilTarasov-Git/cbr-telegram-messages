# Preprint check (stage 2a, item 6): sensitivity of the Hawkes-versus-network channel comparison to normalisation,
# on the saved table 06_channels_model_and_network.csv (the model is not re-estimated). Runs on the released data.
# Original file: код/06a_sensitivity_model_and_network.py
"""Этап 2а, пункт 6. Чувствительность сравнения модели Хоукса с сетью к нормировке, на сохранённой таблице
`ЦБ_статья_итог/результаты/таблицы/06_channels_model_and_network.csv` (модель не переоценивается).
Выход: результаты/06a_sensitivity_model_and_network.csv, реестр 06a_sensitivity_model_and_network.jsonl.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa
from scipy import stats

reg = Registry("06a_sensitivity_model_and_network")
ch = pd.read_csv(prj.REF_TAB / "06_channels_model_and_network.csv")  # repository: released table
rows = []
for label, x, y in [("сохранённое сравнение: влияние на пост против сырого веса сети", ch.влияние_модели, ch.исходящий_сетевой_вес),
                    ("влияние модели × число релевантных постов против сырого веса сети", ch.влияние_модели * ch.постов, ch.исходящий_сетевой_вес),
                    ("влияние на пост против веса сети на релевантный пост канала", ch.влияние_модели, ch.исходящий_сетевой_вес / ch.постов)]:
    r = stats.spearmanr(x, y)
    top_m = set(np.argsort(-x.values)[:5]); top_n = set(np.argsort(-y.values)[:5])
    rows.append({"сравнение": label, "спирмен": r.correlation, "p": r.pvalue, "общих_в_первой_пятёрке": len(top_m & top_n)})
out = pd.DataFrame(rows)
t = save_tab(out, "06a_sensitivity_model_and_network.csv")
reg.num("чувствительность_сохранённое_спирмен", out.спирмен[0], "корреляция (сохранённая таблица)", t, nd=2)
reg.num("чувствительность_сохранённое_p", out.p[0], "корреляция (сохранённая таблица)", t, nd=2)
reg.num("чувствительность_модель_на_объём_спирмен", out.спирмен[1], "корреляция (сохранённая таблица)", t, nd=2)
reg.num("чувствительность_модель_на_объём_p", out.спирмен[1] * 0 + out.p[1], "корреляция (сохранённая таблица)", t, nd=2)
reg.num("чувствительность_сеть_на_пост_спирмен", out.спирмен[2], "корреляция (сохранённая таблица)", t, nd=2)
reg.num("чувствительность_сеть_на_пост_p", out.p[2], "корреляция (сохранённая таблица)", t, nd=2)
reg.save()
print(out.round(3).to_string(index=False))
