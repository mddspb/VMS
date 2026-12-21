import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word
from analysis.reporting import publish_report

CANDIDATE_PERIODS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 17, 18, 20, 24, 27, 28, 36, 999999]
LINE_RE = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")


def parse_corpus_lines(corpus_path: Path) -> list[dict]:
    lines = []
    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            raw_line = raw_line.strip()
            if not raw_line or raw_line.startswith("#"):
                continue
            m = LINE_RE.match(raw_line)
            if not m:
                continue
            folio, locus, transcriber, raw_text = m.groups()
            if transcriber and transcriber != "H":
                continue

            is_para = (",@P" in locus) or ("<%>" in raw_text)
            has_eot = ("<$>" in raw_text)

            clean = re.sub(r"\{[^}]*\}", "", raw_text)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if words:
                lines.append({
                    "folio": folio,
                    "locus": locus,
                    "is_para": is_para,
                    "has_eot": has_eot,
                    "words": words,
                })
    return lines


def evaluate_period(lines: list[dict], period: int) -> dict:
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    codec.STOPPER_PERIOD = period
    codec.reset_full(0)

    addr_counts = Counter()
    r7_folio_counts = defaultdict(Counter)
    r7_section_counts = defaultdict(Counter)
    r6_zodiac_folios = defaultdict(set)

    f111r_codes, f111v_codes = [], []
    dain_r5_hits = 0
    dain_total = 0
    complete_formula_lines = 0
    recipe_lines = 0

    pending_margin = None
    last_folio = ""

    for rec in lines:
        folio, locus, words = rec["folio"], rec["locus"], rec["words"]
        if folio != last_folio:
            pending_margin = None
            last_folio = folio

        if "L0" in locus and len(words) == 1 and words[0].lower() in codec.CONTROL_SINGLES:
            pending_margin = words[0].lower()
            continue

        f_num = int(re.search(r"\d+", folio).group())
        is_herbal = 1 <= f_num <= 66
        is_zodiac = 70 <= f_num <= 73
        is_recipes = 103 <= f_num <= 116

        w_idx = 0
        last_i = len(words) - 1
        line_r1_classes = set()

        for i, tok in enumerate(words):
            is_new = rec["is_para"] and (w_idx == 0)
            is_end = (i == last_i)
            use_m = pending_margin if (w_idx == 0 and "P" in locus) else None
            g_st, _ = codec.detect_gallows_command(tok)
            is_lg = (w_idx == 0) and (g_st is not None)

            decoded_items = []
            try:
                dec = codec.decode_word(tok, is_new, is_lg, is_end, use_m)
                if use_m:
                    pending_margin = None
                decoded_items.append((tok, dec))
            except ValueError:
                parts = _split_compound_voynich_word(tok)
                if len(parts) > 1:
                    for p_i, part in enumerate(parts):
                        try:
                            sub = codec.decode_word(
                                part,
                                is_new and p_i == 0,
                                is_lg and p_i == 0,
                                is_end and p_i == len(parts) - 1,
                                use_m if p_i == 0 else None,
                            )
                            if use_m and p_i == 0:
                                pending_margin = None
                            decoded_items.append((part, sub))
                        except ValueError:
                            break

            for word_part, d in decoded_items:
                if d.get("is_control"):
                    continue

                nom_r1 = d["prefix_mod"] + 1
                nom_code = f"{nom_r1}.{d['code'].split('.', 1)[1]}"
                addr_counts[nom_code] += 1
                line_r1_classes.add(nom_r1)
                w_idx += 1

                if word_part.lower() in ("dain", "daiin"):
                    dain_total += 1
                    if nom_r1 == 5:
                        dain_r5_hits += 1

                if nom_r1 == 7:
                    if is_herbal:
                        r7_folio_counts[nom_code][folio] += 1
                        r7_section_counts[nom_code]["herbal"] += 1
                    elif is_recipes:
                        r7_section_counts[nom_code]["recipes"] += 1

                if nom_r1 == 6 and is_zodiac:
                    r6_zodiac_folios[nom_code].add(folio)

                if folio == "f111r":
                    f111r_codes.append(nom_code)
                elif folio == "f111v":
                    f111v_codes.append(nom_code)

        if is_recipes:
            recipe_lines += 1
            # Строка содержит полный рецепт/формулу: Растение (7) + Глагол (3) + Клаузула/Цель (5)
            if {7, 3, 5}.issubset(line_r1_classes):
                complete_formula_lines += 1

        if rec["has_eot"]:
            codec.shift_soft()

    total_tok = sum(addr_counts.values())
    h1 = -sum((c / total_tok) * math.log2(c / total_tok) for c in addr_counts.values())

    # Чистые ботанические якоря в R1=7 (>= 2 вхождений в Травнике, >= 50% на одном листе, есть в рецептах)
    pure_bot = sum(
        1 for code, f_cnts in r7_folio_counts.items()
        if sum(f_cnts.values()) >= 2
        and r7_section_counts[code]["recipes"] >= 1
        and (f_cnts.most_common(1)[0][1] / sum(f_cnts.values())) >= 0.50
    )

    # Узлы R1=6, локализованные строго в 1–2 знаках Зодиака
    zodiac_anchors = sum(1 for fols in r6_zodiac_folios.values() if 1 <= len(fols) <= 2)
    shared_f111 = len(set(f111r_codes) & set(f111v_codes))

    return {
        "period": "STATIC" if period >= 999999 else str(period),
        "active": len(addr_counts),
        "h1": h1,
        "shared_f111": shared_f111,
        "pure_bot": pure_bot,
        "zodiac_anchors": zodiac_anchors,
        "formula_lines": complete_formula_lines,
        "dain_pct": 100.0 * dain_r5_hits / max(1, dain_total),
    }


