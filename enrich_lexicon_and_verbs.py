import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from medieval_botany import (
    BOTANY_BY_FOLIO,
    extract_linnaean_names,
    resolve_medieval_botany,
)

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    (out_dir / "voynich_botany_index.json").write_text(
        json.dumps(BOTANY_BY_FOLIO, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    # Часть 3: Обогащение сектора R1 = 7 и кластеризация глаголов R1 = 3
    enriched_count = 0
    for addr, entry in lexicon.items():
        if entry.get("r1") != 7:
            continue
        candidates = []
        for fol in entry.get("herbal_folios", {}):
            if fol in BOTANY_BY_FOLIO:
                candidates.append(f"{fol}: {BOTANY_BY_FOLIO[fol]}")
        for lbl in entry.get("pharma_labels", []):
            fol_part = lbl.split(".")[0]
            if fol_part in BOTANY_BY_FOLIO:
                candidates.append(f"{fol_part}: {BOTANY_BY_FOLIO[fol_part]}")
        if candidates:
            uniq = list(dict.fromkeys(candidates))
            entry["botanical_candidates"] = uniq
            botanical_entries = []
            seen_species = set()
            for candidate in uniq:
                for species in extract_linnaean_names(candidate):
                    if species in seen_species:
                        continue
                    seen_species.add(species)
                    resolved = resolve_medieval_botany(species)
                    if resolved:
                        botanical_entries.append(resolved)
            if botanical_entries:
                entry["botanical_medieval"] = botanical_entries
                medieval_names = "; ".join(
                    item["medieval_latin"] for item in botanical_entries
                )
                entry["description"] += (
                    f" | Ботаника XV века: {medieval_names}"
                    f" | Линнеевские соответствия сохранены: {'; '.join(uniq[:2])}"
                )
            else:
                entry["description"] += f" | Ботаника: {'; '.join(uniq[:2])}"
            enriched_count += 1

    lex_path.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2), encoding="utf-8")

    corpus_jsonl = out_dir / "voynich_decoded_corpus.jsonl"
    verb_cnt = Counter()
    verb_forms = defaultdict(Counter)
    verb_herbs = defaultdict(Counter)
    verb_forms_r2 = defaultdict(Counter)

    with corpus_jsonl.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            toks = rec["tokens"]
            for i, t in enumerate(toks):
                addr = t["addr"]
                if not addr.startswith("3."):
                    continue
                verb_cnt[addr] += 1
                verb_forms[addr][t["eva"].lower()] += 1
                for j in range(max(0, i - 2), min(len(toks), i + 3)):
                    if i == j:
                        continue
                    nb = toks[j]["addr"]
                    if nb.startswith("7."):
                        verb_herbs[addr][nb] += 1
                    elif nb.startswith("2."):
                        verb_forms_r2[addr][nb] += 1

    print(f"Ботанический индекс сохранён. Обогащено узлов R1=7: {enriched_count}")
    print("\n=== ТОП-25 ГЛАГОЛОВ ОБРАБОТКИ (R1=3) И ИХ ОКРУЖЕНИЕ (R1=7, R1=2) ===")
    for addr, cnt in verb_cnt.most_common(25):
        top_w = verb_forms[addr].most_common(1)[0][0]
        h_list = []
        for h_addr, h_c in verb_herbs[addr].most_common(2):
            bot = lexicon.get(h_addr, {}).get("botanical_candidates", [])
            b_tag = f" ({bot[0].split(': ')[1].split(' (')[0]})" if bot else ""
            h_list.append(f"{h_addr}{b_tag}x{h_c}")
        v_list = [f"{v_addr}x{v_c}" for v_addr, v_c in verb_forms_r2[addr].most_common(2)]
        print(f"  {addr:7s} ({top_w:8s}) | {cnt:3d}x | Травы: {', '.join(h_list) or '-':35s} | Сосуды/формы: {', '.join(v_list) or '-'}")

if __name__ == "__main__":
    main()
