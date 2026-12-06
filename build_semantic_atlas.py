import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word

SECTION_NAMES = {
    "H": "HERBAL (Травник)",
    "A": "ASTRO (Астрономия)",
    "Z": "ZODIAC (Зодиак)",
    "C": "COSMO (Космология)",
    "B": "BALNEO (Купальни)",
    "P": "PHARMA (Фармацевтика/Сосуды)",
    "S": "STARS_RECIPES (Звёздные рецепты)",
    "T": "TEXT_ONLY (Сплошной текст)",
}

def extract_section(header_line: str) -> str:
    m = re.search(r"\$I=([A-Z])", header_line)
    return m.group(1) if m else "U"

def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    current_section = "T"
    pending_margin_key = None
    last_folio = ""

    addr_total = Counter()
    addr_by_sec = defaultdict(Counter)
    sec_totals = Counter()
    addr_pos = defaultdict(Counter)
    addr_labels = defaultdict(Counter)
    addr_examples = defaultdict(Counter)

    f1r_lines = []
    bath_nymphs = []
    zodiac_nymphs = []

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("<f") and "<!" in line and "$I=" in line:
                current_section = extract_section(line)
                continue
            if line.startswith("#"):
                continue

            m = line_pattern.match(line)
            if not m:
                continue
            folio, locus, transcriber, raw_text = m.groups()
            if transcriber and transcriber != "H":
                continue

            if folio != last_folio:
                pending_margin_key = None
                last_folio = folio

            is_paragraph_start = (",@P" in locus) or ("<%>" in raw_text)
            has_end_of_thought = ("<$>" in raw_text)
            is_label = any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ".Lc", ".Lf", ".Ls", ",@L", ",+L", ",=L"))

            clean_text = re.sub(
                r"[.,]+", " ",
                re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw_text))
            )
            words = re.findall(r"[a-zA-Z]+", clean_text)
            if not words:
                continue

            if "L0" in locus and len(words) == 1 and words[0].lower() in codec.CONTROL_SINGLES:
                pending_margin_key = words[0].lower()
                continue

            seq = []
            word_idx = 0
            last_idx = len(words) - 1

            for idx, tok in enumerate(words):
                is_new_entry = is_paragraph_start and (word_idx == 0)
                is_line_end = (idx == last_idx)
                use_margin = pending_margin_key if (word_idx == 0 and "P" in locus) else None
                g_st, _ = codec.detect_gallows_command(tok)
                is_long_gallows = (word_idx == 0) and (g_st is not None)

                try:
                    dec = codec.decode_word(
                        tok,
                        is_new_entry=is_new_entry,
                        is_long_gallows=is_long_gallows,
                        is_line_end=is_line_end,
                        margin_key=use_margin,
                    )
                    if use_margin:
                        pending_margin_key = None
                except ValueError:
                    parts = _split_compound_voynich_word(tok)
                    if len(parts) > 1:
                        for p_i, part in enumerate(parts):
                            try:
                                sub = codec.decode_word(
                                    part,
                                    is_new_entry=(is_new_entry and p_i == 0),
                                    is_long_gallows=(is_long_gallows and p_i == 0),
                                    is_line_end=(is_line_end and p_i == len(parts) - 1),
                                    margin_key=(use_margin if p_i == 0 else None),
                                )
                                if use_margin and p_i == 0:
                                    pending_margin_key = None
                                if not sub.get("is_control") and sub.get("code"):
                                    r1, r2, r3, r4 = [int(x) + 1 for x in sub["code"].split(".")]
                                    a1b = f"{r1}.{r2}.{r3}.{r4}"
                                    seq.append((part, a1b))
                                    word_idx += 1
                            except ValueError:
                                pass
                    continue

                if dec.get("is_control"):
                    continue

                word_idx += 1
                r1, r2, r3, r4 = [int(x) + 1 for x in dec["code"].split(".")]
                a1b = f"{r1}.{r2}.{r3}.{r4}"
                seq.append((tok, a1b))

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            n = len(seq)
            for i, (w, addr) in enumerate(seq):
                addr_total[addr] += 1
                addr_by_sec[addr][current_section] += 1
                sec_totals[current_section] += 1
                addr_examples[addr][w.lower()] += 1
                if is_label:
                    addr_labels[addr][current_section] += 1
                if i == 0:
                    addr_pos[addr]["START"] += 1
                elif i == n - 1:
                    addr_pos[addr]["END"] += 1

            if folio == "f1r" and locus.startswith(("1,", "2,", "3,", "4,", "5,", "6,")):
                f1r_lines.append((locus, seq))
            elif current_section == "B" and ".Ln" in locus and len(bath_nymphs) < 15:
                bath_nymphs.append((folio, locus, seq))
            elif current_section == "Z" and ".Lz" in locus and len(zodiac_nymphs) < 15:
                zodiac_nymphs.append((folio, locus, seq))

    total_all = sum(addr_total.values())
    atlas = {}

    # Вычисляем семантический профиль и PMI (специфичность) для каждого адреса
    sec_anchors = defaultdict(list)
    universal_nodes = []

    for addr, tot in addr_total.most_common():
        p_addr = tot / total_all
        sec_scores = {}
        best_sec = None
        best_pmi = -999.0
        best_share = 0.0

        for sec, cnt in addr_by_sec[addr].items():
            p_sec = sec_totals[sec] / total_all
            p_joint = cnt / total_all
            pmi = math.log2(p_joint / (p_addr * p_sec))
            share = cnt / tot
            sec_scores[sec] = {"count": cnt, "share": round(share, 3), "pmi": round(pmi, 2)}
            if pmi > best_pmi:
                best_pmi = pmi
                best_sec = sec
                best_share = share

        # Определяем семантический класс узла
        active_secs = sum(1 for s, d in sec_scores.items() if d["share"] >= 0.08)
        if tot >= 50 and active_secs >= 4 and best_share < 0.48:
            sem_tag = "UNIVERSAL_GRAMMAR"
            universal_nodes.append((tot, addr, sec_scores))
        elif tot >= 12 and best_share >= 0.55 and best_pmi >= 0.9:
            sem_tag = f"ANCHOR_{best_sec}"
            sec_anchors[best_sec].append((tot, best_share, best_pmi, addr))
        else:
            sem_tag = f"MIXED_{best_sec}" if best_sec else "RARE"

        atlas[addr] = {
            "total": tot,
            "semantic_tag": sem_tag,
            "dominant_section": best_sec,
            "dominant_share": round(best_share, 3),
            "dominant_pmi": round(best_pmi, 2),
            "start_prob": round(addr_pos[addr]["START"] / tot, 3),
            "end_prob": round(addr_pos[addr]["END"] / tot, 3),
            "label_count": sum(addr_labels[addr].values()),
            "top_voynich_forms": [w for w, _ in addr_examples[addr].most_common(5)],
            "sections": sec_scores,
        }

    # Формируем наглядный отчёт
    out = []
    out.append("=== 1. РАСПРЕДЕЛЕНИЕ КОРПУСА ПО РАЗДЕЛАМ РУКОПИСИ ===")
    for sec, cnt in sec_totals.most_common():
        out.append(f"  [{sec}] {SECTION_NAMES.get(sec, sec):32s}: {cnt:6d} токенов ({cnt/total_all*100:4.1f}%)")

    out.append("\n=== 2. СКВОЗНОЙ ГРАММАТИЧЕСКИЙ КАРКАС (UNIVERSAL_GRAMMAR, ТОП-15) ===")
    for tot, addr, sc in universal_nodes[:15]:
        forms = ", ".join(atlas[addr]["top_voynich_forms"][:3])
        dist = " ".join(f"{s}:{int(d['share']*100)}%" for s, d in sorted(sc.items(), key=lambda x: -x[1]["count"])[:4])
        out.append(f"  {addr:8s} (n={tot:3d}) | start={atlas[addr]['start_prob']:.2f} end={atlas[addr]['end_prob']:.2f} | [{dist}] | формы: {forms}")

    out.append("\n=== 3. ЯКОРНЫЕ ТЕРМИНЫ ПО РАЗДЕЛАМ (ЖЕСТКАЯ СПЕЦИАЛИЗАЦИЯ >= 55%) ===")
    for sec in ("H", "Z", "A", "C", "B", "P", "S"):
        items = sorted(sec_anchors[sec], reverse=True)
        out.append(f"\n  --- Раздел [{sec}] {SECTION_NAMES.get(sec, sec)} (якорей: {len(items)}) ---")
        for tot, sh, pmi, addr in items[:8]:
            forms = ", ".join(atlas[addr]["top_voynich_forms"][:3])
            lbl = atlas[addr]["label_count"]
            out.append(f"    {addr:8s} (n={tot:3d}, доля={sh*100:5.1f}%, PMI=+{pmi:.2f}, в подписях={lbl:2d}) | формы: {forms}")

    out.append("\n=== 4. СЕМАНТИЧЕСКАЯ РАЗМЕТКА ВСТУПЛЕНИЯ f1r.1 - f1r.6 ===")
    for loc, seq in f1r_lines:
        tagged = [f"{w}[{a}:{atlas[a]['semantic_tag']}]" for w, a in seq]
        out.append(f"  f1r.{loc:8s}: {' '.join(tagged)}")

    out.append("\n=== 5. СЕМАНТИЧЕСКАЯ РАЗМЕТКА ПОДПИСЕЙ КУПАЛЬЩИЦ (@Ln) И НИМФ ЗОДИАКА (@Lz) ===")
    out.append("  Купальщицы (Balneo @Ln):")
    for fol, loc, seq in bath_nymphs[:8]:
        tagged = " ".join(f"{w}[{a}:{atlas[a]['semantic_tag']}]" for w, a in seq)
        out.append(f"    {fol}.{loc:6s}: {tagged}")
        out.append("  Нимфы Зодиака (Zodiac @Lz):")
    for fol, loc, seq in zodiac_nymphs[:8]:
        tagged = " ".join(f"{w}[{a}:{atlas[a]['semantic_tag']}]" for w, a in seq)
        out.append(f"    {fol}.{loc:6s}: {tagged}")
    report_text = "\n".join(out)
    Path("docs/semantic_atlas.json").write_text(json.dumps(atlas, ensure_ascii=False, indent=2), encoding="utf-8")
    Path("docs/semantic_atlas_report.txt").write_text(report_text, encoding="utf-8")
    print(report_text)

if __name__ == "__main__":
    main()