import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def analyze_captions_in_prose(corpus_path: Path, nomenclator_mode: bool = True):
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
            # Строго один транскрибер (H), чтобы не утраивать объем текста на листе
            if trans and trans != "H":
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

            is_label = any(t in locus for t in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L"))
            if is_label:
                pages[folio]["labels"].extend(words)
            else:
                pages[folio]["prose"].append((words, is_para, has_end))

    all_folios = sorted(pages.keys())

    # --- ВАРИАНТ А: Прямая подстановка (точное совпадение строк EVA) ---
    local_hits, local_total = 0, 0
    foreign_hits, foreign_total = 0, 0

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

    local_rate_A = (local_hits / local_total * 100) if local_total else 0.0
    foreign_rate_A = (foreign_hits / foreign_total * 100) if foreign_total else 0.0
    lift_A = round(local_rate_A / foreign_rate_A, 2) if foreign_rate_A else 0.0

    # --- ВАРИАНТ Б: Динамическое декодирование абзацев -> VALVA_XXX ---
    codec_static = RosetteVolvelleCodec()
    page_label_nodes = {}
    page_prose_nodes = {}

    for fol in all_folios:
        lbl_words = pages[fol]["labels"]
        if not lbl_words or not pages[fol]["prose"]:
            continue

        # 1. Статические узлы подписей на чертеже (ключ на 0° Север)
        label_nodes = set()
        norm_labels = set()
        for lw in lbl_words:
            norm_labels.add(lw.rstrip("m") if len(lw) > 1 else lw)
            codec_static.reset_full()
            try:
                d = codec_static.decode_word(lw)
                if d["node_id"] is not None:
                    label_nodes.add(d["node_id"])
            except ValueError:
                pass
        page_label_nodes[fol] = label_nodes

        # 2. Динамический прогон абзацев этой страницы (с учетом или без учета номенклаторов)
        codec_dyn = RosetteVolvelleCodec()
        prose_nodes = set()
        for line_w, is_para, has_end in pages[fol]["prose"]:
            word_idx = 0
            for pw in line_w:
                is_new = is_para and word_idx == 0
                starts_g = any(pw.startswith(g) for g in ("k", "t", "p", "f", "cph", "cth", "ckh", "cfh"))
                norm_pw = pw.rstrip("m") if len(pw) > 1 else pw
                is_nom = nomenclator_mode and (norm_pw in norm_labels)

                try:
                    d = codec_dyn.decode_word(
                        pw,
                        is_new_entry=is_new,
                        is_long_gallows=(is_new and starts_g and len(pw) > 3),
                        is_nomenclator=is_nom,
                        nomenclator_fixed_stopper=0,
                    )
                    if d["node_id"] is not None and not is_nom:
                        prose_nodes.add(d["node_id"])
                    if not d.get("is_control") and not is_nom:
                        word_idx += 1
                except ValueError:
                    pass
            if has_end:
                codec_dyn.shift_soft()
        page_prose_nodes[fol] = prose_nodes

    # Подсчет: свой лист vs чужие листы для Варианта Б
    dyn_local_hits, dyn_local_total = 0, 0
    dyn_foreign_hits, dyn_foreign_total = 0, 0

    for fol in page_label_nodes:
        l_nodes = page_label_nodes[fol]
        p_nodes = page_prose_nodes[fol]
        dyn_local_hits += len(l_nodes & p_nodes)
        dyn_local_total += len(l_nodes)

        for other in page_prose_nodes:
            if other == fol:
                continue
            dyn_foreign_hits += len(l_nodes & page_prose_nodes[other])
            dyn_foreign_total += len(l_nodes)

    local_rate_B = (dyn_local_hits / dyn_local_total * 100) if dyn_local_total else 0.0
    foreign_rate_B = (dyn_foreign_hits / dyn_foreign_total * 100) if dyn_foreign_total else 0.0
    lift_B = round(local_rate_B / foreign_rate_B, 2) if foreign_rate_B else 0.0

    report = {
        "nomenclator_mode": nomenclator_mode,
        "variant_A_exact_string_substitution": {
            "local_page_match_pct": round(local_rate_A, 2),
            "foreign_pages_baseline_pct": round(foreign_rate_A, 2),
            "lift_ratio": lift_A,
        },
        "variant_B_dynamic_node_match": {
            "local_page_match_pct": round(local_rate_B, 2),
            "foreign_pages_baseline_pct": round(foreign_rate_B, 2),
            "lift_ratio": lift_B,
        },
    }

    with Path("docs/caption_prose_report.json").open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(
        f"Тест подписей (nomenclator={nomenclator_mode}):\n"
        f"  Вариант А (прямая подстановка): свой={local_rate_A:.1f}% vs чужие={foreign_rate_A:.1f}% (коэфф.={lift_A}x)\n"
        f"  Вариант Б (узлы VALVA в потоке): свой={local_rate_B:.1f}% vs чужие={foreign_rate_B:.1f}% (коэфф.={lift_B}x)"
    )


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    analyze_captions_in_prose(p, nomenclator_mode=False)
    analyze_captions_in_prose(p, nomenclator_mode=True)
