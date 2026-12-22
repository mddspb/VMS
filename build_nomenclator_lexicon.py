import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def get_section_name(fnum: int) -> str:
    if 1 <= fnum <= 57:
        return "herbal_A"
    if 58 <= fnum <= 66:
        return "herbal_B"
    if 67 <= fnum <= 73:
        return "astro_zodiac"
    if 75 <= fnum <= 84:
        return "balneo"
    if 85 <= fnum <= 86:
        return "cosmo_rosettes"
    if 87 <= fnum <= 102:
        return "pharma"
    if 103 <= fnum <= 116:
        return "recipes"
    return "other"


def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    total_cnt = Counter()
    start_cnt = Counter()
    end_cnt = Counter()
    label_cnt = Counter()
    pharma_labels = defaultdict(list)
    zodiac_labels = defaultdict(list)
    herbal_folios = defaultdict(Counter)
    section_cnt = defaultdict(Counter)
    left_nbr = defaultdict(Counter)
    right_nbr = defaultdict(Counter)
    addr_forms = defaultdict(Counter)

    cur_para = []
    cur_meta = None
    pending_margin_key = None
    last_folio = ""

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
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
                                    seq.append((part, f"{r1}.{r2}.{r3}.{r4}"))
                                    word_idx += 1
                            except ValueError:
                                pass
                    continue

                if dec.get("is_control"):
                    continue
                word_idx += 1
                r1, r2, r3, r4 = [int(x) + 1 for x in dec["code"].split(".")]
                seq.append((tok, f"{r1}.{r2}.{r3}.{r4}"))

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            fnum_m = re.match(r"^f(\d+)", folio)
            fnum = int(fnum_m.group(1)) if fnum_m else 0
            sec = get_section_name(fnum)

            for i, (w, a) in enumerate(seq):
                total_cnt[a] += 1
                addr_forms[a][w.lower()] += 1
                section_cnt[a][sec] += 1
                if i > 0:
                    left_nbr[a][seq[i - 1][1]] += 1
                if i + 1 < len(seq):
                    right_nbr[a][seq[i + 1][1]] += 1

            if 1 <= fnum <= 66:
                for _, a in seq:
                    herbal_folios[a][folio] += 1

            if "L" in locus or "C" in locus:
                for w, a in seq:
                    label_cnt[a] += 1
                    if 87 <= fnum <= 102:
                        pharma_labels[a].append(f"{folio}.{locus}:{w}")
                    elif 67 <= fnum <= 73:
                        zodiac_labels[a].append(f"{folio}.{locus}:{w}")

            if "P" in locus:
                if is_paragraph_start and cur_para:
                    start_cnt[cur_para[0][1]] += 1
                    end_cnt[cur_para[-1][1]] += 1
                    cur_para = []
                if not cur_para:
                    cur_meta = (folio, locus)
                cur_para.extend(seq)

    if cur_para:
        start_cnt[cur_para[0][1]] += 1
        end_cnt[cur_para[-1][1]] += 1

    # Attested glosses and structurally inferred entries
    verified_glosses = {
        "1.5.1.7": ("INIT / RECIPE", "Recipe or section incipit (\"Take\" / Recipe)"),
        "1.5.3.7": ("INIT / ITEM", "Recipe incipit (\"Take also\" / Item recipe)"),
        "1.5.2.7": ("INIT / CONTRA", "Prescription incipit (\"Against\" / Contra)"),
        "1.5.2.4": ("INIT / DEINDE", "Step incipit (\"Then take\" / Deinde)"),
        "1.5.2.8": ("INIT / PRIMUM", "Incipit (\"First take\" / Recipe primum)"),
        "8.5.3.1": ("RUBRICA / NOTA", "Rubric or note (\"Observe\" / Nota)"),
        "8.8.1.4": ("RUBRICA / CAPUT", "Paragraph heading or section title"),
        "8.7.1.5": ("RUBRICA / DOSE", "Special instruction or dosage"),
        "1.8.2.2": ("PART / HOC", "Demonstrative particle or article (hoc)"),
        "1.7.1.7": ("CONJ / ET", "Coordinating conjunction (et, ac)"),
        "2.1.1.5": ("PREP / IN-CUM", "Preposition of association or medium (in, cum)"),
        "2.7.3.7": ("PREP / DE-EX", "Preposition of extraction or source (de, ex)"),
        "2.9.1.2": ("PREP / AD-PER", "Preposition of direction or means (ad, per)"),
        "2.6.3.4": ("PREP / SUB-SUPER", "Preposition of position (sub, super)"),
        "5.1.1.5": ("PREP / CONTRA-AD", "Preposition of purpose (contra, ad)"),
        "5.3.2.3": ("PREP / CUM-IN", "Instrumental preposition (cum, in)"),
        "5.4.2.6": ("CONJ / UT-QUOD", "Conjunction expressing purpose or result (ut, quod)"),
        "5.4.2.8": ("TERM / SANABITUR", "Final formula (et sanabitur)"),
        "5.2.2.2": ("TERM / PROBATUM", "Final formula of attestation (probatum est)"),
        "5.3.2.5": ("TERM / VALET", "Final formula of efficacy (valet)"),
        "5.1.1.7": ("TERM / FINIS", "Concluding particle of a clause"),
        "7.5.3.4": ("HERBA [f39r-v]", "Plant depicted on folios f39r–f39v; jar f102v2.14"),
        "7.3.1.1": ("HERBA [f39v]", "Plant or root depicted on folio f39v"),
        "7.3.3.6": ("HERBA [f1v,f6v]", "Plant on f1v (nightshade or belladonna?) and jars f99v.8, f101v.11"),
        "7.9.3.2": ("HERBA [f51r]", "Plant depicted on folio f51r; jar f101v.9"),
        "7.2.3.8": ("HERBA [f55v-56v]", "Plant depicted on folios f55v–f56v; jar f102v1.17"),
        "7.5.1.3": ("HERBA [f45r]", "Plant depicted on folio f45r"),
        "7.6.1.4": ("HERBA [f31r,f42v,f50r]", "Plant material (four herbal folios; 41 recipe occurrences)"),
        "7.4.3.1": ("HERBA [f30r,f31v,f43v]", "Plant material (three herbal folios; 26 recipe occurrences)"),
        "2.4.3.3": ("VAS / OLEUM", "Pharmaceutical vessel or preparation (jars f88r.5, f99v.9 `otoky`)"),
        "2.4.1.1": ("VAS / PULVIS", "Pharmaceutical vessel or preparation (jars f99v.20, f102r2.22)"),
        "2.2.3.8": ("VAS / AQUA", "Pharmaceutical vessel or liquid (jars f99r.4, f99v.26)"),
        "2.2.1.7": ("VAS / EXTRACTUM", "Pharmaceutical vessel or preparation (jars f88v.14, f89r2.29)"),
        "2.4.2.7": ("VAS / UNGUENTUM", "Pharmaceutical vessel or ointment (jars f88v.11, f101v.7)"),
    }

    r1_domains = {
        "1": "Sector 1: incipit verbs, basic predicates, and function words",
        "2": "Sector 2: pharmaceutical vessels (albarelli), liquid and powdered forms, and prepositions",
        "3": "Sector 3: processing verbs for raw materials (qok-: boil, grind, mix)",
        "4": "Sector 4: specialized terms, measures, and uncommon modifiers",
        "5": "Sector 5: prepositions of purpose (contra/ad) and final clauses (sanabitur/probatum)",
        "6": "Sector 6: qualities, properties (hot/cold/dry), symptoms, and body parts (y-)",
        "7": "Sector 7: plant names and plant materials — Simplicia (l-/r-/s-)",
        "8": "Sector 8: rubrics, headings, dosages, and paragraph incipits (p-/t-/f-)",
    }

    def infer_entry(a: str):
        if a in verified_glosses:
            tag, desc = verified_glosses[a]
            return "VERIFIED", tag, desc
        r1 = a.split(".")[0]
        if start_cnt[a] >= 6:
            return "STRUCTURAL", "INIT", f"Paragraph or recipe initiator ({start_cnt[a]} paragraph openings)"
        if end_cnt[a] >= 5:
            return "STRUCTURAL", "TERM", f"Final clause marker ({end_cnt[a]} paragraph endings)"
        if r1 == "3":
            return "STRUCTURAL", "VERB_PREP", "Preparation or processing verb (qok- class)"
        if r1 == "2":
            if pharma_labels[a]:
                return "ANCHORED", "VAS/FORM", f"Pharmaceutical vessel or form (labels: {', '.join(pharma_labels[a][:2])})"
            return "STRUCTURAL", "FORM/PREP", "Pharmaceutical base or linking preposition"
        if r1 == "7":
            if 1 <= len(herbal_folios[a]) <= 4:
                fl = ", ".join(herbal_folios[a].keys())
                pl = f"; jars: {', '.join(pharma_labels[a][:2])}" if pharma_labels[a] else ""
                return "ANCHORED", f"HERBA[{fl}]", f"Specific botanical anchor (Herbal: {fl}{pl})"
            return "STRUCTURAL", "SIMPLICIA", "Plant material or plant part (herb, root, leaf)"
        if r1 == "6":
            if zodiac_labels[a]:
                return "ANCHORED", "QUAL/ASTRO", f"Property or astrological marker (Zodiac: {', '.join(zodiac_labels[a][:2])})"
            return "STRUCTURAL", "QUAL/SYMPT", "Material quality, symptom, or anatomical term"
        if r1 == "5":
            return "STRUCTURAL", "GOAL/CLAUSE", "Preposition of purpose or final result predicate"
        if r1 == "8":
            return "STRUCTURAL", "RUBRICA/DOSE", "Heading marker, rubric, measure, or dosage"
        return "STRUCTURAL", "PRED/ACT", "Basic action verb or predicative link"

    lexicon_data = {}
    by_r1 = defaultdict(list)

    for a, cnt in sorted(total_cnt.items(), key=lambda x: (-x[1], x[0])):
        conf, tag, desc = infer_entry(a)
        forms_top = [{"form": w, "count": c} for w, c in addr_forms[a].most_common(6)]
        top_sec = section_cnt[a].most_common(1)[0][0] if section_cnt[a] else "other"
        entry = {
            "address": a,
            "r1": int(a.split(".")[0]),
            "confidence": conf,
            "gloss_tag": tag,
            "description": desc,
            "total_occurrences": cnt,
            "paragraph_starts": start_cnt[a],
            "paragraph_ends": end_cnt[a],
            "dominant_section": top_sec,
            "section_distribution": dict(section_cnt[a]),
            "eva_forms": forms_top,
            "herbal_folios": dict(herbal_folios[a].most_common(6)),
            "pharma_labels": pharma_labels[a][:5],
            "zodiac_labels": zodiac_labels[a][:5],
            "left_neighbors": dict(left_nbr[a].most_common(3)),
            "right_neighbors": dict(right_nbr[a].most_common(3)),
        }
        lexicon_data[a] = entry
        by_r1[a.split(".")[0]].append(entry)

    out_json = Path("docs/voynich_nomenclator_lexicon.json")
    out_json.write_text(json.dumps(lexicon_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # Build the readable Markdown reference NOMENCLATOR_LEXICON.md
    md_lines = [
        "# Consolidated Voynich Manuscript Nomenclator (`R1.R2.R3.R4`)",
        "",
        f"Active nomenclator cells in the corpus (H version): **{len(lexicon_data)}** of `1,728` possible (`8 × 9 × 3 × 8`).",
        "",
        "## Summary of the Eight Outer Rosette Sectors (`R1 = 1..8`)",
        "",
        "| `R1` Sector | Domain and grammatical role | Active cells | Total occurrences |",
        "|---|---|---:|---:|",
    ]
    for r1_key in sorted(r1_domains.keys()):
        entries = by_r1[r1_key]
        tot_occ = sum(e["total_occurrences"] for e in entries)
        md_lines.append(f"| **`R1 = {r1_key}`** | {r1_domains[r1_key]} | {len(entries)} | {tot_occ} |")

    md_lines.append("")
    for r1_key in sorted(r1_domains.keys()):
        entries = by_r1[r1_key]
        md_lines.extend([
            "---",
            f"## {r1_domains[r1_key]}",
            "",
            "| Address | Top EVA forms | Total | Start / End | Status | Gloss | Manuscript interpretation and anchors |",
            "|---|---|---:|---:|---|---|---|",
        ])
        shown = []
        seen = set()
        for e in entries:
            if e["confidence"] in ("VERIFIED", "ANCHORED") or len(shown) < 30:
                if e["address"] not in seen:
                    shown.append(e)
                    seen.add(e["address"])
        shown.sort(key=lambda x: (-x["total_occurrences"], x["address"]))
        for e in shown:
            f_str = ", ".join(f"`{x['form']}`({x['count']})" for x in e["eva_forms"][:3])
            md_lines.append(
                f"| **`{e['address']}`** | {f_str} | {e['total_occurrences']} | "
                f"{e['paragraph_starts']} / {e['paragraph_ends']} | `{e['confidence']}` | "
                f"**{e['gloss_tag']}** | {e['description']} |"
            )
        md_lines.append("")

    out_md = Path("docs/NOMENCLATOR_LEXICON.md")
    out_md.write_text("\n".join(md_lines), encoding="utf-8")

    print("Done. Files created:")
    print(f"  1. {out_json} ({len(lexicon_data)} complete lexicon entries)")
    print(f"  2. {out_md} (structured reference covering eight sectors)")
    for r1_key in sorted(r1_domains.keys()):
        v_cnt = sum(1 for e in by_r1[r1_key] if e["confidence"] in ("VERIFIED", "ANCHORED"))
        print(f"  Sector R1={r1_key}: {len(by_r1[r1_key]):3d} cells (attested/anchored: {v_cnt})")


if __name__ == "__main__":
    main()

