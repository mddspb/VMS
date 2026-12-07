import json
from collections import defaultdict
from pathlib import Path

MELOTHESIA = {
    "f70v2": "Aries (Голова / Глаза / Лихорадка)",
    "f70v1": "Pisces (Стопы / Флегма)",
    "f71r": "Taurus (Шея / Горло)",
    "f71v": "Gemini (Плечи / Руки / Лёгкие)",
    "f72r1": "Cancer (Грудь / Желудок)",
    "f72r2": "Leo (Сердце / Спина)",
    "f72r3": "Virgo (Живот / Кишечник)",
    "f72v3": "Libra (Поясница / Почки)",
    "f72v2": "Scorpio (Пах / Мочевой пузырь)",
    "f72v1": "Sagittarius (Бёдра / Печень)",
    "f73r": "Capricorn (Колени / Суставы)",
    "f73v": "Aquarius (Голени / Кровь)",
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

    print("=== МЕЛОТЕЗИЧЕСКАЯ ПРИВЯЗКА УЗЛОВ СЕКТОРА R1=6 К ЗНАКАМ ЗОДИАКА ===")
    updated = 0
    for addr in sorted(addr_signs.keys()):
        signs = sorted(addr_signs[addr])
        if 1 <= len(signs) <= 3 and addr in lexicon:
            e = lexicon[addr]
            top_w = e["eva_forms"][0]["form"] if e["eva_forms"] else "?"
            mel_str = "; ".join(MELOTHESIA[s] for s in signs)
            print(f"  {addr:7s} ({top_w:8s}) | Всего:{e['total_occurrences']:2d}x | {e['gloss_tag']:15s} => {mel_str}")
            if "Мелотезия:" not in e["description"]:
                e["description"] += f" | Мелотезия: {mel_str}"
                e["melothesia_signs"] = [MELOTHESIA[s] for s in signs]
                updated += 1

    lex_path.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nОбновлено статей сектора R1=6 с точной зодиакальной локализацией: {updated}")

if __name__ == "__main__":
    main()
