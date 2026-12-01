"""Шаг 15. Реестр результатов: каждый файл, рисунок и ключевое число → скрипт.

Собирает записи, которые скрипты оставили в результаты/промежуточные/реестр_записи.jsonl,
и пишет результаты/РЕЕСТР_РЕЗУЛЬТАТОВ.md. Числа в отчёте ссылаются на строки этого реестра.
"""
from __future__ import annotations

import json
from collections import OrderedDict

from common import REGISTRY, RES, fmt

SCRIPT = "15_registry.py"
OUT = RES / "РЕЕСТР_РЕЗУЛЬТАТОВ.md"
ORDER = ["00_extract_fields_from_raw.py", "01_channel_directory.py", "02_resolve_forward_sources.py", "03_data_audit.py", "04_normalization_and_embeddings.py",
         "05_links_forwards.py", "06_links_urls_and_mentions.py", "07_links_copies.py", "08_external_channel_pages.py", "09_links_semantic.py", "10_graphs.py",
         "11_temporal_precedence.py", "12_cbr_messages_and_links.py", "13_robustness.py", "14_channel_attributes.py", "16_external_forward_check.py", "17_figures_and_summaries.py", "18_tme_example_check.py", "19_text_drift_check.py"]


def fmtv(v):
    if v is None:
        return ""
    if isinstance(v, float):
        if abs(v) >= 100:
            return fmt(v)
        return fmt(v, 3)
    if isinstance(v, int):
        return fmt(v)
    return str(v)


def main():
    recs = [json.loads(l) for l in REGISTRY.read_text(encoding="utf-8").splitlines() if l.strip()]
    by = OrderedDict()
    for r in recs:
        by.setdefault(r["скрипт"], []).append(r)
    md = ["# Реестр результатов\n", "Каждая строка: что произведено, каким скриптом из `код/`, где лежит. Пересборка — `код/run_all.sh`. Ключ строки (например, `05-ч3`) используется в отчёте как ссылка на число.\n"]
    scripts = [s for s in ORDER if s in by] + [s for s in by if s not in ORDER]
    n_files = n_nums = n_figs = 0
    for s in scripts:
        rs = by[s]
        md.append(f"\n## `{s}`\n")
        files = [r for r in rs if r["тип"] == "файл"]
        figs = [r for r in rs if r["тип"] == "рисунок"]
        nums = [r for r in rs if r["тип"] == "число"]
        pref = s.split("_")[0]
        if files:
            md.append("**Файлы:**\n")
            for i, r in enumerate(files, 1):
                md.append(f"- `{pref}-ф{i}` `{r['путь']}` — {r['что']}")
                n_files += 1
        if figs:
            md.append("\n**Рисунки:**\n")
            for i, r in enumerate(figs, 1):
                md.append(f"- `{pref}-р{i}` `{r['путь']}` — {r['что']}")
                n_figs += 1
        if nums:
            md.append("\n**Числа:**\n")
            md.append("| ключ | что | значение | файл |")
            md.append("|---|---|---|---|")
            for i, r in enumerate(nums, 1):
                md.append(f"| `{pref}-ч{i}` | {r['что']} | {fmtv(r.get('значение'))} | `{r['путь']}` |")
                n_nums += 1
    md.insert(2, f"\nВсего: файлов {n_files}, рисунков {n_figs}, чисел {n_nums}.\n")
    OUT.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("реестр:", OUT, n_files, n_figs, n_nums)
    write_links_index()


# состав атласа: где лежит таблица каждого типа связи (направление везде — от того, у кого берут, к тому, кто берёт)
LINK_TYPES = [
    ("пересылки", ["связи/пересылки_посты.parquet", "связи/пересылки_посты.csv", "связи/пересылки_рёбра.csv", "связи/пересылки_источники.csv"], "05_links_forwards.py"),
    ("ссылки и упоминания", ["связи/ссылки_посты.parquet", "связи/ссылки_посты.csv", "связи/ссылки_рёбра.csv", "связи/ссылки_адресаты.csv"], "06_links_urls_and_mentions.py"),
    ("ответы", ["связи/ответы_посты.csv"], "03_data_audit.py"),
    ("дословные и близкие копии", ["связи/копии_посты.parquet", "связи/копии_посты.csv", "связи/копии_рёбра.csv", "связи/копии_кластеры.csv"], "07_links_copies.py"),
    ("смысловая близость", ["связи/смысловые_посты.parquet", "связи/смысловые_посты.csv", "связи/смысловые_рёбра.csv"], "09_links_semantic.py"),
    ("временное следование", ["таблицы/11_лидеры_последователи_пары.csv", "таблицы/11_лидерство_каналов.csv", "таблицы/11_точечный_процесс_пары.csv", "таблицы/11_точечный_процесс_сводка.csv"], "11_temporal_precedence.py"),
    ("все типы вместе", ["таблицы/10_рёбра_по_числу_подтверждающих_типов.csv", "таблицы/10_сравнение_типов_связей.csv", "графы/"], "10_graphs.py"),
]


def write_links_index():
    out = RES / "связи" / "СОСТАВ.md"
    md = ["# Состав атласа связей\n", "Таблицы связей каждого типа. Направление везде одно: от того, у кого берут, к тому, кто берёт (источник → получатель, адресат → ссылающийся или отвечающий, ранний → поздний). Определения и объёмы — `ОТЧЁТ.md`, раздел 1.1.\n",
          "| тип связи | файлы (от папки `результаты/`) | скрипт |", "|---|---|---|"]
    for t, files, s in LINK_TYPES:
        missing = [f for f in files if not (RES / f).exists()]
        if missing:
            raise SystemExit(f"нет файлов атласа: {missing}")
        md.append(f"| {t} | " + ", ".join(f"`{f}`" for f in files) + f" | `код/{s}` |")
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("состав атласа:", out)


if __name__ == "__main__":
    main()
