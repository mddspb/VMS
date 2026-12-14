import json
from collections import Counter, defaultdict
from pathlib import Path

CORPUS_JSONL = Path("docs/voynich_decoded_corpus.jsonl")
LEXICON_JSON = Path("docs/voynich_nomenclator_lexicon.json")
OUT_MD = Path("docs/SECTOR_R4_MEASURES.md")

CANDIDATE_LATIN = {
    "MENSURA / PARS_ANA": [
        "totidem", "cuiuslibet rei", "mediam unziam", "unum quartum",
        "medium quartum", "mediam octavam", "pro qualibet vice", "per omni vice",
    ],
    "MENSURA / PONDUS": [
        "onzias decem", "onzias tres", "onzam unam", "mediam libram",
        "mediam unziam pulveris", "unum quartum pulveris", "quater aut quinquies", "per tres vices",
    ],
    "MENSURA / VOLUMEN": [
        "duos cyatos", "unam branchatam", "uno bochali", "unum modicum",
        "uno modico vini calidi", "cum vino vermegio", "cum aceto forti", "cum oleo et cera alba",
    ],
    "TEMPUS / REGIMEN": [
        "per spatium XV dierum", "per spatium XXX dierum", "per spatium X dierum",
        "per spatium III dierum", "per spatium V dierum", "per spatium IX dierum",
        "per spatium XII dierum", "per spatium XL dierum",
        "in mane et in sero", "ieiuno stomacho", "per spatium trium horarum", "per spatium unius hore",
    ],
    "MODUS / GRADUS": [
        "die III lune", "die IV lune", "die X lune", "die XII lune",
        "die XV lune", "in puncto lune Taurus", "in puncto lune Gemini", "ante horam tertiam",
    ],
}

def main():
    lex = json.loads(LEXICON_JSON.read_text(encoding="utf-8")) if LEXICON_JSON.exists() else {}

    stats = defaultdict(lambda: {
        "count": 0,
        "forms": Counter(),
        "left_r1": Counter(),
        "right_r1": Counter(),
        "r4_chain": 0,
        "end_pos": 0,
        "zodiac_or_rosette": 0,
        "existing_gloss": "",
    })

    # Предзаполняем все ячейки сектора 4 из словаря
    for addr, entry in lex.items():
        if addr.startswith("4.") and isinstance(entry, dict):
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
                    if not addr.startswith("4."):
                        continue
                    st = stats[addr]
                    st["count"] += 1
                    eva = tok.get("eva", "")
                    if eva:
                        st["forms"][eva] += 1
                    if idx > 0:
                        l_sec = int(str(tokens[idx - 1]["addr"]).split(".")[0])
                        st["left_r1"][l_sec] += 1
                        if l_sec == 4:
                            st["r4_chain"] += 1
                    if idx + 1 < n:
                        r_sec = int(str(tokens[idx + 1]["addr"]).split(".")[0])
                        st["right_r1"][r_sec] += 1
                        if r_sec == 4:
                            st["r4_chain"] += 1
                    if idx >= max(1, n - 2):
                        st["end_pos"] += 1
                    if any(tag in folio for tag in ("f70", "f71", "f72", "f73", "f85", "f86")):
                        st["zodiac_or_rosette"] += 1

    # Если jsonl не покрывал какие-то ячейки из словаря, берём их счётчик из словаря
    for addr, st in stats.items():
        if st["count"] == 0 and addr in lex:
            st["count"] = lex[addr].get("total_occurrences", 1)

    ranked = sorted(stats.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
    subtype_cursor = Counter()
    assignments = {}

    for addr, st in ranked:
        c = max(1, st["count"])
        end_ratio = st["end_pos"] / c
        if st["zodiac_or_rosette"] >= 2:
            subtype = "MODUS / GRADUS"
        elif end_ratio >= 0.35 or st["existing_gloss"] == "TEMPUS / REGIMEN":
            subtype = "TEMPUS / REGIMEN"
        elif st["r4_chain"] >= 1:
            subtype = "MENSURA / PARS_ANA"
        elif st["right_r1"][7] >= st["right_r1"][3] and st["right_r1"][7] > 0:
            subtype = "MENSURA / VOLUMEN"
        else:
            subtype = "MENSURA / PONDUS"

        pool = CANDIDATE_LATIN[subtype]
        slot_idx = subtype_cursor[subtype]
        subtype_cursor[subtype] += 1
        gloss = pool[slot_idx] if slot_idx < len(pool) else f"{pool[slot_idx % len(pool)]}_{slot_idx + 1}"
        top_form = st["forms"].most_common(1)[0][0] if st["forms"] else "—"
        assignments[addr] = {
            "subtype": subtype,
            "hypothesis_latin": gloss,
            "count": st["count"],
            "top_form": top_form,
            "left_top": st["left_r1"].most_common(2),
            "right_top": st["right_r1"].most_common(2),
        }

    updated = 0
    for addr, info in assignments.items():
        if addr in lex and isinstance(lex[addr], dict):
            lex[addr]["r4_subtype"] = info["subtype"]
            lex[addr]["r4_hypothesis_latin"] = info["hypothesis_latin"]
            lex[addr]["r4_status"] = "hypothesis"
            updated += 1
    if LEXICON_JSON.exists():
        LEXICON_JSON.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Обновлено гипотетических статей R1=4 в словаре: {updated}")

    lines_out = [
        "# Сектор R1 = 4: полная позиционная разметка мер, долей и режимов",
        "",
        "| Узел | Топ-форма | Частота | Подкласс | Рабочая латинская гипотеза | Левые R1 | Правые R1 |",
        "| :--- | :--- | :---: | :--- | :--- | :--- | :--- |",
    ]
    for addr, info in assignments.items():
        l_str = ", ".join(f"R{k}:{v}" for k, v in info["left_top"]) or "—"
        r_str = ", ".join(f"R{k}:{v}" for k, v in info["right_top"]) or "—"
        lines_out.append(
            f"| `{addr}` | `{info['top_form']}` | {info['count']} | "
            f"`{info['subtype']}` | *{info['hypothesis_latin']}* | {l_str} | {r_str} |"
        )
    OUT_MD.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print(f"Сохранена таблица всех {len(assignments)} ячеек: {OUT_MD}")

if __name__ == "__main__":
    main()
