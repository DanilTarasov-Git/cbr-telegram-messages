"""Шаг 14. Сводная таблица атрибутов 95 каналов: аудитория, категория, тип владельца,
редакция или автор, политическая сторона по внешним разметкам, дата создания, смены username.

Источники (все внешние — открытые, см. описания в внешние_данные/):
  - подписчики: май 2026 (списки проекта), срезы TGStat и t.me (октябрь 2026, скрипт 08),
    датасет Kyrychenko (2024–2025);
  - категория TGStat (скрипт 08) и категория из списка проекта;
  - история username и названия (TGStat, скрипт 08);
  - дата создания канала и чат обсуждения (датасет Kyrychenko);
  - сторона и кластер по графу пересылок (датасет Kyrychenko, leiden_clusters.csv);
  - политическая позиция по экспертной разметке (датасет Tretiakov и др.);
  - тип владельца и аффилиация — ручная разметка ниже. Для каждой строки указан источник:
    описание самого канала (t.me/TGStat), публикация СМИ или энциклопедическая справка, либо
    «не установлено». Это текстовые атрибуты, а не вычисления; их доказательная сила — по колонке
    «источник сведений».

Выход: внешние_данные/владельцы_каналов/атрибуты_95_каналов.csv и результаты/таблицы/14_channel_attributes.csv
"""
from __future__ import annotations

import pandas as pd
import pyarrow.parquet as pq

from common import EXT, FULL, LINKS, TAB, TMP, fmt, log, register, reset_registry_for

SCRIPT = "14_channel_attributes.py"
OUTDIR = EXT / "владельцы_каналов"
OUTDIR.mkdir(exist_ok=True)

