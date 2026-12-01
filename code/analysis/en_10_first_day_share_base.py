# Preprint check (second version, closed computation 4). Runs on the released data of this repository. Original file: код/10_base_of_shares_34_62.py
"""Закрытое вычисление 4 второй версии. База усреднения долей «34% пар первых суток в первый час, 62% в первые три часа».
По таблице результаты/03_hourly_profile_from_release_by_meeting.csv считаются два варианта: объединённая доля по
десяти заседаниям (сумма пар первого часа ко всем парам первых суток, то есть отношение средних) и среднее долей по
заседаниям. Реестр НИРС (первые_сутки_доля_в_первый_час_% = 33.58, …_в_три_часа_% = 62.36) соответствует объединённой доле.
Выход: результаты/10_base_of_shares_34_62.csv, реестр 10_base_of_shares_34_62.jsonl.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("10_base_of_shares_34_62")
p = pd.read_csv(RES_EN / "03_hourly_profile_from_release_by_meeting.csv")
d = p[(p.час_от_релиза >= 0) & (p.час_от_релиза < 24)]
day = d.groupby("заседание").пар.sum(); h0 = d[d.час_от_релиза == 0].groupby("заседание").пар.sum()
h3 = d[d.час_от_релиза < 3].groupby("заседание").пар.sum()
tab = pd.DataFrame({"пар_первые_сутки": day, "пар_первый_час": h0, "пар_первые_3ч": h3,
                    "доля_первый_час_%": 100 * h0 / day, "доля_3ч_%": 100 * h3 / day}).reset_index()
pooled1 = 100 * h0.sum() / day.sum(); pooled3 = 100 * h3.sum() / day.sum()
mean1 = float((100 * h0 / day).mean()); mean3 = float((100 * h3 / day).mean())
summary = pd.DataFrame([{"заседание": "объединённая доля (сумма по десяти заседаниям)", "пар_первые_сутки": int(day.sum()),
                         "пар_первый_час": int(h0.sum()), "пар_первые_3ч": int(h3.sum()), "доля_первый_час_%": pooled1, "доля_3ч_%": pooled3},
                        {"заседание": "среднее долей по заседаниям", "пар_первые_сутки": None, "пар_первый_час": None, "пар_первые_3ч": None,
                         "доля_первый_час_%": mean1, "доля_3ч_%": mean3}])
out = pd.concat([tab, summary], ignore_index=True)
t = save_tab(out, "10_base_of_shares_34_62.csv")
E = "описательный факт (пары первых суток по десяти плановым заседаниям, интервалы от 13:30)"
reg.num("первые_сутки_объединённая_доля_первый_час_%", pooled1, E, t, nd=1, note="база текста: сумма по заседаниям; совпадает с реестром НИРС 33.58")
reg.num("первые_сутки_объединённая_доля_три_часа_%", pooled3, E, t, nd=1, note="совпадает с реестром НИРС 62.36")
reg.num("первые_сутки_среднее_долей_первый_час_%", mean1, E, t, nd=1)
reg.num("первые_сутки_среднее_долей_три_часа_%", mean3, E, t, nd=1)
reg.num("первые_сутки_пар_всего_десять_заседаний", int(day.sum()), E, t, nd=0)
reg.num("первые_сутки_пар_в_среднем_на_заседание", float(day.mean()), E, t, nd=1)
reg.save()
print(out.round(1).to_string(index=False))
