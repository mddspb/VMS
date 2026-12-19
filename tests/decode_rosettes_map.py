import json
import re
from collections import Counter, defaultdict
from pathlib import Path

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    jsonl_path = out_dir / "voynich_decoded_corpus.jsonl"

    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    rosette_records = []
    rosette_gloss_cnt = Counter()
    rosette_addr_cnt = Counter()

    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            fol = rec["folio"]
            if fol.startswith(("f85", "f86")):
                for t in rec["tokens"]:
                    if t["addr"] in lexicon:
                        t["gloss"] = lexicon[t["addr"]]["gloss_tag"]
                    rosette_gloss_cnt[t["gloss"]] += 1
                    rosette_addr_cnt[t["addr"]] += 1
                rosette_records.append(rec)

    print(f"=== РАЗВОРОТ 9 РОЗЕТОК (f85r–f86v): {len(rosette_records)} СТРОК, {sum(rosette_gloss_cnt.values())} ТОКЕНОВ ===")
    print("\n--- Распределение семантических классов на карте вольвеллы (f85–f86) ---")
    for g, c in rosette_gloss_cnt.most_common(15):
        print(f"  {g:20s}: {c:3d}x")

    print("\n--- Топ-15 ключевых узлов на развороте f85–f86 ---")
    for addr, c in rosette_addr_cnt.most_common(15):
        e = lexicon.get(addr, {})
        top_w = e["eva_forms"][0]["form"] if e.get("eva_forms") else "?"
        print(f"  {addr:7s} ({top_w:9s}) | {c:2d}x на f85-86 (всего {e.get('total_occurrences',0):3d}x) | {e.get('gloss_tag','?'):16s} | {e.get('description','')[:55]}")

    # Выводим полный текст ключевого листа 9 розеток (f86v3 / f86v4 / f86v5 / f86v6)
    print("\n================ ПОСТРОЧНАЯ ДЕШИФРОВКА РОЗЕТОЧНОЙ КАРТЫ [f86v*] ================")
    for rec in rosette_records:
        if not rec["folio"].startswith("f86v"):
            continue
        flags = []
        if rec["is_paragraph_start"]:
            flags.append("НАЧАЛО")
        if rec["has_end_of_thought"]:
            flags.append("КОНЕЦ <$>")
        f_s = f" [{'|'.join(flags)}]" if flags else ""
        print(f"\n<{rec['folio']}.{rec['locus']}>{f_s}:")
        parts = []
        for t in rec["tokens"]:
            e = lexicon.get(t["addr"], {})
            hints = []
            if e.get("botanical_candidates"):
                hints.append("Бот:" + e["botanical_candidates"][0].split(": ")[1].split(" (")[0])
            if e.get("melothesia_signs"):
                hints.append("Зод:" + e["melothesia_signs"][0].split(" (")[0])
            if e.get("pharma_labels"):
                hints.append("Банка:" + e["pharma_labels"][0].split(":")[1])
            h_s = f" ({';'.join(hints)})" if hints else ""
            parts.append(f"{t['eva']} [{t['addr']} | {t['gloss']}{h_s}]")
        print("  " + "  ->  ".join(parts))

if __name__ == "__main__":
    main()

