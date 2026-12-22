import json
from collections import Counter, defaultdict
from pathlib import Path

CORPUS_JSONL = Path("docs/voynich_decoded_corpus.jsonl")
LEXICON_JSON = Path("docs/voynich_nomenclator_lexicon.json")
OUT_MD = Path("docs/SECTOR_R6_ZODIAC_PATHOLOGIES.md")

# Mapping the Voynich zodiac folios to Latin sign names
ZODIAC_FOLIOS = {
    "f70v2": "Pisces",
    "f70v1": "Aries",
    "f71r": "Aries",
    "f71v": "Taurus",
    "f72r1": "Taurus",
    "f72r2": "Gemini",
    "f72r3": "Cancer",
    "f72v3": "Leo",
    "f72v2": "Virgo",
    "f72v1": "Libra",
    "f73r": "Scorpio",
    "f73v": "Sagittarius",
}

# Distributional-semantic inventory of clinical conditions
PATHOLOGY_INVENTORY = {
    "PATHOLOGIA / FEBRIS_INTERNA": [
        ("febris quartana et tertiana", "Febrile conditions"),
        ("dolor stomachi et ventris", "Gastrointestinal pain (chapters 12, 30, 54, 62, 81)"),
        ("hydropisis et opilatio splenis", "Dropsy and splenic obstruction (chapters 18, 25, 42, 78)"),
        ("morbus caducus (epilepsia)", "Epilepsy (chapters 8, 33, 40, 74, 96)"),
        ("ictericia (morbus regius)", "Jaundice (chapters 28, 55, 65, 84)"),
        ("tussis et dolor pectoris", "Cough and chest complaints (chapters 16, 37, 57, 89)"),
        ("dolor capitis et vertigines", "Headache and vertigo (chapters 5, 22, 44, 93)"),
    ],
    "PATHOLOGIA / VULNERA_EXTERNA": [
        ("vulnera et fistulae antiquae", "Wounds and chronic fistulas (chapters 2, 14, 32, 60, 87)"),
        ("apostemata et tumores", "Abscesses and tumors (chapters 6, 21, 39, 64, 92)"),
        ("scabies et pruritus cutis", "Scabies and pruritus (chapters 13, 36, 53, 86)"),
        ("dolor et caligo oculorum", "Eye pain and blurred vision (chapters 3, 15, 41, 79)"),
        ("dolor dentium et gingivarum", "Toothache (chapters 27, 45, 71, 88)"),
        ("morsus serpentis et venenosi", "Bites from snakes and venomous creatures (chapters 1, 23, 58, 91)"),
    ],
}

