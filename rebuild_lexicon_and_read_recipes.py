import json
from collections import defaultdict
from pathlib import Path

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    jsonl_path = out_dir / "voynich_decoded_corpus.jsonl"
    out_md = out_dir / "NOMENCLATOR_LEXICON.md"
    out_txt = out_dir / "voynich_decoded_corpus.txt"

    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    r1_domains = {
        "1": "Сектор 1: Глаголы зачина, базовые предикаты действия и служебные связки",
        "2": "Сектор 2: Аптекарские сосуды (albarelli), жидкие/порошковые формы и предлоги",
        "3": "Сектор 3: Технологические глаголы обработки сырья (COQUE, TERE, MISCE, APPLICA)",
        "4": "Сектор 4: Специальные термины, меры и редкие модификаторы",
        "5": "Сектор 5: Целевые предлоги (contra/ad) и финальные клаузулы (sanabitur/probatum)",
        "6": "Сектор 6: Симптомы/болезни (SYMPT), астромедицинские метки (ASTRO) и качества",
        "7": "Сектор 7: Собственные имена растений и растительного сырья — Simplicia + Ботаника",
        "8": "Сектор 8: Рубрикаторы, заголовки, дозировки и инициаторы параграфов",
    }

    by_r1 = defaultdict(list)
    for addr, entry in lexicon.items():
        by_r1[str(entry["r1"])].append(entry)

    # 1. Пересобираем NOMENCLATOR_LEXICON.md
    md_lines = [
        "# Сводный словарь-номенклатор Рукописи Войнича (`R1.R2.R3.R4`) — Полная редакция",
        "",
        f"Всего активных ячеек номенклатора в корпусе (версия H): **{len(lexicon)}** из `1 728` возможных (`8 × 9 × 3 × 8`).",
        "",
        "## Сводка по 8 секторам внешней розетки (`R1 = 1..8`)",
        "",
        "| Сектор `R1` | Домен и грамматическая роль | Активных ячеек | Всего словоупотреблений |",
        "|---|---|---:|---:|",
    ]
    for r1_key in sorted(r1_domains.keys()):
        entries = by_r1[r1_key]
        tot_occ = sum(e["total_occurrences"] for e in entries)
        md_lines.append(f"| **`R1 = {r1_key}`** | {r1_domains[r1_key]} | {len(entries)} | {tot_occ} |")

    md_lines.append("")
    for r1_key in sorted(r1_domains.keys()):
        entries = sorted(by_r1[r1_key], key=lambda x: (-x["total_occurrences"], x["address"]))
        md_lines.extend([
            "---",
            f"## {r1_domains[r1_key]}",
            "",
            "| Адрес | Топ-формы EVA | Всего | Нач / Кон | Глосс | Расшифровка, ботанические и аптекарские якоря |",
            "|---|---|---:|---:|---|---|",
        ])
        for e in entries[:45]:
            f_str = ", ".join(f"`{x['form']}`({x['count']})" for x in e["eva_forms"][:3])
            md_lines.append(
                f"| **`{e['address']}`** | {f_str} | {e['total_occurrences']} | "
                f"{e['paragraph_starts']} / {e['paragraph_ends']} | **{e['gloss_tag']}** | {e['description']} |"
            )
        md_lines.append("")

    out_md.write_text("\n".join(md_lines), encoding="utf-8")

    # 2. Обновляем JSONL и TXT корпуса свежими глоссами и собираем превью рецептов
    updated_records = []
    preview_lines = defaultdict(list)
    target_folios = {"f103r", "f111v"}

    with jsonl_path.open("r", encoding="utf-8") as f_in, \
         out_txt.open("w", encoding="utf-8") as f_txt:

        f_txt.write("# VOYNICH MANUSCRIPT — FULL ENRICHED DECODED CORPUS (EVA H -> R1.R2.R3.R4)\n\n")
        last_fol = ""

        for line in f_in:
            rec = json.loads(line)
            fol = rec["folio"]
            if fol != last_fol:
                last_fol = fol
                f_txt.write(f"\n==================== FOLIO {fol} ====================\n")

            for t in rec["tokens"]:
                if t["addr"] in lexicon:
                    t["gloss"] = lexicon[t["addr"]]["gloss_tag"]

            updated_records.append(rec)

            flags = []
            if rec["is_paragraph_start"]:
                flags.append("PARA_START")
            if rec["has_end_of_thought"]:
                flags.append("EOT<$>")
            flag_str = f" [{'|'.join(flags)}]" if flags else ""
            eva_line = " ".join(t["eva"] for t in rec["tokens"])
            code_line = " ".join(f"{t['eva']}[{t['addr']}:{t['gloss']}]" for t in rec["tokens"])
            f_txt.write(f"<{fol}.{rec['locus']}>{flag_str}\n  EVA : {eva_line}\n  CODE: {code_line}\n")

            if fol in target_folios:
                preview_lines[fol].append(rec)

    with jsonl_path.open("w", encoding="utf-8") as f_j:
        for r in updated_records:
            f_j.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Обновлены файлы: {out_md}, {out_txt}, {jsonl_path}")

    # 3. Выводим живой перевод первых 12 строк f103r (первые 3 рецепта) и первых 8 строк f111v
    for fol, limit in [("f103r", 12), ("f111v", 8)]:
        print(f"\n================ КОНТРОЛЬНОЕ ЧТЕНИЕ [{fol}] (С ОБОГАЩЁННЫМ СЛОВАРЁМ) ================")
        for rec in preview_lines[fol][:limit]:
            fl = " [НАЧАЛО РЕЦЕПТА]" if rec["is_paragraph_start"] else ""
            if rec["has_end_of_thought"]:
                fl += " [КОНЕЦ <$>]"
            print(f"\nСтрока {rec['locus']}{fl}:")
            parts = []
            for t in rec["tokens"]:
                entry = lexicon.get(t["addr"], {})
                bot = entry.get("botanical_candidates", [])
                medieval = entry.get("botanical_medieval", [])
                if medieval:
                    b_hint = f" ~ {medieval[0]['medieval_latin']} ({medieval[0]['linnaean']})"
                elif bot:
                    b_hint = f" ~ {bot[0].split(': ')[1].split(' (')[0]}"
                else:
                    b_hint = ""
                parts.append(f"{t['eva']} [{t['addr']} | {t['gloss']}{b_hint}]")
            print("  " + "  ->  ".join(parts))

if __name__ == "__main__":
    main()

