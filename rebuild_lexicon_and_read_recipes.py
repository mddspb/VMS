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
        "1": "Sector 1: incipit verbs, basic action predicates, and function words",
        "2": "Sector 2: pharmaceutical vessels (albarelli), liquid and powdered forms, and prepositions",
        "3": "Sector 3: processing verbs for raw materials (COQUE, TERE, MISCE, APPLICA)",
        "4": "Sector 4: specialized terms, measures, and uncommon modifiers",
        "5": "Sector 5: prepositions of purpose (contra/ad) and final clauses (sanabitur/probatum)",
        "6": "Sector 6: symptoms and conditions (SYMPT), astromedical markers (ASTRO), and qualities",
        "7": "Sector 7: plant names and plant materials — Simplicia and botany",
        "8": "Sector 8: rubrics, headings, dosages, and paragraph incipits",
    }

    by_r1 = defaultdict(list)
    for addr, entry in lexicon.items():
        by_r1[str(entry["r1"])].append(entry)

    # 1. Rebuild NOMENCLATOR_LEXICON.md
    md_lines = [
        "# Consolidated Voynich Manuscript Nomenclator (`R1.R2.R3.R4`) — Complete Edition",
        "",
        f"Active nomenclator cells in the corpus (H version): **{len(lexicon)}** of `1,728` possible (`8 × 9 × 3 × 8`).",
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
        entries = sorted(by_r1[r1_key], key=lambda x: (-x["total_occurrences"], x["address"]))
        md_lines.extend([
            "---",
            f"## {r1_domains[r1_key]}",
            "",
            "| Address | Top EVA forms | Total | Start / End | Gloss | Interpretation, botanical, and pharmaceutical anchors |",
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

    # 2. Update the corpus JSONL and TXT with the latest glosses and prepare recipe previews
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

    print(f"Updated files: {out_md}, {out_txt}, {jsonl_path}")

    # 3. Print an updated translation of the first 12 lines of f103r (three recipes) and first 8 lines of f111v
    for fol, limit in [("f103r", 12), ("f111v", 8)]:
        print(f"\n================ CHECK READING [{fol}] (WITH ENRICHED LEXICON) ================")
        for rec in preview_lines[fol][:limit]:
            fl = " [RECIPE START]" if rec["is_paragraph_start"] else ""
            if rec["has_end_of_thought"]:
                fl += " [END <$>]"
            print(f"\nLine {rec['locus']}{fl}:")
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

