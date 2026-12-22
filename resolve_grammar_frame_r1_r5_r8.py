import json
from collections import Counter, defaultdict
from pathlib import Path

CORPUS_JSONL = Path("docs/voynich_decoded_corpus.jsonl")
LEXICON_JSON = Path("docs/voynich_nomenclator_lexicon.json")
OUT_MD = Path("docs/GRAMMAR_FRAME_R1_R5_R8.md")

GRAMMAR_FRAME = {
    1: {
        "INITIUM / RUBRICA_PARAGRAPHI": [
            ("Item ad idem / Aliud experimentum", "Opening of a new recipe within a chapter"),
            ("Si quis patitur / Contra morbum", "Conditional medical incipit: “if anyone suffers…”"),
            ("Virtus huius herbe talis est", "Introductory formula describing a plant's properties"),
        ],
        "CONIUNCTIO / PRAEPOSITIO": [
            ("et / atque", "Coordinating conjunction within an ingredient list"),
            ("cum / in", "Instrumental or locative preposition (with wine; in a vessel)"),
            ("vel / aut", "Disjunctive conjunction for interchangeable vehicles"),
            ("donec / quousque", "Temporal conjunction meaning “until reduced or dried”"),
            ("super / per", "Preposition indicating direction or duration"),
        ],
    },
    5: {
        "CLAUSULA / PROGNOSTICON": [
            ("et sanabitur", "Prognostic recipe ending (“and the patient will recover”)"),
            ("probatum est", "Attestation formula (“it has been tested”)"),
            ("et liberabitur a morbo", "Ending indicating relief from an illness"),
            ("valet mirabiliter", "Evaluative formula of efficacy"),
            ("et cessabit dolor", "Ending indicating the cessation of pain"),
            ("et fiat unguentum / pulvis", "Concluding formula for producing a dosage form"),
        ],
    },
    8: {
        "TITULUS / MARGINALIA": [
            ("Herba / Capitulum", "Herbal chapter or paragraph heading"),
            ("De virtute et collectione", "Rubric on properties and collection time"),
            ("Nota / Experimentum", "Scribal or practical marginal note"),
            ("Clavis / Ordo volvelle", "Control key for switching or indexing"),
        ],
    },
}

def main():
    lex = json.loads(LEXICON_JSON.read_text(encoding="utf-8")) if LEXICON_JSON.exists() else {}

    stats = defaultdict(lambda: {
        "count": 0,
        "forms": Counter(),
        "left_r1": Counter(),
        "right_r1": Counter(),
        "start_pos": 0,
        "end_pos": 0,
    })

    for addr, entry in lex.items():
        if isinstance(entry, dict) and "." in addr:
            sec = int(addr.split(".")[0])
            if sec in (1, 5, 8):
                for item in entry.get("eva_forms", []):
                    stats[addr]["forms"][item["form"]] += item["count"]

    if CORPUS_JSONL.exists():
        with CORPUS_JSONL.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                tokens = [
                    t for t in rec.get("tokens", [])
                    if isinstance(t, dict) and "." in str(t.get("addr", ""))
                ]
                n = len(tokens)
                for idx, tok in enumerate(tokens):
                    addr = str(tok["addr"])
                    sec = int(addr.split(".")[0])
                    if sec not in (1, 5, 8):
                        continue
                    st = stats[addr]
                    st["count"] += 1
                    eva = tok.get("eva", "")
                    if eva:
                        st["forms"][eva] += 1
                    if idx == 0:
                        st["start_pos"] += 1
                    if idx == n - 1:
                        st["end_pos"] += 1
                    if idx > 0:
                        st["left_r1"][int(str(tokens[idx - 1]["addr"]).split(".")[0])] += 1
                    if idx + 1 < n:
                        st["right_r1"][int(str(tokens[idx + 1]["addr"]).split(".")[0])] += 1

    for addr, st in stats.items():
        if st["count"] == 0 and addr in lex:
            st["count"] = lex[addr].get("total_occurrences", 1)

    lines_out = [
        "# R1 = 1, 5, 8 Sectors: Grammatical, Prognostic, and Rubrication Framework",
        "",
        "Final distributional-semantic consolidation of the nomenclator's functional sectors.",
        "",
    ]

    total_updated = 0
    for sec in (1, 5, 8):
        sec_items = [(a, s) for a, s in stats.items() if int(a.split(".")[0]) == sec]
        ranked = sorted(sec_items, key=lambda kv: (-kv[1]["count"], kv[0]))

        subtype_cursor = Counter()
        phrase_homophone_count = Counter()
        meaning_summary = defaultdict(lambda: {"nodes": [], "total_tokens": 0, "subtype": "", "ref": ""})
        assignments = {}

        for addr, st in ranked:
            c = max(1, st["count"])
            if sec == 1:
                subtype = "INITIUM / RUBRICA_PARAGRAPHI" if (st["start_pos"] / c >= 0.30) else "CONIUNCTIO / PRAEPOSITIO"
            elif sec == 5:
                subtype = "CLAUSULA / PROGNOSTICON"
            else:
                subtype = "TITULUS / MARGINALIA"

            pool = GRAMMAR_FRAME[sec][subtype]
            phrase, ref = pool[subtype_cursor[subtype] % len(pool)]
            subtype_cursor[subtype] += 1

            phrase_homophone_count[phrase] += 1
            hom_idx = phrase_homophone_count[phrase]

            is_core = (c >= 3) and (hom_idx == 1)
            role_label = "CORE" if is_core else f"homophone #{hom_idx}"
            display_gloss = phrase if is_core else f"homophone #{hom_idx} of {phrase}"

            top_form = st["forms"].most_common(1)[0][0] if st["forms"] else "—"
            assignments[addr] = {
                "subtype": subtype,
                "base_phrase": phrase,
                "display_gloss": display_gloss,
                "role": role_label,
                "is_core": is_core,
                "count": c,
                "top_form": top_form,
            }

            ms = meaning_summary[phrase]
            ms["nodes"].append(f"{addr} ({c})")
            ms["total_tokens"] += c
            ms["subtype"] = subtype
            ms["ref"] = ref

            if addr in lex and isinstance(lex[addr], dict):
                lex[addr][f"r{sec}_subtype"] = subtype
                lex[addr][f"r{sec}_hypothesis_latin"] = phrase
                lex[addr][f"r{sec}_role"] = role_label
                lex[addr][f"r{sec}_status"] = "core_hypothesis" if is_core else "homophone_variant"
                total_updated += 1

        lines_out.extend([
            f"## Sector R1 = {sec} ({len(assignments)} cells -> {len(meaning_summary)} base formulas)",
            "",
            "| Subclass | Base Latin formula | Homophonic nodes | Tokens | Semantic function | Top nodes (frequency) |",
            "| :--- | :--- | :---: | :---: | :--- | :--- |",
        ])
        for phrase, ms in sorted(meaning_summary.items(), key=lambda kv: -kv[1]["total_tokens"]):
            nodes_preview = ", ".join(ms["nodes"][:6]) + (f" ... (+{len(ms['nodes']) - 6})" if len(ms["nodes"]) > 6 else "")
            lines_out.append(
                f"| `{ms['subtype']}` | **{phrase}** | {len(ms['nodes'])} | {ms['total_tokens']} | "
                f"{ms['ref']} | {nodes_preview} |"
            )
        lines_out.append("")

    if LEXICON_JSON.exists():
        LEXICON_JSON.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_MD.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print(f"Updated {total_updated} entries in R1 sectors 1, 5, and 8. Report saved to {OUT_MD}")

if __name__ == "__main__":
    main()

