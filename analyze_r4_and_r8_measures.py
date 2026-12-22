import json
import re
from collections import Counter, defaultdict
from pathlib import Path

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    jsonl_path = out_dir / "voynich_decoded_corpus.jsonl"

    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    stats = defaultdict(lambda: {
        "total": 0,
        "forms": Counter(),
        "at_para_start": 0,
        "near_ingred_r2_r7": 0,
        "near_final_r5": 0,
        "sec": Counter(),
        "left_nbr": Counter(),
        "right_nbr": Counter(),
    })

    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            fol = rec["folio"]
            m_f = re.match(r"^f(\d+)", fol)
            fnum = int(m_f.group(1)) if m_f else 0
            sec = (
                "herbal" if 1 <= fnum <= 66 else
                "zodiac" if 67 <= fnum <= 73 else
                "balneo" if 75 <= fnum <= 84 else
                "rosettes" if fnum in (85, 86) else
                "pharma" if 87 <= fnum <= 102 else
                "recipes" if 103 <= fnum <= 116 else "other"
            )
            toks = rec["tokens"]
            n = len(toks)
            for i, t in enumerate(toks):
                addr = t["addr"]
                r1 = addr.split(".")[0]
                if r1 not in ("4", "8"):
                    continue
                st = stats[addr]
                st["total"] += 1
                st["forms"][t["eva"].lower()] += 1
                st["sec"][sec] += 1
                if i == 0 and rec["is_paragraph_start"]:
                    st["at_para_start"] += 1

                if i > 0:
                    st["left_nbr"][f"{toks[i-1]['eva']}({toks[i-1]['addr']})"] += 1
                if i + 1 < n:
                    st["right_nbr"][f"{toks[i+1]['eva']}({toks[i+1]['addr']})"] += 1

                for j in range(max(0, i - 2), min(n, i + 3)):
                    if i == j:
                        continue
                    nb_r1 = toks[j]["addr"].split(".")[0]
                    if nb_r1 in ("2", "7"):
                        st["near_ingred_r2_r7"] += 1
                    elif nb_r1 == "5":
                        st["near_final_r5"] += 1

    def classify_r4_r8(addr: str, st: dict):
        tot = max(1, st["total"])
        r1 = addr.split(".")[0]
        p_start = st["at_para_start"] / tot
        p_ing = st["near_ingred_r2_r7"] / tot
        p_fin = st["near_final_r5"] / tot
        p_ros = (st["sec"]["rosettes"] + st["sec"]["zodiac"]) / tot

        if p_start >= 0.35 and st["at_para_start"] >= 2:
            return "RUBRICA / CAPUT", "Heading or rubric for a paragraph or recipe (Caput / Nota / Item)"
        if p_ros >= 0.35 and (st["sec"]["rosettes"] + st["sec"]["zodiac"]) >= 2:
            return "MODUS / GRADUS", "Special term for a scale, phase, or division (rosette map / zodiac)"
        if p_fin >= 0.25 and st["near_final_r5"] >= 2:
            return "TEMPUS / REGIMEN", "Administration schedule or treatment duration (days, morning/evening) before the R1=5 ending"
        if p_ing >= 0.55 and st["near_ingred_r2_r7"] >= 2:
            return "MENSURA / PARS", "Measure of weight, volume, or ingredient proportion (ounce, handful, part)"
        if r1 == "8":
            return "DOSE / RUBRICA", "Pharmaceutical dosage or structural section marker"
        return "TERM / SPEC", "Special modifier or uncommon technical term (R1=4 sector)"

    for target_r1, title in [("4", "R1=4 SECTOR (81 CELLS: SPECIAL TERMS, MEASURES, PROPORTIONS)"),
                             ("8", "R1=8 SECTOR (131 CELLS: RUBRICS, DOSAGES, ADMINISTRATION SCHEDULES)")]:
        print(f"\n=== {title} — TOP 20 NODES ===")
        items = [(a, s) for a, s in stats.items() if a.startswith(f"{target_r1}.")]
        items.sort(key=lambda x: -x[1]["total"])
        for addr, st in items[:20]:
            tag, desc = classify_r4_r8(addr, st)
            top_w = st["forms"].most_common(1)[0][0]
            r_nb = st["right_nbr"].most_common(1)[0][0] if st["right_nbr"] else "-"
            print(
                f"  {addr:7s} ({top_w:9s}) | {st['total']:2d}x | Start:{st['at_para_start']:2d} Ingr:{st['near_ingred_r2_r7']:2d} "
                f"End:{st['near_final_r5']:2d} Ros/Zod:{st['sec']['rosettes']+st['sec']['zodiac']:2d} "
                f"=> {tag:16s} | Right: {r_nb}"
            )

    updated = 0
    for addr, st in stats.items():
        if addr in lexicon:
            tag, desc = classify_r4_r8(addr, st)
            if lexicon[addr]["confidence"] != "VERIFIED":
                lexicon[addr]["gloss_tag"] = tag
                lexicon[addr]["description"] = desc
                updated += 1

    lex_path.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nRefined {updated} R1=4 and R1=8 entries in {lex_path}")

if __name__ == "__main__":
    main()
