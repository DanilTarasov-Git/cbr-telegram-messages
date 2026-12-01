# Preprint check (second version, closed computation 6). Runs on the released data of this repository. Original file: код/12_echo_phases_t4.py
"""Закрытое вычисление 6 второй версии. Фазовые доли эха по всем посылам и всем пяти фазам вокруг десяти плановых
заседаний из уже существующей таблицы проекта ЦБ_статья_итог/результаты/таблицы/03_echo_by_phase.csv, чтобы одна и та же
пятёрка чисел посыла о спросе (сутки до; 0–3 часа; часы 3–24; сутки 2–3; сутки 4–5) стояла в аннотации, разделе 6.2,
таблице 3 и заключении. Выход: результаты/12_echo_phases_by_message.csv (широкая таблица для статьи), реестр 12_echo_phases_t4.jsonl.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_en import *  # noqa

reg = Registry("12_echo_phases_t4")
import os
ph = pd.read_csv((prj.TAB if os.environ.get("FIGURES_FROM_OUTPUTS") == "1" else prj.REF_TAB) / "03_echo_by_phase.csv")  # repository: released table by default
ORDER = ["сутки до", "первые 3 часа", "часы 3–24", "сутки 2–3", "сутки 4–5"]
EN = {"сутки до": "day_before", "первые 3 часа": "h0_3", "часы 3–24": "h3_24", "сутки 2–3": "days_2_3", "сутки 4–5": "days_4_5"}
wide = []
for tk in ["t1", "t2", "t3", "t4", "t5", "все"]:
    r = {"посыл": tk}
    for f in ORDER:
        s = ph[(ph.фаза == f) & (ph.посыл == tk)].iloc[0]
        r[f"эхо_{EN[f]}_%"] = s["эхо_%"]; r[f"пар_{EN[f]}"] = int(s["пар"])
    wide.append(r)
out = pd.DataFrame(wide)
t = save_tab(out, "12_echo_phases_by_message.csv")
E = "описательный факт (таблица фаз проекта, десять плановых заседаний)"
for r in wide:
    for f in ORDER:
        reg.num(f"фаза_{EN[f]}_{r['посыл']}_эхо_%", r[f"эхо_{EN[f]}_%"], E, t, nd=0)
        reg.num(f"фаза_{EN[f]}_{r['посыл']}_пар", r[f"пар_{EN[f]}"], E, t, nd=0)
t4 = out[out.посыл == "t4"].iloc[0]
reg.num("пятёрка_t4_эхо_по_фазам_%", " → ".join(f"{t4[f'эхо_{EN[f]}_%']:.0f}" for f in ORDER), E, t,
        note="сутки до → 0–3 ч → 3–24 ч → сутки 2–3 → сутки 4–5; одна и та же пятёрка в аннотации, 6.2, таблице 3 и заключении")
reg.save()
print(out.round(1).to_string(index=False))
