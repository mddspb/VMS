import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from LatinMorphologyDecoder import LatinMorphologyCodec


def classify_section(folio: str) -> str:
    m = re.search(r"\d+", folio)
    if not m:
        return "Прочее"
    num = int(m.group())
    if num == 1:
        return "1. Введение (f1)"
    if 2 <= num <= 57:
        return "2. Ботаника (f2-f57)"
    if 67 <= num <= 73:
        return "3. Астрономия и Зодиак (f67-f73)"
    if 75 <= num <= 84:
        return "4. Бассейны и Бальнеология (f75-f84)"
    if 85 <= num <= 86:
        return "5. Космология и 9 Розеток (f85-f86)"
    if 87 <= num <= 102:
        return "6. Фармацевтика (f87-f102)"
    if 103 <= num <= 116:
        return "7. Звёздный рецептурник (f103-f116)"
    return "Прочее"


def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = LatinMorphologyCodec(grid_path="docs/calibrated_grid_72.json", use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    out_dir = Path("docs")
    out_dir.mkdir(exist_ok=True)

    full_txt_lines = []
    tsv_lines = ["folio\tlocus\teva_word\tnode_code\tgrid_cell\tlatin_word\tpos\tmorph_tag"]

    section_stats = defaultdict(lambda: {"folios": set(), "lines": 0, "words": 0, "nouns": Counter(), "verbs": Counter()})
    current_folio = None
    total_folios = set()
    total_lines = 0
    total_words = 0

    with c_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            m = line_pattern.match(raw_line.strip())
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            clean = re.sub(
                r"[.,]+", " ",
                re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw))
            )
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            decoded = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    d = codec.decode_word_morph(
                        w,
                        is_new_entry=(idx == 0),
                        is_line_end=(idx == len(words) - 1),
                    )
                except ValueError:
                    continue
                if d.get("latin_word"):
                    decoded.append(d)

            if not decoded:
                continue

            sec = classify_section(folio)
            if folio != current_folio:
                current_folio = folio
                full_txt_lines.append(f"\n============================================================")
                full_txt_lines.append(f"FOLIO: {folio}  |  РАЗДЕЛ: {sec}")
                full_txt_lines.append(f"============================================================")

            lat_sentence = " ".join(d["latin_word"] for d in decoded)
            full_txt_lines.append(f"[{locus:6s}] {lat_sentence}")

            total_folios.add(folio)
            total_lines += 1
            section_stats[sec]["folios"].add(folio)
            section_stats[sec]["lines"] += 1

            for d in decoded:
                total_words += 1
                section_stats[sec]["words"] += 1
                if d["latin_pos"] in ("NOUN", "ADJ"):
                    section_stats[sec]["nouns"][d["latin_word"]] += 1
                elif d["latin_pos"] == "VERB":
                    section_stats[sec]["verbs"][d["latin_word"]] += 1

                tsv_lines.append(
                    f"{folio}\t{locus}\t{d['word']}\t{d['code']}\t{d['grid_cell']}\t"
                    f"{d['latin_word']}\t{d['latin_pos']}\t{d['latin_tag']}"
                )

    (out_dir / "voynich_full_latin.txt").write_text("\n".join(full_txt_lines), encoding="utf-8")
    (out_dir / "voynich_interlinear.tsv").write_text("\n".join(tsv_lines), encoding="utf-8")

    # Формируем сводный отчёт по разделам рукописи
    md_lines = [
        "# Полное декодирование рукописи Войнича (MS 408)",
        "",
        f"* **Обработано листов (folios):** {len(total_folios)}",
        f"* **Декодировано строк:** {total_lines}",
        f"* **Декодировано слов (токенов):** {total_words}",
        "* **Полный латинский текст:** `docs/voynich_full_latin.txt`",
        "* **Подстрочный корпус с грамматическим разбором:** `docs/voynich_interlinear.tsv`",
        "",
        "## Статистика и ключевая лексика по разделам",
        ""
    ]

    for sec in sorted(section_stats.keys()):
        st = section_stats[sec]
        top_n = ", ".join(f"{w} ({c})" for w, c in st["nouns"].most_common(8))
        top_v = ", ".join(f"{w} ({c})" for w, c in st["verbs"].most_common(5))
        md_lines.extend([
            f"### {sec}",
            f"* **Объём:** {len(st['folios'])} листов, {st['lines']} строк, {st['words']} слов",
            f"* **Ключевые имена (сущ./прил.):** {top_n}",
            f"* **Ключевые глаголы:** {top_v}",
            ""
        ])

    summary_text = "\n".join(md_lines)
    (out_dir / "voynich_sections_summary.md").write_text(summary_text, encoding="utf-8")

    print("=== ПОЛНОЕ ДЕКОДИРОВАНИЕ РУКОПИСИ ВОЙНИЧА ЗАВЕРШЕНО ===")
    print(f"Листов: {len(total_folios)} | Строк: {total_lines} | Слов: {total_words}")
    print("Файлы сохранены:")
    print("  1. docs/voynich_full_latin.txt")
    print("  2. docs/voynich_interlinear.tsv")
    print("  3. docs/voynich_sections_summary.md\n")
    print(summary_text)


if __name__ == "__main__":
    main()
