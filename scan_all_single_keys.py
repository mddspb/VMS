import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

def get_section(f_num: int) -> str:
    if f_num <= 57:
        return "Herbal_A (f1-57)"
    if 58 <= f_num <= 66:
        return "Herbal_B (f58-66)"
    if 67 <= f_num <= 73:
        return "Astro_Zodiac (f67-73)"
    if 75 <= f_num <= 84:
        return "Basins (f75-84)"
    if 85 <= f_num <= 86:
        return "Rosettes (f85-86)"
    if 87 <= f_num <= 102:
        return "Pharma (f87-102)"
    return "Recipes (f103-116)"

def scan_entire_manuscript(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    margin_labels = defaultdict(list)       # Все *L0 / @L0 по листам
    single_chars_global = Counter()         # Все одиночные символы по всей книге
    single_chars_by_sec = defaultdict(Counter)
    single_in_labels = Counter()            # Одиночные символы именно в метках (L)
    single_in_text = Counter()              # Одиночные символы в обычном тексте (P)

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
            sec = get_section(f_num)

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if not words:
                continue

            if "L0" in locus:
                margin_labels[folio].append((locus, words))

            for w in words:
                if len(w) == 1:
                    single_chars_global[w] += 1
                    single_chars_by_sec[sec][w] += 1
                    if "L" in locus:
                        single_in_labels[w] += 1
                    else:
                        single_in_text[w] += 1

    print("=== 1. ВСЕ ЛИСТЫ С МАРГИНАЛЬНЫМИ КЛЮЧАМИ (*L0 / @L0) ПО ВСЕЙ РУКОПИСИ (f1r - f116v) ===")
    for folio in sorted(margin_labels.keys(), key=lambda x: (int(re.search(r"\d+", x).group()), x)):
        items = margin_labels[folio]
        seq = [" ".join(w) for _, w in items]
        print(f"  {folio:6s} ({len(seq):2d} шт.): {' -> '.join(seq)}")

    print("\n=== 2. СВОДНАЯ ТАБЛИЦА ВСЕХ ОДИНОЧНЫХ СИМВОЛОВ ВО ВСЕЙ РУКОПИСИ (f1r - f116v) ===")
    print(f"{'Символ':6s} | {'Всего':6s} | {'В метках(L)':11s} | {'В тексте(P)':11s} | {'Код машины':10s} | Разделы")
    print("-" * 85)
    for ch, cnt in single_chars_global.most_common():
        codec.reset_full(stopper_idx=0, to_center=True)
        try:
            dec = codec.decode_word(ch, is_new_entry=True, is_line_end=True)
            code = dec.get("code") or "?"
        except ValueError:
            code = "?"
        secs = ", ".join(f"{s.split()[0]}:{c}" for s, c in single_chars_by_sec.items() if c[ch] > 0)
        print(
            f"  '{ch}'  | {cnt:6d} | {single_in_labels[ch]:11d} | {single_in_text[ch]:11d} | {code:10s} | {secs}"
        )

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    scan_entire_manuscript(Path(arg_path))