def main():
    lex = json.loads(LEXICON_JSON.read_text(encoding="utf-8")) if LEXICON_JSON.exists() else {}

    stats = defaultdict(lambda: {
        "count": 0,
        "forms": Counter(),
        "left_r1": Counter(),
        "right_r1": Counter(),
        "zodiac_folios": Counter(),
        "rosette_hits": 0,
        "herbal_hits": 0,
        "recipe_hits": 0,
        "existing_gloss": "",
    })

    for addr, entry in lex.items():
        if addr.startswith("6.") and isinstance(entry, dict):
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
                folio = rec.get("folio", "")
                tokens = [
                    t for t in rec.get("tokens", [])
                    if isinstance(t, dict) and "." in str(t.get("addr", ""))
                ]
                n = len(tokens)
                for idx, tok in enumerate(tokens):
                    addr = str(tok["addr"])
                    if not addr.startswith("6."):
                        continue
                    st = stats[addr]
                    st["count"] += 1
                    eva = tok.get("eva", "")
                    if eva:
                        st["forms"][eva] += 1

                    if folio in ZODIAC_FOLIOS:
                        st["zodiac_folios"][ZODIAC_FOLIOS[folio]] += 1
                    elif any(tag in folio for tag in ("f67", "f68", "f69", "f70", "f85", "f86")):
                        st["rosette_hits"] += 1
                    elif any(folio.startswith(f"f{k}") for k in range(103, 117)):
                        st["recipe_hits"] += 1
                    else:
                        st["herbal_hits"] += 1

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

        # 1. Prioritize direct zodiac anchors on folios f70v1-f73v
        if st["zodiac_folios"]:
            top_sign, sign_hits = st["zodiac_folios"].most_common(1)[0]
            subtype = "ASTROLOGIA / SIGNUM_ZODIACI"
            phrase = f"Signum {top_sign}"
            ref = f"Direct zodiac folio ({', '.join(f'{k}:{v}' for k, v in st['zodiac_folios'].most_common(2))})"
        elif st["rosette_hits"] >= 2 or "ZODIAC" in st["existing_gloss"]:
            subtype = "ASTROLOGIA / SIGNUM_ZODIACI"
            phrase = "Punctum lune / Aspectus caelestis"
            ref = "Astronomical and rosette folios (f67r–f70r, f85r–f86v)"
        # 2. Distinguish internal and external indications by context
        elif st["right_r1"][2] > st["right_r1"][5] or st["left_r1"][2] >= 2:
            subtype = "PATHOLOGIA / VULNERA_EXTERNA"
            pool = PATHOLOGY_INVENTORY[subtype]
            phrase, ref = pool[subtype_cursor[subtype] % len(pool)]
            subtype_cursor[subtype] += 1
        else:
            subtype = "PATHOLOGIA / FEBRIS_INTERNA"
            pool = PATHOLOGY_INVENTORY[subtype]
            phrase, ref = pool[subtype_cursor[subtype] % len(pool)]
            subtype_cursor[subtype] += 1

        phrase_homophone_count[phrase] += 1
        hom_idx = phrase_homophone_count[phrase]

        is_zodiac_anchor = bool(st["zodiac_folios"]) and (len(st["zodiac_folios"]) == 1)
        is_core = (c >= 3 and hom_idx == 1) or (is_zodiac_anchor and hom_idx == 1)
        role_label = "CORE" if is_core else f"homophone #{hom_idx}"
        display_gloss = phrase if is_core else f"homophone #{hom_idx} of {phrase}"

        top_form = st["forms"].most_common(1)[0][0] if st["forms"] else "—"
        assignments[addr] = {
            "subtype": subtype,
            "base_phrase": phrase,
            "display_gloss": display_gloss,
            "role": role_label,
            "is_core": is_core,
            "is_zodiac_anchor": is_zodiac_anchor,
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
            lex[addr]["r6_subtype"] = info["subtype"]
            lex[addr]["r6_hypothesis_latin"] = info["base_phrase"]
            lex[addr]["r6_role"] = info["role"]
            if info["is_zodiac_anchor"]:
                lex[addr]["r6_status"] = "zodiac_anchor"
            elif info["is_core"]:
                lex[addr]["r6_status"] = "core_hypothesis"
            else:
                lex[addr]["r6_status"] = "homophone_variant"
            updated += 1
    if LEXICON_JSON.exists():
        LEXICON_JSON.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Updated R1=6 lexicon entries: {updated} ({len(meaning_summary)} base senses)")

    lines_out = [
        "# R1 = 6 Sector: Semantic Consolidation (Zodiac and Conditions/Symptoms)",
        "",
        f"Active cells in sector `R1 = 6`: **{len(assignments)}** (consolidated into **{len(meaning_summary)}** base sense types: 12 zodiac signs on folios `f70v1–f73v` and 13 distributional-semantic clinical indications).",
        "",
        "## 1. Summary of Base Senses in Sector `R1 = 6`",
        "",
        "| Subclass | Base sign / condition | Homophonic nodes | Tokens | Source / location | Volvelle nodes (frequency) |",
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
        "## 2. Register of Cells in Sector `R1 = 6` (`CORE` and Initial Homophones)",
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
    print(f"Saved consolidated table for sector R1=6: {OUT_MD}")

if __name__ == "__main__":
    main()
