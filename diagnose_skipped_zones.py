import re
import sys
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

def diagnose_skipped(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    unknown_zones = Counter()
    skipped_words = Counter()
    zone_examples = {}

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            _, _, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)

            for tok in words:
                try:
                    codec.decode_word(tok)
                except ValueError as err:
                    w = tok.lower()
                    skipped_words[w] += 1
                    zm = re.search(r"неизвестная зона '([^']*)'", str(err))
                    if zm:
                        z = zm.group(1)
                        unknown_zones[z] += 1
                        if z not in zone_examples:
                            zone_examples[z] = []
                        if len(zone_examples[z]) < 4 and w not in zone_examples[z]:
                            zone_examples[z].append(w)

    print(f"Всего пропущено слов: {sum(skipped_words.values())} (уникальных: {len(skipped_words)})")
    print("\n=== ТОП-30 НЕИЗВЕСТНЫХ СЕРЕДИН (RING_3_ZONE) В СЛОВАХ ===")
    for z, cnt in unknown_zones.most_common(30):
        print(f"  Зона '{z:12s}' : {cnt:4d}x | Примеры: {', '.join(zone_examples.get(z, []))}")

    print("\n=== ТОП-25 ПРОПУЩЕННЫХ СЛОВ ===")
    for w, cnt in skipped_words.most_common(25):
        print(f"  {w:16s} : {cnt:4d}x")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    diagnose_skipped(Path(arg_path))
