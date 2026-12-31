"""Build the botanical 'pharmacy set' from the nomenclator lexicon.

This supports the localization/typological-profile work: instead of an external
herbal, it reads which plants actually surface in the decoded corpus via the
nomenclator (docs/voynich_nomenclator_lexicon.json, sector R1 = 7).

Zodiac-sign statistics are kept in docs/SECTOR_R6_ZODIAC_PATHOLOGIES.md; the
output here is a plant-frequency summary used to fill docs/localization_hypothesis.md.
"""
import json
from collections import Counter
from pathlib import Path

LEX = Path("docs/voynich_nomenclator_lexicon.json")


def main() -> None:
    lexicon = json.loads(LEX.read_text(encoding="utf-8"))

    # ---------------- Botany (R1 = 7) ----------------
    medieval = Counter()      # medieval_latin -> summed tokens
    medieval_addrs = Counter()  # medieval_latin -> distinct addresses
    linnaean = Counter()      # Linnaean binomial -> summed tokens
    anchored = 0
    structural = 0
    for addr, e in lexicon.items():
        bm = e.get("botanical_medieval")
        if not bm:
            continue
        if e.get("confidence") == "ANCHORED":
            anchored += 1
        else:
            structural += 1
        occ = e.get("total_occurrences", 0)
        names = set()
        for item in bm:
            ml = (item or {}).get("medieval_latin")
            if ml:
                names.add(ml)
        for ml in names:
            medieval_addrs[ml] += 1
            medieval[ml] += occ
        for cand in e.get("botanical_candidates", []):
            # e.g. "f54r: Cabbage Thistle (Cirsium oleraceum)"
            if "(" in cand:
                binom = cand.split("(", 1)[1].split(")", 1)[0]
                linnaean[binom] += occ

    print("=== BOTANY (R1=7) ===")
    print(f"nodes with botanical_medieval: {anchored + structural}  (ANCHORED={anchored}, STRUCTURAL={structural})")
    print(f"distinct medieval-latin names: {len(medieval)}")
    print("\nTop medieval plant names by summed tokens:")
    for name, occ in medieval.most_common(45):
        print(f"  {occ:4d}  ({medieval_addrs[name]:2d} addr)  {name}")
    print("\nTop Linnaean binomials by summed tokens:")
    for name, occ in linnaean.most_common(30):
        print(f"  {occ:4d}  {name}")

    # NOTE: zodiac-sign statistics are consolidated in
    # docs/SECTOR_R6_ZODIAC_PATHOLOGIES.md (tokens per sign), not in the lexicon
    # `description` field, so they are intentionally not recomputed here.
    # Melothesia (sign -> body part) lives in map_zodiac_melothesia.py.


if __name__ == "__main__":
    main()