# username -> (тип владельца, аффилиация/автор, источник сведений, уровень свидетельства)
# уровни: «описание канала» — так канал представляет себя сам; «СМИ» — публикация с ссылкой;
# «справка» — общеизвестный факт о владельце издания, ссылка на энциклопедическую статью; «не установлено».
WIKI = "https://ru.wikipedia.org/wiki/"
MANUAL = {
    "tass_agency": ("государственное СМИ", "ТАСС, государственное информагентство", WIKI + "ТАСС", "справка"),
    "rian_ru": ("государственное СМИ", "РИА Новости, МИА «Россия сегодня»", WIKI + "РИА_Новости", "справка"),
    "rt_russian": ("государственное СМИ", "RT, АНО «ТВ-Новости»", WIKI + "RT_(телеканал)", "справка"),
    "radio_sputnik": ("государственное СМИ", "Радио Sputnik, МИА «Россия сегодня»", WIKI + "Sputnik_(радио)", "справка"),
    "obyasnayemrf": ("государственный проект", "Объясняем.рф, проект Правительства России (АНО «Диалог»)", WIKI + "Объясняем.рф", "справка"),
    "centralbank_russia": ("государственный орган", "Банк России, официальный канал", "https://t.me/centralbank_russia", "описание канала"),
    "rbc_news": ("частный медиахолдинг", "РБК (холдинг РБК, Григорий Берёзкин)", WIKI + "РБК_(медиахолдинг)", "справка"),
    "RBCCrypto": ("частный медиахолдинг", "РБК Крипто, проект РБК", "https://t.me/RBCCrypto", "описание канала"),
    "selfinvestor": ("частный медиахолдинг", "«Сам ты инвестор!» — канал РБК Инвестиции", "https://t.me/selfinvestor", "описание канала"),
    "kommersant": ("частный медиахолдинг", "ИД «Коммерсантъ» (Алишер Усманов)", WIKI + "Коммерсантъ", "справка"),
    "forbesrussia": ("частный медиахолдинг", "Forbes Russia (издатель АС Рус Медиа)", WIKI + "Forbes_(Россия)", "справка"),
    "gazetaru": ("частный медиахолдинг", "Газета.Ru, Rambler&Co (контроль Сбербанка)", WIKI + "Газета.Ru", "справка"),
    "truekpru": ("частный медиахолдинг", "ИД «Комсомольская правда»", WIKI + "Комсомольская_правда", "справка"),
    "vzglyad_ru": ("частное СМИ", "Деловая газета «Взгляд»", WIKI + "Взгляд_(газета)", "справка"),
    "BFMnews": ("частный медиахолдинг", "Business FM, медиахолдинг «Румедиа»", WIKI + "Business_FM", "справка"),
    "uranews": ("частное СМИ", "URA.RU, екатеринбургское агентство", WIKI + "URA.RU", "справка"),
    "tsargradtv": ("частное СМИ", "Царьград, Константин Малофеев", WIKI + "Царьград_(телеканал)", "справка"),
    "readovkanews": ("частное СМИ", "Readovka; основатель Алексей Костылев, с августа 2025 — под контролем структур, близких к администрации президента (по публикациям СМИ)", "https://istories.media/news/2026/02/27/sud-arestoval-osnovatelya-readovka-po-delu-o-khishchenii-deneg-na-bpla/", "СМИ"),
    "channel_1036240821": ("независимое СМИ (вне РФ)", "channel_1036240821 (Латвия)", WIKI + "channel_1036240821", "справка"),
    "channel_1001497499": ("независимое СМИ (вне РФ)", "channel_1001497499 (Роман Доброхотов)", WIKI + "The_Insider", "справка"),
    "channel_1378437077": ("независимое СМИ (вне РФ)", "channel_1378437077", WIKI + "The_Moscow_Times", "справка"),
    "channel_1583655041": ("независимое СМИ (вне РФ)", "«Агентство», проект Романа Баданина", WIKI + "Агентство_(издание)", "справка"),
    "oldlentach": ("частное СМИ", "Лентач (второй канал с тем же названием)", "https://t.me/oldlentach", "описание канала"),
    "lentachold": ("частное СМИ", "Лентач", "https://t.me/lentachold", "описание канала"),
    "vcnews": ("частное СМИ", "vc.ru, издательство «Комитет»", WIKI + "Vc.ru", "справка"),
    "forklog": ("частное СМИ", "ForkLog, криптомедиа", "https://t.me/forklog", "описание канала"),
    "DeCenter": ("частное СМИ", "DeCenter, крипто-медиа", "https://t.me/DeCenter", "описание канала"),
    "coin_post": ("частное СМИ", "Coin Post, крипто-медиа", "https://t.me/coin_post", "описание канала"),
    "bitpapa_io": ("корпоративный (крипто-биржа)", "Bitpapa, p2p-биржа", "https://t.me/bitpapa_io", "описание канала"),
    "AlfaBank": ("банк", "Альфа-Банк, официальный канал", "https://t.me/AlfaBank", "описание канала"),
    "alfa_investments": ("брокер (банковская группа)", "Альфа-Инвестиции (Альфа-Банк)", "https://t.me/alfa_investments", "описание канала"),
    "SberInvestments": ("брокер (банковская группа)", "СберИнвестиции (Сбербанк)", "https://t.me/SberInvestments", "описание канала"),
    "gazprombank": ("банк", "Газпромбанк, официальный канал", "https://t.me/gazprombank", "описание канала"),
    "omyinvestments": ("брокер (банковская группа)", "ВТБ Мои Инвестиции (ВТБ)", "https://t.me/omyinvestments", "описание канала"),
    "investfuture": ("частный финансовый медиапроект", "InvestFuture (Кира Юхтенко)", "https://t.me/investfuture", "описание канала"),
    "if_stocks": ("частный финансовый медиапроект", "IF Stocks, сеть InvestFuture", "https://t.me/if_stocks", "описание канала"),
    "if_bonds": ("частный финансовый медиапроект", "IF Bonds, сеть InvestFuture", "https://t.me/if_bonds", "описание канала"),
    "russianmacro": ("авторский (экономист)", "MMI; основан Кириллом Тремасовым, ведётся командой", "https://t.me/russianmacro", "описание канала"),
    "spydell_finance": ("авторский (экономист)", "Spydell_finance (Павел Рябов)", "https://t.me/spydell_finance", "описание канала"),
    "bitkogan": ("авторский (финансист)", "Евгений Коган", "https://t.me/bitkogan", "описание канала"),
    "RationalAnswer": ("авторский (финансовый блогер)", "Павел Комаровский", "https://t.me/RationalAnswer", "описание канала"),
    "multievan": ("авторский (инвестблогер)", "«Мультипликатор»", "https://t.me/multievan", "описание канала"),
    "solodovnikovia": ("авторский (блогер)", "Солодовников", "https://t.me/solodovnikovia", "описание канала"),
    "nastya_docs": ("авторский (финансовый блогер)", "Анастасия Тарасова", "https://t.me/nastya_docs", "описание канала"),
    "BizLike": ("авторский (финансовый блогер)", "«Кубышка», Евгений Марченко", "https://t.me/BizLike", "описание канала"),
    "delyagin": ("политик", "Михаил Делягин, депутат Госдумы", "https://t.me/delyagin", "описание канала"),
    "khazinml": ("авторский (экономист-публицист)", "Михаил Хазин", "https://t.me/khazinml", "описание канала"),
    "mironovonline": ("политик", "Сергей Миронов, лидер «Справедливой России»", "https://t.me/mironovonline", "описание канала"),
    "EvPanina": ("политик / аналитический центр", "Елена Панина, директор Института РУССТРАТ", "https://t.me/EvPanina", "описание канала"),
    "russtrat": ("аналитический центр", "Институт международных политических и экономических стратегий РУССТРАТ (Елена Панина)", "https://t.me/russtrat", "описание канала"),
    "politjoystic": ("авторский (политтехнолог)", "Марат Баширов", "https://t.me/politjoystic", "описание канала"),
    "tolk_tolk": ("авторский (публицист)", "Толкователь (Павел Пряников)", "https://t.me/tolk_tolk", "описание канала"),
    "stalin_gulag": ("авторский (блогер)", "Сталингулаг (Александр Горбунов)", WIKI + "Сталингулаг", "справка"),
    "OstashkoNews": ("авторский (блогер)", "Руслан Осташко", "https://t.me/OstashkoNews", "описание канала"),
    "channel_1399268912": ("авторский (блогер)", "channel_1399268912", "https://t.me/channel_1399268912", "описание канала"),
    "cbrstocks": ("частный инвестпроект (анонимная команда)", "Сигналы РЦБ; в 2026 году Банк России и СМИ сообщали о деле о манипулировании рынком через канал", "https://expert.ru/news/v-tsb-rasskazali-o-skheme-manipulyatsiy-na-birzhe-cherez-telegram-kanaly", "СМИ"),
}
ANON = "анонимный (владелец публично не раскрыт)"
for u in ["economika", "listnewsru", "rossia_news", "moskva_tretiy_rim", "tele_eve", "RUSanctions", "channel_1271343429", "investingcorp", "investorbiz", "ifinvest", "markettwits", "headlines_for_traders", "FingersON", "VoprosFin", "div_invest", "cozytrade", "profitanet", "SilaKapitala", "swaneconomy", "economikal", "innovationsru", "top_biz", "MoscowDigest", "kstati_p", "ctrs2018", "kremlin_mother_expert", "Taynaya_kantselyariya", "obrazbuduschego2", "rus_demiurge", "criminalru", "nebrexnya", "mislinemisli", "boilerroomchannel", "trubapodneglinnoy", "finkrolik", "bankrollo", "banksta", "bankoffo", "banki_oil"]:
    MANUAL.setdefault(u, (ANON, "", "", "не установлено"))


