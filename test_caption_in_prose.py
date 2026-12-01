import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def analyze_captions_in_prose(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    pages = defaultdict(lambda: {"labels": [], "prose": []})

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans not in ("H", "U", "T"):
                continue

            f_num = int(re.search(r"\d+", folio).group())
            if not (75 <= f_num <= 84):
                continue

            is_para = (",@P" in locus) or ("<%>" in raw)
            has_end = "<$>" in raw
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if not words:
                continue

            is_label = any(t in locus for t in (".Ln", ".Lt", ",@L", ",+L", ",=L"))
            if is_label:
                pages[folio]["labels"].extend(words)
            else:
                pages[folio]["prose"].append((words, is_para, has_end))

    # --- ВАРИАНТ А: Прямая подстановка (точное совпадение строк EVA) ---
    local_hits, local_total = 0, 0
    foreign_hits, foreign_total = 0, 0
    all_folios = sorted(pages.keys())

    for fol in all_folios:
        lbl_set = set(pages[fol]["labels"])
        if not lbl_set or not pages[fol]["prose"]:
            continue
        local_prose_words = {w for line_w, _, _ in pages[fol]["prose"] for w in line_w}
        local_hits += len(lbl_set & local_prose_words)
        local_total += len(lbl_set)

        for other in all_folios:
            if other == fol or not pages[other]["prose"]:
                continue
            other_words = {w for line_w, _, _ in pages[other]["prose"] for w in line_w}
            foreign_hits += len(lbl_set & other_words)
            foreign_total += len(lbl_set)

    local_rate = (local_hits / local_total * 100) if local_total else 0.0
    foreign_rate = (foreign_hits / foreign_total * 100) if foreign_total else 0.0

    # --- ВАРИАНТ Б: Динамическое декодирование абзацев -> VALVA_XXX ---
    codec_static = RosetteVolvelleCodec()
    dyn_node_hits, dyn_node_total = 0, 0

    for fol in all_folios:
        lbl_words = pages[fol]["labels"]
        if not lbl_words or not pages[fol]["prose"]:
            continue

        # Статические узлы подписей на чертеже (положение Север)
        label_nodes = set()
        for lw in lbl_words:
            codec_static.reset_full()
            try:
                d = codec_static.decode_word(lw)
                if d["node_id"] is not None:
                    label_nodes.add(d["node_id"])
            except ValueError:
                pass

        # Динамический прогон абзацев этой страницы
        codec_dyn = RosetteVolvelleCodec()
        prose_nodes = set()
        for line_w, is_para, has_end in pages[fol]["prose"]:
            for idx, pw in enumerate(line_w):
                is_new = is_para and idx == 0
                starts_g = any(pw.startswith(g) for g in ("k", "t", "p", "f", "cph", "cth", "ckh", "cfh"))
                try:
                    d = codec_dyn.decode_word(pw, is_new_entry=is_new, is_long_gallows=(is_new and starts_g and len(pw) > 3))
                    if d["node_id"] is not None:
                        prose_nodes.add(d["node_id"])
                except ValueError:
                    pass
            if has_end:
                codec_dyn.shift_soft()

        dyn_node_hits += len(label_nodes & prose_nodes)
        dyn_node_total += len(label_nodes)

    dyn_rate = (dyn_node_hits / dyn_node_total * 100) if dyn_node_total else 0.0

    report = {
        "variant_A_exact_string_substitution": {
            "local_page_match_pct": round(local_rate, 2),
            "foreign_pages_baseline_pct": round(foreign_rate, 2),
            "lift_ratio": round(local_rate / foreign_rate, 2) if foreign_rate else 0.0,
        },
        "variant_B_dynamic_node_match_pct": round(dyn_rate, 2),
    }

    with Path("docs/caption_prose_report.json").open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(
        f"Тест подписей в тексте (f75-f84): "
        f"Вариант А (прямая подстановка): свой лист={local_rate:.1f}% vs чужие={foreign_rate:.1f}% "
        f"(коэфф.={report['variant_A_exact_string_substitution']['lift_ratio']}x) | "
        f"Вариант Б (совпадение VALVA в потоке): {dyn_rate:.1f}%"
    )


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    analyze_captions_in_prose(p)