def main():
    corpus_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    if not corpus_path.exists():
        sys.exit(f"Файл {corpus_path} не найден.")

    lines = parse_corpus_lines(corpus_path)
    print(f"Загружено строк (H): {len(lines)}\n")
    header = (
        f"{'PERIOD':<7} | {'Ячеек':<6} | {'H1 (бит)':<9} | {'Общих уник.':<11} | "
        f"{'Бот.R1=7':<9} | {'Зод.R1=6':<9} | {'Форм.7+3+5':<10} | {'dain R1=5'}"
    )
    print(header)
    print("-" * len(header))

    results = []
    for p in CANDIDATE_PERIODS:
        r = evaluate_period(lines, p)
        results.append(r)
        print(
            f"{r['period']:<7} | {r['active']:<6} | {r['h1']:<9.4f} | {r['shared_f111']:<8} | "
            f"{r['pure_bot']:<9} | {r['zodiac_anchors']:<9} | {r['formula_lines']:<10} | {r['dain_pct']:.1f}%"
        )

    best_bot = max(results, key=lambda x: x["pure_bot"])
    best_f111 = max(results, key=lambda x: x["shared_f111"])
    best_zod = max(results, key=lambda x: x["zodiac_anchors"])
    best_h1 = max(results, key=lambda x: x["h1"])

    print("\n=== СВОДКА МАКСИМУМОВ ПО МЕТРИКАМ ===")
    print(f"  Макс. энтропия адресов (H1):              PERIOD = {best_h1['period']} ({best_h1['h1']:.4f})")
    print(f"  Макс. общих уникальных адресов (f111r/v): PERIOD = {best_f111['period']} ({best_f111['shared_f111']})")
    print(f"  Макс. чистых ботанических якорей (R7):  PERIOD = {best_bot['period']} ({best_bot['pure_bot']})")
    print(f"  Макс. зодиакальных якорей (R6):         PERIOD = {best_zod['period']} ({best_zod['zodiac_anchors']})")

    max_values = {
        key: max(result[key] for result in results)
        for key in ("active", "h1", "shared_f111", "pure_bot", "zodiac_anchors")
    }
    formula_values = sorted({result["formula_lines"] for result in results})
    dain_values = sorted({result["dain_pct"] for result in results})
    formula_summary = (
        f"Полных формул во всех режимах: **{formula_values[0]}**."
        if len(formula_values) == 1
        else f"Число полных формул варьируется от **{formula_values[0]}** до **{formula_values[-1]}**."
    )
    dain_summary = (
        f"Доля `dain/daiin` в `R1=5` во всех режимах: **{dain_values[0]:.1f}%**."
        if len(dain_values) == 1
        else f"Доля `dain/daiin` в `R1=5` варьируется от **{dain_values[0]:.1f}%** до **{dain_values[-1]:.1f}%**."
    )
    rows = []
    for result in results:
        period = result["period"]
        period_label = "**`1` (базовый)**" if period == "1" else f"`{period}`"
        values = (
            ("active", f"{result['active']:,}"),
            ("h1", f"{result['h1']:.4f}"),
            ("shared_f111", str(result["shared_f111"])),
            ("pure_bot", str(result["pure_bot"])),
            ("zodiac_anchors", str(result["zodiac_anchors"])),
        )
        formatted = [
            f"{value} (max)" if result[key] == max_values[key] else value
            for key, value in values
        ]
        rows.append(
            f"| {period_label} | {' | '.join(formatted)} | "
            f"{result['formula_lines']} | {result['dain_pct']:.1f}% |"
        )

    report = "\n".join(
        [
            "### Сводная таблица метрик по секторам номенклатора (`R1 = 1..8`)",
            "",
            f"Проверено режимов: {len(results)}; строк корпуса транскрипции H: {len(lines):,}. "
            "Пометка `(max)` указывает максимум соответствующего столбца.",
            "",
            f"Максимальная энтропия адресов $H_1$: **{best_h1['h1']:.4f} бит** при `PERIOD={best_h1['period']}`.",
            formula_summary,
            dain_summary,
            "Совпадение `f111r ↔ f111v` — число уникальных адресов, встречающихся на обоих фолио; это пересечение множеств по полным фолио, а не количество совпавших по позиции токенов.",
            "",
            "| `PERIOD` | Активных ячеек (из 1 728) | Энтропия $H_1$ (бит) | Общих уникальных адресов (`f111r ∩ f111v`) | Чистые ботанические якоря (`R1=7`) | Зодиакальные якоря (`R1=6`) | Полные формулы (`7+3+5`) | `dain/daiin` в `R1=5` |",
            "| :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            *rows,
        ]
    )
    publish_report("STOPPER_STATS", report, "STOPPER_PERIOD_ANALYSIS.md")


if __name__ == "__main__":
    main()
