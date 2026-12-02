import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def extract_360_zodiac(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    zodiac_nymphs = defaultdict(list)  # f70v - f73v (@Lz)
    basins_nymphs = defaultdict(list)  # f75r - f84v (@Ln / @Lt)

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            f_num = int(re.search(r"\d+", folio).group())
            if "L" not in locus:
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if not words:
                continue

            if 70 <= f_num <= 73:
                zodiac_nymphs[folio].append((locus, words))
            elif 75 <= f_num <= 84:
                if "L0" not in locus:
                    basins_nymphs[folio].append((locus, words))

    print("=== 1. ПОЛНОЕ ЧИСЛО ГРАДУСОВ (@Lz) В 12 ЗНАКАХ ЗОДИАКА (f70v - f73v) ===")
    total_z = 0
    z_all_words = Counter()
    z_all_codes = Counter()
    for folio in sorted(zodiac_nymphs.keys()):
        items = zodiac_nymphs[folio]
        total_z += len(items)
        print(f"  {folio:6s}: {len(items):2d} градусов")
        for _, words in items:
            w0 = words[0]
            z_all_words[w0] += 1
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w0, is_new_entry=True, is_line_end=True)
                if dec.get("code"):
                    z_all_codes[dec["code"]] += 1
            except ValueError:
                pass

    print(f"\nИТОГО градусов в 12 знаках Зодиака: {total_z} (уникальных первых слов: {len(z_all_words)}, уникальных кодов: {len(z_all_codes)})")

    print("\n=== 2. ПЕРЕСЕЧЕНИЕ 330+ ГРАДУСОВ ЗОДИАКА (@Lz) С ДЕВУШКАМИ-КЛАПАНАМИ БАССЕЙНОВ (@Ln/@Lt) ===")
    b_words = Counter()
    b_codes = Counter()
    for folio, items in basins_nymphs.items():
        for _, words in items:
            w0 = words[0]
            b_words[w0] += 1
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w0, is_new_entry=True, is_line_end=True)
                if dec.get("code"):
                    b_codes[dec["code"]] += 1
            except ValueError:
                pass

    shared_exact_words = sorted(
        set(z_all_words.keys()) & set(b_words.keys()),
        key=lambda w: z_all_words[w] + b_words[w],
        reverse=True,
    )
    shared_exact_codes = sorted(
        set(z_all_codes.keys()) & set(b_codes.keys()),
        key=lambda c: z_all_codes[c] + b_codes[c],
        reverse=True,
    )

    print(f"Точных совпадений СЛОВ между нимфами Зодиака и девушками Бассейнов: {len(shared_exact_words)}")
    for w in shared_exact_words[:25]:
        print(f"  Слово '{w:12s}': Зодиак={z_all_words[w]:2d}x | Бассейны={b_words[w]:2d}x")

    print(f"\nТочных совпадений КОДОВ МАШИНЫ между нимфами Зодиака и девушками Бассейнов: {len(shared_exact_codes)}")
    for c in shared_exact_codes[:25]:
        print(f"  Код   '{c:8s}': Зодиак={z_all_codes[c]:2d}x | Бассейны={b_codes[c]:2d}x")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    extract_360_zodiac(Path(arg_path))