def main():
    reset_registry_for(SCRIPT)
    full = pq.read_table(FULL, columns=["channel_id", "channel_name", "source_file", "views", "bert_topic_any"]).to_pandas()
    agg = full.groupby(["channel_id", "channel_name", "source_file"]).agg(постов=("views", "size"), медиана_просмотров=("views", "median"), постов_с_посылом=("bert_topic_any", "sum")).reset_index()
    agg["username"] = agg.source_file.str.replace(".json", "", regex=False)
    ref = pd.read_parquet(TMP / "справочник_каналов.parquet")
    A = agg.merge(ref[["channel_id", "category", "subscribers", "created_date_kyrychenko", "linked_chat_id_kyrychenko", "subscribers_kyrychenko"]], on="channel_id", how="left")
    A = A.rename(columns={"category": "категория_списка_проекта", "subscribers": "подписчики_май_2026"})
    ext = pd.read_csv(EXT / "каналы_внешние_атрибуты.csv")
    ext = ext.drop_duplicates("username", keep="last").copy()
    # если вместо категории распарсился текущий username (страница по старому username), категорию не знаем
    ext.loc[ext.tgstat_category.fillna("").str.startswith("@"), "tgstat_category"] = None
    A = A.merge(ext[["username", "tgstat_category", "tgstat_subscribers", "tgstat_rkn", "tme_subscribers", "tme_title", "tme_description", "history_usernames", "history_n_usernames", "history_first_username_date"]], on="username", how="left")
    lc = pd.read_csv(EXT / "zenodo_kyrychenko_2025" / "leiden_clusters.csv", low_memory=False)
    A = A.merge(lc[["peer_id", "cluster", "score", "side"]].rename(columns={"peer_id": "channel_id", "cluster": "кластер_Kyrychenko", "score": "оценка_стороны_Kyrychenko", "side": "сторона_Kyrychenko"}), on="channel_id", how="left")
    tr = pd.read_csv(EXT / "zenodo_tretiakov_2024" / "all_channels.csv")
    tr["u"] = tr.Channel_name.str.lower()
    A["u"] = A.username.str.lower()
    A = A.merge(tr[["u", "Political view"]].rename(columns={"Political view": "позиция_Tretiakov"}), on="u", how="left").drop(columns=["u"])
    A["тип_владельца"] = A.username.map(lambda u: MANUAL.get(u, (ANON, "", "", "не установлено"))[0])
    A["аффилиация_или_автор"] = A.username.map(lambda u: MANUAL.get(u, ("", "", "", ""))[1])
    A["источник_сведений"] = A.username.map(lambda u: MANUAL.get(u, ("", "", "", ""))[2])
    A["уровень_свидетельства"] = A.username.map(lambda u: MANUAL.get(u, ("", "", "", "не установлено"))[3])
    # группа для анализа
    def group(t):
        if t.startswith("государств"):
            return "государственные СМИ и органы"
        if "медиахолдинг" in t or t in ("частное СМИ",):
            return "частные СМИ"
        if t.startswith("независимое"):
            return "независимые СМИ вне РФ"
        if t in ("банк", "брокер (банковская группа)", "корпоративный (крипто-биржа)"):
            return "банки, брокеры, биржи"
        if t.startswith("авторский") or t in ("политик", "политик / аналитический центр", "аналитический центр"):
            return "авторские и политические"
        if t.startswith("частный финансовый") or t.startswith("частный инвестпроект"):
            return "частные финансовые проекты"
        return "анонимные"
    A["группа"] = A.тип_владельца.map(group)
    # связи: сколько берёт и отдаёт (из пересылок внутри сотни)
    fw = pd.read_csv(LINKS / "пересылки_рёбра.csv")
    fwc = fw[fw.src_in_core]
    A["отдал_пересылок_в_сотню"] = A.channel_id.map(fwc.groupby("src_id").n.sum()).fillna(0).astype(int)
    A["взял_пересылок_из_сотни"] = A.channel_id.map(fwc.groupby("dst_id").n.sum()).fillna(0).astype(int)
    A["взял_пересылок_всего"] = A.channel_id.map(fw.groupby("dst_id").n.sum()).fillna(0).astype(int)
    A = A.sort_values("подписчики_май_2026", ascending=False)
    cols = ["channel_id", "channel_name", "username", "группа", "тип_владельца", "аффилиация_или_автор", "уровень_свидетельства", "источник_сведений", "категория_списка_проекта", "tgstat_category", "подписчики_май_2026", "tgstat_subscribers", "tme_subscribers", "subscribers_kyrychenko", "tgstat_rkn", "created_date_kyrychenko", "linked_chat_id_kyrychenko", "history_usernames", "history_n_usernames", "history_first_username_date", "кластер_Kyrychenko", "сторона_Kyrychenko", "оценка_стороны_Kyrychenko", "позиция_Tretiakov", "постов", "медиана_просмотров", "постов_с_посылом", "отдал_пересылок_в_сотню", "взял_пересылок_из_сотни", "взял_пересылок_всего", "tme_title", "tme_description"]
    A = A[cols]
    A.to_csv(OUTDIR / "атрибуты_95_каналов.csv", index=False)
    A.to_csv(TAB / "14_channel_attributes.csv", index=False)
    register(SCRIPT, "файл", TAB / "14_channel_attributes.csv", "атрибуты 95 каналов: тип владельца, аудитория, категория, сторона, история username")
    g = A.groupby("группа").agg(каналов=("channel_id", "size"), подписчиков_сумма=("подписчики_май_2026", "sum"), постов=("постов", "sum"), отдал=("отдал_пересылок_в_сотню", "sum"), взял=("взял_пересылок_из_сотни", "sum")).reset_index()
    g.to_csv(TAB / "14_группы_владельцев.csv", index=False)
    register(SCRIPT, "файл", TAB / "14_группы_владельцев.csv", "сводка по группам владельцев")
    for r in g.itertuples():
        register(SCRIPT, "число", TAB / "14_группы_владельцев.csv", f"группа «{r.группа}»: каналов", int(r.каналов))
    register(SCRIPT, "число", TAB / "14_channel_attributes.csv", "каналов с установленным владельцем или автором", int((A.уровень_свидетельства != "не установлено").sum()))
    register(SCRIPT, "число", TAB / "14_channel_attributes.csv", "каналов, менявших username (по истории TGStat)", int((A.history_n_usernames.fillna(0) > 1).sum()))
    register(SCRIPT, "число", TAB / "14_channel_attributes.csv", "каналов со стороной по Kyrychenko", int(A.сторона_Kyrychenko.notna().sum()))
    register(SCRIPT, "число", TAB / "14_channel_attributes.csv", "каналов с позицией по Tretiakov", int(A.позиция_Tretiakov.notna().sum()))
    register(SCRIPT, "число", TAB / "14_channel_attributes.csv", "каналов с датой создания по Kyrychenko", int(A.created_date_kyrychenko.notna().sum()))
    log(g.to_string())
    log(A[["channel_name", "группа", "history_usernames"]].to_string())


if __name__ == "__main__":
    main()
