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


def sector_of(code: str) -> int | None:
    if not code or "." not in code:
        return None
    raw_r1 = int(code.split(".", 1)[0])
    return raw_r1 + 1 if raw_r1 <= 7 else raw_r1

def main():
    stats = defaultdict(lambda: {
        "count": 0,
        "forms": Counter(),
        "left_r1": Counter(),
        "right_r1": Counter(),
        "r4_chain": 0,
        "end_pos": 0,
        "zodiac_or_rosette": 0,
    })

    with CORPUS_JSONL.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            folio = rec.get("folio", "")
            tokens = [t for t in rec.get("tokens", []) if not t.get("is_control") and t.get("code")]
            n = len(tokens)
            for idx, tok in enumerate(tokens):
                code = tok["code"]
                sec = sector_of(code)
                if sec != 4:
                    continue
                nom_code = f"4.{code.split('.', 1)[1]}"
                st = stats[nom_code]
                st["count"] += 1
                st["forms"][tok.get("word", "")] += 1
                if idx > 0:
                    l_sec = sector_of(tokens[idx - 1]["code"])
                    if l_sec:
                        st["left_r1"][l_sec] += 1
                        if l_sec == 4:
                            st["r4_chain"] += 1
                if idx + 1 < n:
                    r_sec = sector_of(tokens[idx + 1]["code"])
                    if r_sec:
                        st["right_r1"][r_sec] += 1
                        if r_sec == 4:
                            st["r4_chain"] += 1
                if idx >= max(1, n - 2):
                    st["end_pos"] += 1
                if any(tag in folio for tag in ("f70", "f71", "f72", "f73", "f85", "f86")):
                    st["zodiac_or_rosette"] += 1

    ranked = sorted(stats.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
    subtype_cursor = Counter()
    assignments = {}

    for nom_code, st in ranked:
        c = max(1, st["count"])
        end_ratio = st["end_pos"] / c
        if st["zodiac_or_rosette"] >= 2:
            subtype = "MODUS / GRADUS"
        elif end_ratio >= 0.35:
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
        assignments[nom_code] = {
            "subtype": subtype,
            "hypothesis_latin": gloss,
            "count": st["count"],
            "top_form": st["forms"].most_common(1)[0][0],
            "left_top": st["left_r1"].most_common(2),
            "right_top": st["right_r1"].most_common(2),
        }

    if LEXICON_JSON.exists():
        lex = json.loads(LEXICON_JSON.read_text(encoding="utf-8"))
        updated = 0
        for nom_code, info in assignments.items():
            if nom_code in lex and isinstance(lex[nom_code], dict):
                lex[nom_code]["r4_subtype"] = info["subtype"]
                lex[nom_code]["r4_hypothesis_latin"] = info["hypothesis_latin"]
                lex[nom_code]["r4_status"] = "hypothesis"
                updated += 1
        LEXICON_JSON.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Обновлено гипотетических статей R1=4 в словаре: {updated}")

    lines_out = [
        "# Сектор R1 = 4: полная позиционная разметка мер, долей и режимов",
        "",
        "| Узел | Топ-форма | Частота | Подкласс | Рабочая латинская гипотеза | Левые R1 | Правые R1 |",
        "| :--- | :--- | :---: | :--- | :--- | :--- | :--- |",
    ]
    for nom_code, info in assignments.items():
        l_str = ", ".join(f"R{k}:{v}" for k, v in info["left_top"]) or "—"
        r_str = ", ".join(f"R{k}:{v}" for k, v in info["right_top"]) or "—"
        lines_out.append(
            f"| `{nom_code}` | `{info['top_form']}` | {info['count']} | "
            f"`{info['subtype']}` | *{info['hypothesis_latin']}* | {l_str} | {r_str} |"
        )
    OUT_MD.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print(f"Сохранена таблица всех {len(assignments)} ячеек: {OUT_MD}")

if __name__ == "__main__":
    main()
