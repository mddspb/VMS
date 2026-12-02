import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def extract_360_zodiac(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    zodiac_nymphs = defaultdict(list) # f70v - f73v, все метки (@Ln, @Lz, @Lt и т.д.)
    basins_nymphs = defaultdict(list) # f75r - f84v, метки @Ln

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
            # В ZL3b-n метки обозначаются как @Ln, +Ln, =Ln, *Ln или .Ln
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
                basins_nymphs[folio].append((locus, words))

    print("=== 1. ПОЛНОЕ ЧИСЛО НИМФ/ГРАДУСОВ В 12 ЗНАКАХ ЗОДИАКА (f70v - f73v) ===")
    total_z = 0
    z_all_words = Counter()
    z_all_codes = Counter()
    for folio in sorted(zodiac_nymphs.keys()):
        items = zodiac_nymphs[folio]
        # Отделяем медальон знака (@Lz) от нимф-градусов (@Ln)
        nymph_items = [(loc, w) for loc, w in items if "Lz" not in loc]
        center_items = [(loc, w) for loc, w in items if "Lz" in loc]
        total_z += len(nymph_items)
        print(
            f"  {folio:6s}: {len(nymph_items):2d} градусов (@Ln) | центр (@Lz): "
            f"{', '.join(' '.join(w) for _, w in center_items)}"
        )
        for _, words in nymph_items:
            w0 = words[0]
            z_all_words[w0] += 1
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w0, is_new_entry=True, is_line_end=True)
                if dec.get("code"):
                    z_all_codes[dec["code"]] += 1
            except ValueError:
                pass

    print(f"\nИТОГО градусов (@Ln) в 12 знаках Зодиака: {total_z} (уникальных слов: {len(z_all_words)}, уникальных кодов: {len(z_all_codes)})")

    print("\n=== 2. ПРИМЕР ПОЛНОГО ЗНАКА ЗОДИАКА f72r3 (ВЕСЫ — 30 ГРАДУСОВ ПОДРЯД) ===")
    target = "f72r3" if "f72r3" in zodiac_nymphs else sorted(zodiac_nymphs.keys())[0]
    nymphs_f = [(loc, w) for loc, w in zodiac_nymphs[target] if "Lz" not in loc]
    for idx, (loc, words) in enumerate(nymphs_f, 1):
        w_str = " ".join(words)
        codec.reset_full(stopper_idx=0, to_center=True)
        try:
            dec = codec.decode_word(words[0], is_new_entry=True, is_line_end=True)
            c_str = f"{dec['code']:8s} -> VALVA_{dec['node_id']:03d}"
        except ValueError:
            c_str = "[не разобрано]"
        print(f"  Градус #{idx:2d} ({loc:8s}) | {w_str:16s} | {c_str}")

    print("\n=== 3. ПЕРЕСЕЧЕНИЕ 360 ГРАДУСОВ ЗОДИАКА (@Ln) С ДЕВУШКАМИ-КЛАПАНАМИ БАССЕЙНОВ (@Ln) ===")
    b_words = Counter()
    b_codes = Counter()
    for folio, items in basins_nymphs.items():
        for loc, words in items:
            if "L0" in loc:
                continue
            w0 = words[0]
            b_words[w0] += 1
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w0, is_new_entry=True, is_line_end=True)
                if dec.get("code"):
                    b_codes[dec["code"]] += 1
            except ValueError:
                pass

    shared_exact_words = sorted(set(z_all_words.keys()) & set(b_words.keys()), key=lambda w: z_all_words[w] + b_words[w], reverse=True)
    shared_exact_codes = sorted(set(z_all_codes.keys()) & set(b_codes.keys()), key=lambda c: z_all_codes[c] + b_codes[c], reverse=True)

    print(f"Точных совпадений СЛОВ между нимфами Зодиака и девушками Бассейнов: {len(shared_exact_words)}")
    for w in shared_exact_words[:20]:
        print(f"  Слово '{w:12s}': Зодиак={z_all_words[w]:2d}x | Бассейны={b_words[w]:2d}x")

    print(f"\nТочных совпадений КОДОВ МАШИНЫ между нимфами Зодиака и девушками Бассейнов: {len(shared_exact_codes)}")
    for c in shared_exact_codes[:20]:
        print(f"  Код   '{c:8s}': Зодиак={z_all_codes[c]:2d}x | Бассейны={b_codes[c]:2d}x")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    extract_360_zodiac(Path(arg_path))
