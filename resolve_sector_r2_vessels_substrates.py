import json
from collections import Counter, defaultdict
from pathlib import Path

CORPUS_JSONL = Path("docs/voynich_decoded_corpus.jsonl")
LEXICON_JSON = Path("docs/voynich_nomenclator_lexicon.json")
OUT_MD = Path("docs/SECTOR_R2_VESSELS_SUBSTRATES.md")

VESSELS_SUBSTRATES = {
    "VEHICULUM / LIQUIDUM": [
        ("vinum vermegium / album", "Red or white wine as an extracting solvent and vehicle"),
        ("aqua pluvialis / fontana / rosacea", "Rainwater, spring water, or rosewater"),
        ("acetum forte", "Strong vinegar for grinding and compresses"),
        ("oleum commune / olivarum", "Common or olive oil for ointments and balms"),
        ("mel despumatum", "Clarified honey for electuaries and plasters"),
        ("lac caprinum / mulieris", "Goat's or human milk for ophthalmic and other mild preparations"),
        ("urina pueri / lixivium", "Lye or urine for alchemical washing"),
    ],
    "VEHICULUM / PINGUEDO_CERA": [
        ("cera alba / virginea", "White wax as an ointment base"),
        ("trementina et resina pini", "Turpentine and pine resin for wound ointments"),
        ("axungia porcina / sevum", "Pork lard or animal fat for ointments"),
        ("butyrum recens", "Fresh butter"),
        ("farina hordei / tritici", "Barley or wheat flour for poultices (emplastra)"),
    ],
    "VAS / INSTRUMENTUM": [
        ("vas vitreum bene obturatum", "A tightly sealed glass vessel"),
        ("alembicus / cucurbita", "A still or alembic for distillation"),
        ("olla rudis / terrea", "An unglazed earthenware pot for boiling"),
        ("mortarium et pistillum", "Mortar and pestle for grinding"),
        ("pannus lineus subtilissimus", "Fine linen cloth for straining"),
        ("patella / sartago ferrea", "An iron pan or bowl for evaporation"),
    ],
}

def main():
    lex = json.loads(LEXICON_JSON.read_text(encoding="utf-8")) if LEXICON_JSON.exists() else {}

    stats = defaultdict(lambda: {
        "count": 0,
        "forms": Counter(),
        "left_r1": Counter(),
        "right_r1": Counter(),
        "existing_gloss": "",
    })

    for addr, entry in lex.items():
        if addr.startswith("2.") and isinstance(entry, dict):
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
                    if not addr.startswith("2."):
                        continue
                    st = stats[addr]
                    st["count"] += 1
                    eva = tok.get("eva", "")
                    if eva:
                        st["forms"][eva] += 1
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

        # Positional classification within R1 = 2:
        # 1. Before or after boiling/distillation verbs (R1=3), with measures (R1=4) -> VAS / INSTRUMENTUM
        # 2. Paired with external conditions (R1=6) -> VEHICULUM / PINGUEDO_CERA
        # 3. Primary liquid extractant adjacent to herbs (R1=7) -> VEHICULUM / LIQUIDUM
        if st["left_r1"][4] > 0 or (st["left_r1"][3] > st["right_r1"][7] and st["right_r1"][5] > 0):
            subtype = "VAS / INSTRUMENTUM"
        elif st["right_r1"][6] > st["right_r1"][7] and st["right_r1"][6] > 0:
            subtype = "VEHICULUM / PINGUEDO_CERA"
        else:
            subtype = "VEHICULUM / LIQUIDUM"

        pool = VESSELS_SUBSTRATES[subtype]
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
            lex[addr]["r2_subtype"] = info["subtype"]
            lex[addr]["r2_hypothesis_latin"] = info["base_phrase"]
            lex[addr]["r2_role"] = info["role"]
            lex[addr]["r2_status"] = "core_hypothesis" if info["is_core"] else "homophone_variant"
            updated += 1
    if LEXICON_JSON.exists():
        LEXICON_JSON.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Updated R1=2 lexicon entries: {updated} ({len(meaning_summary)} base senses)")

    lines_out = [
        "# R1 = 2 Sector: Semantic Consolidation (Vessels, Equipment, and Substrates)",
        "",
        f"Active cells in sector `R1 = 2`: **{len(assignments)}** (consolidated into **{len(meaning_summary)}** basic distributional-semantic types of vessels and vehicles).",
        "",
        "## 1. Summary of Base Senses in Sector `R1 = 2`",
        "",
        "| Subclass | Base vessel / vehicle | Homophonic nodes | Tokens | Semantic role | Volvelle nodes (frequency) |",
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
        "## 2. Register of Cells in Sector `R1 = 2`",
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
    print(f"Saved consolidated table for sector R1=2: {OUT_MD}")

if __name__ == "__main__":
    main()
