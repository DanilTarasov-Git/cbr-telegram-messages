# Household awareness of the 4% target and information sources (inFOM).
# NEEDS the monthly inFOM workbooks stat_Infl_exp_23-06 ... 24-08.xlsx from cbr.ru in data/external/infom/.
# Output table 09_awareness.csv is released. Original file: 09_awareness.py
"""Р9. Информированность населения по опросам инФОМ (население в целом, лист «Таблица»):
доля правильно называющих цель Банка России (4%) и доли источников, которые учитывают при оценке будущих цен."""
import sys, glob, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa

reg = Registry("09_awareness")
QT = "По Вашему мнению, на каком уровне Банк России"
QS = "Какую информацию Вы прежде всего учитываете"
rows = []
for f in sorted(glob.glob(str(INFOM_DIR / "stat_Infl_exp_*.xlsx"))):
    m = "20" + re.search(r"(\d\d-\d\d)", Path(f).name).group(1)
    t = pd.read_excel(f, sheet_name="Таблица", header=None)
    lab = t[0].astype(str).str.strip()
    r = {"month": m}
    ix = lab[lab.str.startswith(QT)].index
    if len(ix):
        blk = t.iloc[ix[0] + 1: ix[0] + 6]
        get = lambda s: float(blk[blk[0].astype(str).str.startswith(s)][1].iloc[0]) if blk[0].astype(str).str.startswith(s).any() else np.nan  # noqa
        r["знают_цель_%"] = get("правильный ответ")
        r["не_задавался_%"] = get("вопрос не задавался")
    ix = lab[lab.str.startswith(QS)].index
    if len(ix):
        blk = t.iloc[ix[0] + 1: ix[0] + 13]
        g = lambda s: float(blk[blk[0].astype(str).str.startswith(s)][1].iloc[0]) if blk[0].astype(str).str.startswith(s).any() else np.nan  # noqa
        r["личный_опыт_%"] = g("мой личный опыт")
        r["сми_о_росте_цен_%"] = g("сообщения о росте цен")
        r["официальные_данные_%"] = g("официальные данные")
    rows.append(r)
d = pd.DataFrame(rows)
t = save_tab(d, "09_awareness.csv")
E = "описательный факт (инФОМ)"
x = d.dropna(subset=["знают_цель_%"])
reg.num("волн_с_вопросом_о_цели", len(x), E, t, nd=0)
reg.num("знают_цель_среднее_%", x["знают_цель_%"].mean(), E, t, nd=1)
reg.num("знают_цель_среди_спрошенных_среднее_%", (100 * x["знают_цель_%"] / (100 - x["не_задавался_%"])).mean(), E, t, nd=0)
y = d.dropna(subset=["сми_о_росте_цен_%"])
reg.num("волн_с_вопросом_об_источниках", len(y), E, t, nd=0)
reg.num("учитывают_сми_о_росте_цен_среднее_%", y["сми_о_росте_цен_%"].mean(), E, t, nd=0)
reg.num("учитывают_личный_опыт_среднее_%", y["личный_опыт_%"].mean(), E, t, nd=0)
reg.num("учитывают_официальные_данные_среднее_%", y["официальные_данные_%"].mean(), E, t, nd=0)
reg.save()
print(d.round(1).to_string())
