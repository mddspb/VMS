import json
from collections import Counter, defaultdict
from pathlib import Path

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    corpus_path = out_dir / "voynich_decoded_corpus.jsonl"

    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    # Классификация известных форм R1=2 (жидкости vs порошки/мази)
    liquids_r2 = {"2.2.3.8", "2.4.3.3", "2.2.1.7", "2.2.3.7", "2.6.1.5", "2.6.1.8"}
    powders_r2 = {"2.4.1.1", "2.4.2.7", "2.4.3.5", "2.4.3.7", "2.2.1.4"}

    verb_stats = defaultdict(lambda: {
        "total": 0,
        "forms": Counter(),
        "r2_liq": 0,
        "r2_pow": 0,
        "r2_any": Counter(),
        "herbs": Counter(),
        "before_goal_r5": 0,
        "between_ingredients": 0,
        "left_r1": Counter(),
        "right_r1": Counter(),
    })

    with corpus_path.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            toks = rec["tokens"]
            n = len(toks)
            for i, t in enumerate(toks):
                addr = t["addr"]
                r1 = addr.split(".")[0]
                if r1 not in ("1", "3"):
                    continue
                if lexicon.get(addr, {}).get("gloss_tag", "").startswith(("INIT", "TERM", "CONJ", "PART")):
                    continue

                st = verb_stats[addr]
                st["total"] += 1
                st["forms"][t["eva"].lower()] += 1

                l_r1 = toks[i - 1]["addr"].split(".")[0] if i > 0 else "BOS"
                r_r1 = toks[i + 1]["addr"].split(".")[0] if i + 1 < n else "EOS"
                st["left_r1"][l_r1] += 1
                st["right_r1"][r_r1] += 1

                if l_r1 in ("2", "7") and r_r1 in ("2", "7"):
                    st["between_ingredients"] += 1
                if r_r1 == "5":
                    st["before_goal_r5"] += 1

                for j in range(max(0, i - 2), min(n, i + 3)):
                    if i == j:
                        continue
                    nb = toks[j]["addr"]
                    if nb.startswith("2."):
                        st["r2_any"][nb] += 1
                        if nb in liquids_r2:
                            st["r2_liq"] += 1
                        if nb in powders_r2:
                            st["r2_pow"] += 1
                    elif nb.startswith("7."):
                        st["herbs"][nb] += 1

    def classify_verb(addr: str, st: dict):
        tot = max(1, st["total"])
        r1 = addr.split(".")[0]
        p_goal = st["before_goal_r5"] / tot
        p_mix = st["between_ingredients"] / tot
        p_liq = st["r2_liq"] / tot
        p_pow = st["r2_pow"] / tot

        if p_goal >= 0.16:
            return "VERB / APPLICA-DA", "Глагол применения/назначения (приложи / дай / натри перед целью R1=5)"
        if p_mix >= 0.14:
            return "VERB / MISCE-ADDE", "Глагол соединения (смешай / добавь между двумя компонентами)"
        if p_liq > p_pow * 1.4 and st["r2_liq"] >= 4:
            return "VERB / COQUE-INFUNDE", "Глагол жидкостной обработки (свари / настои в воде или масле)"
        if p_pow >= p_liq and st["r2_pow"] >= 3:
            return "VERB / TERE-CONTERE", "Глагол измельчения (разотри / истолки в порошок или мазь)"
        if r1 == "3":
            return "VERB / PRAEPARA", "Общий технологический глагол обработки сырья (класс qok-)"
        return "VERB / FAC-EST", "Базовый предикат действия / состояния (класс R1=1)"

    print("=== ТОП-20 ТЕХНОЛОГИЧЕСКИХ ГЛАГОЛОВ (СЕКТОР R1=3) С КЛАСТЕРИЗАЦИЕЙ ПО ВАЛЕНТНОСТИ ===")
    r3_items = [(a, s) for a, s in verb_stats.items() if a.startswith("3.")]
    r3_items.sort(key=lambda x: -x[1]["total"])

    updated = 0
    for addr, st in r3_items[:20]:
        tag, desc = classify_verb(addr, st)
        top_w = st["forms"].most_common(1)[0][0]
        h_names = []
        for h_a, h_c in st["herbs"].most_common(2):
            bot = lexicon.get(h_a, {}).get("botanical_candidates", [])
            b_short = bot[0].split(": ")[1].split(" (")[0] if bot else h_a
            h_names.append(f"{b_short}({h_c})")
        print(
            f"  {addr:7s} ({top_w:8s}) | {st['total']:3d}x | Жидк:{st['r2_liq']:2d} Пор:{st['r2_pow']:2d} "
            f"Между:{st['between_ingredients']:2d} ДоЦели:{st['before_goal_r5']:2d} => {tag:19s} | Травы: {', '.join(h_names) or '-'}"
        )

    # Обновляем все глаголы R1=3 и R1=1 в словаре
    for addr, st in verb_stats.items():
        if addr in lexicon and st["total"] >= 5:
            tag, desc = classify_verb(addr, st)
            if lexicon[addr]["confidence"] == "STRUCTURAL":
                lexicon[addr]["gloss_tag"] = tag
                lexicon[addr]["description"] = desc
                updated += 1

    lex_path.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nВ словаре {lex_path} обновлено глагольных статей: {updated}")

if __name__ == "__main__":
    main()
