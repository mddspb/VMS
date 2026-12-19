import json
from pathlib import Path

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lexicon = json.loads((out_dir / "voynich_nomenclator_lexicon.json").read_text(encoding="utf-8"))
    jsonl_path = out_dir / "voynich_decoded_corpus.jsonl"

    targets = {"f78r": [], "f48r": []}
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec["folio"] in targets:
                targets[rec["folio"]].append(rec)

    for fol, label in [
        ("f78r", "БАЛЬНЕОЛОГИЯ (Купальни / Гидротерапия)"),
        ("f48r", "ТРАВНИК (Белена чёрная / Hyoscyamus niger)"),
    ]:
        print(f"\n================ СЛЕПОЙ ТЕСТ [{fol} — {label}] ================")
        for rec in targets[fol]:
            flags = []
            if rec["is_paragraph_start"]:
                flags.append("НАЧАЛО АБЗАЦА")
            if rec["has_end_of_thought"]:
                flags.append("КОНЕЦ МЫСЛИ <$>")
            f_str = f" [{' | '.join(flags)}]" if flags else ""
            print(f"\nСтрока {rec['locus']}{f_str}:")
            parts = []
            for t in rec["tokens"]:
                e = lexicon.get(t["addr"], {})
                hints = []
                if e.get("botanical_candidates"):
                    hints.append("Бот: " + e["botanical_candidates"][0].split(": ")[1].split(" (")[0])
                if e.get("melothesia_signs"):
                    hints.append("Зод: " + e["melothesia_signs"][0].split(" (")[0])
                if e.get("pharma_labels"):
                    hints.append("Банка: " + e["pharma_labels"][0].split(":")[1])
                h_str = f" ({'; '.join(hints)})" if hints else ""
                parts.append(f"{t['eva']} [{t['addr']} | {t['gloss']}{h_str}]")
            print("  " + "  ->  ".join(parts))

if __name__ == "__main__":
    main()

