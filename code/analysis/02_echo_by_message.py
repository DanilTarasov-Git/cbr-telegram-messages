# Echo by message (Table 1, Figure 2): shares towards the message by posts and views, channel bootstrap, robustness.
# Runs on the released data. Original file: 02_echo_by_message.py
"""Р2. Эхо по посылам: доли «к посылу» по постам и просмотрам, кластерный бутстреп по каналам,
уверенные пары, поправка на ошибки модели направления, устойчивость к порогу, каналам и месяцам."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import *  # noqa

reg = Registry("02_echo_by_message")
pr = pairs_long()
pr = pr[pr.month.isin(MONTHS)]
rng = np.random.default_rng(SEED)
E = "описательный факт по меткам моделей"
rows = []
for tk in TKEYS:
    s = pr[pr.theme == tk]
    echo = 100 * s.plus.mean()
    echo_v = 100 * wmean(s.plus, s.views)
    # кластерный бутстреп по каналам
    g = s.groupby("channel_id").agg(k=("plus", "sum"), n=("plus", "size"), kv=("views", lambda x: 0), )
    kk = s.groupby("channel_id").plus.sum().values; nn = s.groupby("channel_id").size().values
    bs = []
    for _ in range(2000):
        idx = rng.integers(0, len(nn), len(nn))
        bs.append(100 * kk[idx].sum() / nn[idx].sum())
    lo, hi = np.percentile(bs, [2.5, 97.5])
    conf = s[s.margin >= 0.5]
    echo_conf = 100 * conf.plus.mean()
    rg = 100 * rogan_gladen(s.plus.mean())
    # пороги
    p95 = 100 * s[s.prob >= max(0.95, THRESH[tk])].plus.mean()
    p99 = 100 * s[s.prob >= 0.99].plus.mean()
    # исключение каналов и месяцев
    dch = max(abs(100 * s[s.channel_id != ch].plus.mean() - echo) for ch in s.channel_id.unique())
    dchv = max(abs(100 * wmean(s[s.channel_id != ch].plus, s[s.channel_id != ch].views) - echo_v) for ch in s.channel_id.unique())
    dmo = max(abs(100 * s[s.month != m].plus.mean() - echo) for m in MONTHS)
    rows.append({"посыл": tk, "имя": SHORT[tk], "пар": len(s), "доля_пар_%": 100 * len(s) / len(pr), "доля_просмотров_%": 100 * s.views.sum() / pr.views.sum(),
                 "эхо_посты_%": echo, "ниж_%": lo, "верх_%": hi, "эхо_просмотры_%": echo_v,
                 "эхо_уверенные_%": echo_conf, "уверенных_пар": len(conf), "эхо_поправка_%": rg, "эхо_порог95_%": p95, "эхо_порог99_%": p99,
                 "макс_сдвиг_без_канала_пп": dch, "макс_сдвиг_без_канала_просм_пп": dchv, "макс_сдвиг_без_месяца_пп": dmo,
                 "разница_просм_минус_посты_пп": echo_v - echo})
df = pd.DataFrame(rows)
t = save_tab(df, "02_echo_by_message.csv")
for _, r in df.iterrows():
    k = r.посыл
    reg.num(f"пар_{k}", int(r.пар), E, t, nd=0)
    reg.num(f"доля_пар_{k}_%", r["доля_пар_%"], E, t)
    reg.num(f"доля_просмотров_{k}_%", r["доля_просмотров_%"], E, t)
    reg.num(f"эхо_{k}_посты_%", r["эхо_посты_%"], E, t, nd=0)
    reg.num(f"эхо_{k}_посты_точно_%", r["эхо_посты_%"], E, t, nd=1)
    reg.num(f"эхо_{k}_ниж_%", r["ниж_%"], "интервал кластерного бутстрепа по каналам", t, nd=0)
    reg.num(f"эхо_{k}_верх_%", r["верх_%"], "интервал кластерного бутстрепа по каналам", t, nd=0)
    reg.num(f"эхо_{k}_просмотры_%", r["эхо_просмотры_%"], E, t, nd=0)
    reg.num(f"эхо_{k}_просмотры_точно_%", r["эхо_просмотры_%"], E, t, nd=1)
    reg.num(f"эхо_{k}_уверенные_%", r["эхо_уверенные_%"], E, t, nd=0)
    reg.num(f"эхо_{k}_поправка_%", r["эхо_поправка_%"], "оценка с поправкой Рогана — Гладена", t, nd=0)
    reg.num(f"эхо_{k}_порог99_%", r["эхо_порог99_%"], "проверка устойчивости", t, nd=0)
    reg.num(f"контрнарратив_{k}_посты_%", 100 - r["эхо_посты_%"], E, t, nd=0)
reg.num("макс_сдвиг_без_канала_пп", df["макс_сдвиг_без_канала_пп"].max(), "проверка устойчивости", t)
reg.num("макс_сдвиг_без_канала_просм_пп", df["макс_сдвиг_без_канала_просм_пп"].max(), "проверка устойчивости", t)
reg.num("макс_сдвиг_без_месяца_пп", df["макс_сдвиг_без_месяца_пп"].max(), "проверка устойчивости", t)
reg.num("макс_разница_просм_и_постов_пп", df["разница_просм_минус_посты_пп"].abs().max(), E, t)
order = lambda col: list(df.sort_values(col).посыл)  # noqa
same = all(order(c) == order("эхо_посты_%") for c in ["эхо_просмотры_%", "эхо_уверенные_%", "эхо_порог99_%"])
reg.num("порядок_посылов_одинаков_во_всех_проверках", int(same), "проверка устойчивости", t, nd=0)
reg.num("эхо_все_посты_%", 100 * pr.plus.mean(), E, t, nd=0)
reg.num("эхо_все_просмотры_%", 100 * wmean(pr.plus, pr.views), E, t, nd=0)

# медианы просмотров постов «к посылу» и «против»
mv = pr.groupby("plus").views.median()
reg.num("медиана_просмотров_к_посылу", mv[1], E, nd=0)
reg.num("медиана_просмотров_против", mv[0], E, nd=0)

# месячная устойчивость тона по причинам инфляции
mt = pr[pr.theme == "t4"].groupby("month").plus.mean() * 100
reg.num("эхо_t4_мин_месяц_%", mt.min(), E, nd=0)
reg.num("эхо_t4_макс_месяц_%", mt.max(), E, nd=0)
save_tab(pr.groupby(["theme", "month"]).agg(пар=("plus", "size"), эхо=("plus", "mean")).reset_index(), "02_echo_by_month.csv")
reg.save()
print(df.round(1).to_string())
print("same order", same)
