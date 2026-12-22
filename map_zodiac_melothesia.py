import json
from collections import defaultdict
from pathlib import Path

MELOTHESIA = {
    "f70v2": "Aries (head / eyes / fever)",
    "f70v1": "Pisces (feet / phlegm)",
    "f71r": "Taurus (neck / throat)",
    "f71v": "Gemini (shoulders / arms / lungs)",
    "f72r1": "Cancer (chest / stomach)",
    "f72r2": "Leo (heart / back)",
    "f72r3": "Virgo (abdomen / intestines)",
    "f72v3": "Libra (lower back / kidneys)",
    "f72v2": "Scorpio (groin / bladder)",
    "f72v1": "Sagittarius (thighs / liver)",
    "f73r": "Capricorn (knees / joints)",
    "f73v": "Aquarius (shins / blood)",
}

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    jsonl_path = out_dir / "voynich_decoded_corpus.jsonl"

    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))
    addr_signs = defaultdict(set)

    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            fol = rec["folio"]
            if fol in MELOTHESIA:
                for t in rec["tokens"]:
                    if t["addr"].startswith("6."):
                        addr_signs[t["addr"]].add(fol)

    print("=== MELOTHESIC MAPPING OF R1=6 NODES TO THE ZODIAC SIGNS ===")
    updated = 0
    for addr in sorted(addr_signs.keys()):
        signs = sorted(addr_signs[addr])
        if 1 <= len(signs) <= 3 and addr in lexicon:
            e = lexicon[addr]
            top_w = e["eva_forms"][0]["form"] if e["eva_forms"] else "?"
            mel_str = "; ".join(MELOTHESIA[s] for s in signs)
            print(f"  {addr:7s} ({top_w:8s}) | Total:{e['total_occurrences']:2d}x | {e['gloss_tag']:15s} => {mel_str}")
            if "Melothesia:" not in e["description"]:
                e["description"] += f" | Melothesia: {mel_str}"
                e["melothesia_signs"] = [MELOTHESIA[s] for s in signs]
                updated += 1

    lex_path.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nUpdated {updated} R1=6 entries with precise zodiacal locations")

if __name__ == "__main__":
    main()
