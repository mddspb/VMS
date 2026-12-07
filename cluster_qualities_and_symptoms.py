import json
from collections import Counter, defaultdict
from pathlib import Path
import re

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    corpus_path = out_dir / "voynich_decoded_corpus.jsonl"

    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    q_stats = defaultdict(lambda: {
        "total": 0,
        "forms": Counter(),
        "sec": Counter(),
        "near_contra_r5": 0,
        "near_herb_r7": 0,
        "near_verb_r3": 0,
        "herbs": Counter(),
    })

    with corpus_path.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            fol = rec["folio"]
            m_f = re.match(r"^f(\d+)", fol)
            fnum = int(m_f.group(1)) if m_f else 0
            sec = (
                "herbal" if 1 <= fnum <= 66 else
                "zodiac" if 67 <= fnum <= 73 else
                "balneo" if 75 <= fnum <= 84 else
                "pharma" if 87 <= fnum <= 102 else
                "recipes" if 103 <= fnum <= 116 else "other"
            )
            toks = rec["tokens"]
            n = len(toks)
            for i, t in enumerate(toks):
                addr = t["addr"]
                if not addr.startswith("6."):
                    continue
                st = q_stats[addr]
                st["total"] += 1
                st["forms"][t["eva"].lower()] += 1
                st["sec"][sec] += 1

                for j in range(max(0, i - 2), min(n, i + 3)):
                    if i == j:
                        continue
                    nb = toks[j]["addr"]
                    if nb.startswith("5."):
                        st["near_contra_r5"] += 1
                    elif nb.startswith("7."):
                        st["near_herb_r7"] += 1
                        st["herbs"][nb] += 1
                    elif nb.startswith("3."):
                        st["near_verb_r3"] += 1

    def classify_r6(addr: str, st: dict):
        tot = max(1, st["total"])
        p_r5 = st["near_contra_r5"] / tot
        p_bal = st["sec"]["balneo"] / tot
        p_zod = st["sec"]["zodiac"] / tot
        p_herb = st["sec"]["herbal"] / tot

        if p_r5 >= 0.22 and st["near_contra_r5"] >= 3:
            return "SYMPT / MORBUS", "Симптом / показание к лечению (рядом с целевым предлогом R1=5 contra/ad)"
        if p_bal >= 0.28 and st["sec"]["balneo"] >= 4:
            return "ANAT / BALNEUM", "Анатомический термин / состояние тела в бальнеологии (f75r–f84v)"
        if p_zod >= 0.25 and st["sec"]["zodiac"] >= 3:
            return "ASTRO / TEMPUS", "Астромедицинский маркер / время сбора или фаза Зодиака"
        if p_herb >= 0.45:
            return "QUAL / HUMOR", "Гуморальное качество растения (горячий / холодный / сухой / влажный)"
        return "QUAL / MODIF", "Фармацевтическое свойство или модификатор состояния сырья"

    print("=== ТОП-25 УЗЛОВ СЕКТОРА R1=6 (КАЧЕСТВА, СИМПТОМЫ, АНАТОМИЯ И АСТРОЛОГИЯ) ===")
    r6_items = sorted(q_stats.items(), key=lambda x: -x[1]["total"])
    updated = 0
    for addr, st in r6_items[:25]:
        tag, desc = classify_r6(addr, st)
        top_w = st["forms"].most_common(1)[0][0]
        h_names = []
        for h_a, h_c in st["herbs"].most_common(2):
            bot = lexicon.get(h_a, {}).get("botanical_candidates", [])
            b_short = bot[0].split(": ")[1].split(" (")[0] if bot else h_a
            h_names.append(f"{b_short}({h_c})")
        print(
            f"  {addr:7s} ({top_w:8s}) | {st['total']:2d}x | Трав:{st['sec']['herbal']:2d} Бан:{st['sec']['balneo']:2d} "
            f"Зод:{st['sec']['zodiac']:2d} Рец:{st['sec']['recipes']:2d} УЦели:{st['near_contra_r5']:2d} "
            f"=> {tag:15s} | Травы: {', '.join(h_names) or '-'}"
        )

    for addr, st in q_stats.items():
        if addr in lexicon and st["total"] >= 3:
            tag, desc = classify_r6(addr, st)
            z_lbls = lexicon[addr].get("zodiac_labels", [])
            z_note = f" (Зодиак: {', '.join(z_lbls[:2])})" if z_lbls else ""
            lexicon[addr]["gloss_tag"] = tag
            lexicon[addr]["description"] = desc + z_note
            updated += 1

    lex_path.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nВ словаре {lex_path} уточнено статей сектора R1=6: {updated}")

if __name__ == "__main__":
    main()

