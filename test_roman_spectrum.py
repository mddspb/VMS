import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def analyze_label_lexicon(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    zodiac_12 = defaultdict(list)   # f70v - f73v (12 знаков Зодиака!)
    astro_dials = defaultdict(list) # f67r - f69v (круги звёзд и лучей)
    basins_all = defaultdict(list)  # f75r - f84v (девушки-клапаны)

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
            if not (67 <= f_num <= 84):
                continue
            if not any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L")):
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if not words:
                continue

            if 70 <= f_num <= 73:
                zodiac_12[folio].append((locus, words))
            elif 67 <= f_num <= 69:
                astro_dials[folio].append((locus, words))
            elif 75 <= f_num <= 84:
                basins_all[folio].append((locus, words))

    print("=== 1. ЧТО НА САМОМ ДЕЛЕ ЗАПИСАНО В 12 ЗНАКАХ ЗОДИАКА (f70v - f73v) ===")
    z12_words = Counter()
    z12_codes = Counter()
    for folio in sorted(zodiac_12.keys()):
        items = zodiac_12[folio]
        flat = [" ".join(w) for _, w in items]
        print(f"  {folio:6s} ({len(items):2d} меток): {', '.join(flat)}")
        for _, words in items:
            for w in words:
                z12_words[w] += 1
                codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=True, is_line_end=True)
                    if dec.get("code"):
                        z12_codes[dec["code"]] += 1
                except ValueError:
                    pass

    print("\n=== 2. СРАВНЕНИЕ МНОГОСЛОВНЫХ ЯРЛЫКОВ (ПРЕФИКС + ЧИСЛО?) В БАССЕЙНАХ И ЗОДИАКЕ ===")
    multi_word_labels = []
    for sec, src in (("ZODIAC_12", zodiac_12), ("ASTRO", astro_dials), ("BASINS", basins_all)):
        for folio, items in sorted(src.items()):
            for locus, words in items:
                if len(words) >= 2:
                    multi_word_labels.append((sec, folio, locus, words))

    print(f"Всего многословных ярлыков (2+ слова): {len(multi_word_labels)}")
    first_words = Counter(w[0] for _, _, _, w in multi_word_labels)
    second_words = Counter(w[1] for _, _, _, w in multi_word_labels)
    print(f"  Топ-10 первых слов (кандидаты в ПРЕФИКС): {first_words.most_common(10)}")
    print(f"  Топ-10 вторых слов (кандидаты в ЧИСЛО):   {second_words.most_common(10)}")
    print("\n  Примеры многословных подписей:")
    for sec, f, loc, w in multi_word_labels[:25]:
        print(f"    [{sec:9s}] {f:6s}.{loc:8s} -> {' | '.join(w)}")

    print("\n=== 3. РЕЕСТР ВСЕХ ПОДПИСЕЙ ДЕВУШЕК-КЛАПАНОВ ПО ЛИСТАМ БАССЕЙНОВ (f75v - f84r) ===")
    for folio in sorted(basins_all.keys()):
        items = basins_all[folio]
        if len(items) < 4:
            continue
        formatted = []
        for loc, words in items:
            w_str = " ".join(words)
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(words[0], is_new_entry=True, is_line_end=True)
                c_str = dec["code"] if dec.get("code") else "?"
            except ValueError:
                c_str = "?"
            formatted.append(f"{w_str}[{c_str}]")
        print(f"  {folio:6s} ({len(items):2d}): {', '.join(formatted)}")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    analyze_label_lexicon(Path(arg_path))
