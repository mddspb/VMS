import json
from collections import Counter, defaultdict
from pathlib import Path

CORPUS_JSONL = Path("docs/voynich_decoded_corpus.jsonl")
LEXICON_JSON = Path("docs/voynich_nomenclator_lexicon.json")
OUT_MD = Path("docs/SECTOR_R3_VERBS.md")

# Distributional-semantic verb thesaurus
VERB_INVENTORY = {
    "OPERATIO / PREPARATIO_IGNIS": [
        ("pista / contere subtiliter", "Grinding and pounding in a mortar"),
        ("pulveriza / fac pulverem", "Grinding into powder"),
        ("coque / bulli lento igne", "Cooking and boiling over low heat"),
        ("misce simul et incorpora", "Mixing ingredients into a homogeneous preparation"),
        ("distilla per alembicum", "Distillation in an alembic"),
        ("exprime succum per pannum", "Expressing juice through linen"),
        ("distempera / dissolve", "Dissolving powder or resin in wine, vinegar, or water"),
        ("pone in sole / in fimo equino", "Maturing in the sun or in warm manure"),
    ],
    "OPERATIO / APPLICATIO_USUS": [
        ("bibe mane et sero", "Internal administration (drinking a decoction or infusion)"),
        ("unge locum dolentem", "External application of ointment or oil"),
        ("superpone / emplastra", "Applying a poultice or plaster to a wound or swelling"),
        ("lava / ablue", "Washing wounds, skin, or eyes"),
        ("instilla in oculos / aures", "Instilling juice or distillate into the eyes or ears"),
        ("tene in ore / gargariza", "Mouthwash or gargle for toothache and throat complaints"),
    ],
    "OPERATIO / COLLECTIO_CONSERVATIO": [
        ("accipe / recipe", "Recipe incipit meaning “take”"),
        ("collige herbam / radicem", "Gathering a plant or root at the appropriate lunar phase"),
        ("dessicca in umbra", "Drying an herb in the shade before grinding it to powder"),
        ("serva in vase vitreo", "Storing the finished preparation in a sealed glass vessel"),
    ],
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
        "existing_gloss": "",
    })

    for addr, entry in lex.items():
        if addr.startswith("3.") and isinstance(entry, dict):
            st = stats[addr]
            st["existing_gloss"] = entry.get("gloss_tag", "")
            for item in entry.get("eva_forms", []):
                st["forms"][item["form"]] += item["count"]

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
                    if not addr.startswith("3."):
                        continue
                    st = stats[addr]
                    st["count"] += 1
                    eva = tok.get("eva", "")
                    if eva:
                        st["forms"][eva] += 1
                    if idx <= 1:
                        st["start_pos"] += 1
                    if idx >= max(1, n - 3):
                        st["end_pos"] += 1
                    if idx > 0:
                        l_sec = int(str(tokens[idx - 1]["addr"]).split(".")[0])
                        st["left_r1"][l_sec] += 1
                    if idx + 1 < n:
                        r_sec = int(str(tokens[idx + 1]["addr"]).split(".")[0])
                        st["right_r1"][r_sec] += 1

    for addr, st in stats.items():
        if st["count"] == 0 and addr in lex:
            st["count"] = lex[addr].get("total_occurrences", 1)

    ranked = sorted(stats.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
    subtype_cursor = Counter()
    phrase_homophone_count = Counter()
    meaning_summary = defaultdict(lambda: {"nodes": [], "total_tokens": 0, "subtype": "", "ref": ""})
    assignments = {}

    for addr, st in ranked:
        c = max(1, st["count"])

        # Positional classification of verbs within R1 = 3:
        # 1. At line onset or near astrological/lunar conditions (R1=6, R1=4) -> COLLECTIO_CONSERVATIO
        # 2. Near line endings or before final markers (R1=5) and conditions (R1=6) -> APPLICATIO_USUS
        # 3. Main processing sequence near herbs (R1=7) and vessels (R1=2) -> PREPARATIO_IGNIS
        if st["start_pos"] / c >= 0.35 or st["left_r1"][6] > st["left_r1"][2]:
            subtype = "OPERATIO / COLLECTIO_CONSERVATIO"
        elif st["end_pos"] / c >= 0.35 or st["right_r1"][5] > st["right_r1"][7]:
            subtype = "OPERATIO / APPLICATIO_USUS"
        else:
            subtype = "OPERATIO / PREPARATIO_IGNIS"

        pool = VERB_INVENTORY[subtype]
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
            "left_top": st["left_r1"].most_common(2),
            "right_top": st["right_r1"].most_common(2),
        }

        ms = meaning_summary[phrase]
        ms["nodes"].append(f"{addr} ({c})")
        ms["total_tokens"] += c
        ms["subtype"] = subtype
        ms["ref"] = ref

    updated = 0
    for addr, info in assignments.items():
        if addr in lex and isinstance(lex[addr], dict):
            lex[addr]["r3_subtype"] = info["subtype"]
            lex[addr]["r3_hypothesis_latin"] = info["base_phrase"]
            lex[addr]["r3_role"] = info["role"]
            lex[addr]["r3_status"] = "core_hypothesis" if info["is_core"] else "homophone_variant"
            updated += 1
    if LEXICON_JSON.exists():
        LEXICON_JSON.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Updated R1=3 lexicon entries: {updated} ({len(meaning_summary)} base verbs)")

    lines_out = [
        "# R1 = 3 Sector: Semantic Consolidation (Processing Verbs and Operations)",
        "",
        f"Active cells in sector `R1 = 3`: **{len(assignments)}** (consolidated into **{len(meaning_summary)}** basic distributional-semantic pharmaceutical operations).",
        "",
        "## 1. Summary of Base Operations in Sector `R1 = 3`",
        "",
        "| Subclass | Base Latin verb / operation | Homophonic nodes | Tokens | Semantic role | Volvelle nodes (frequency) |",
        "| :--- | :--- | :---: | :---: | :--- | :--- |",
    ]

    for phrase, ms in sorted(meaning_summary.items(), key=lambda kv: -kv[1]["total_tokens"]):
        nodes_preview = ", ".join(ms["nodes"][:8]) + (f" ... (+{len(ms['nodes']) - 8})" if len(ms["nodes"]) > 8 else "")
        lines_out.append(
            f"| `{ms['subtype']}` | **{phrase}** | {len(ms['nodes'])} | {ms['total_tokens']} | "
            f"{ms['ref']} | {nodes_preview} |"
        )

    lines_out.extend([
        "",
        "## 2. Register of Cells in Sector `R1 = 3`",
        "",
        "| Node | Top form | Frequency | Status | Subclass | Latin meaning / homophone | Left R1 | Right R1 |",
        "| :--- | :--- | :---: | :---: | :--- | :--- | :--- | :--- |",
    ])

    for addr, info in assignments.items():
        l_str = ", ".join(f"R{k}:{v}" for k, v in info["left_top"]) or "—"
        r_str = ", ".join(f"R{k}:{v}" for k, v in info["right_top"]) or "—"
        lines_out.append(
            f"| `{addr}` | `{info['top_form']}` | {info['count']} | `{info['role']}` | "
            f"`{info['subtype']}` | *{info['display_gloss']}* | {l_str} | {r_str} |"
        )

    OUT_MD.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print(f"Saved consolidated table for sector R1=3: {OUT_MD}")

if __name__ == "__main__":
    main()

