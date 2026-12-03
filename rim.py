import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

ROMAN_1_30 = [
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
    "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX", "XXX"
]

def test_roman_numerals(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    tooth_freq_lz = Counter()
    tooth_freq_basin = Counter()
    adjacent_repeats = Counter()      # какие зубья повторяются подряд (как II, III, XX)
    multiword_nymphs = []             # нимфы с 2+ словами (многобуквенные римские числа)
    all_rings = defaultdict(list)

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
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            if 70 <= f_num <= 73 and "Lz" in locus:
                line_teeth = []
                for w in words:
                    codec.reset_full(stopper_idx=0, to_center=True)
                    try:
                        dec = codec.decode_word(w, is_new_entry=False, is_line_end=True)
                    except ValueError:
                        continue
                    if dec.get("node_id") is not None:
                        t = dec["node_id"] % 27
                        tooth_freq_lz[t] += 1
                        line_teeth.append((w, t, dec["node_id"]))
                if line_teeth:
                    all_rings[folio].append((locus, line_teeth))
                    if len(line_teeth) >= 2:
                        multiword_nymphs.append((folio, locus, len(all_rings[folio]), line_teeth))

            elif 75 <= f_num <= 84:
                if any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ".Lc", ",@L", ",+L", ",=L", ",*L")):
                    for w in words:
                        codec.reset_full(stopper_idx=0, to_center=True)
                        try:
                            dec = codec.decode_word(w, is_new_entry=False, is_line_end=True)
                        except ValueError:
                            continue
                        if dec.get("node_id") is not None:
                            tooth_freq_basin[dec["node_id"] % 27] += 1

    # Считаем повторы зубьев подряд вдоль круга
    for folio, lines in all_rings.items():
        flat_teeth = [t for _, lt in lines for _, t, _ in lt]
        for i in range(len(flat_teeth) - 1):
            if flat_teeth[i] == flat_teeth[i + 1]:
                adjacent_repeats[flat_teeth[i]] += 1

    print("=== 1. РЕЙТИНГ 27 ЗУБЬЕВ ДЛЯ РИМСКОЙ НУМЕРАЦИИ (I, X, V, L, C) ===")
    print("ЗУБ | Зодиак(Lz) | Бассейны | Повторы подряд (II/XX) | Кандидат римской цифры")
    print("-" * 78)
    for tooth, cnt in tooth_freq_lz.most_common():
        b_cnt = tooth_freq_basin[tooth]
        rep = adjacent_repeats[tooth]
        role = ""
        if rep >= 2 and cnt >= 20:
            role = "КЛЮЧЕВОЙ: I или X (частый + удваивается!)"
        elif cnt >= 18 and rep == 0:
            role = "КАНДИДАТ: V или L (частый, но НЕ удваивается!)"
        elif rep >= 1:
            role = "Повторяемый (I / X / C)"
        print(f" {tooth:02d} | {cnt:10d} | {b_cnt:8d} | {rep:22d} | {role}")

    print("\n=== 2. МНОГОСЛОВНЫЕ ПОДПИСИ НИМФ (СОСТАВНЫЕ РИМСКИЕ ЧИСЛА ТИПА XII, XIV, XX) ===")
    for folio, locus, pos_idx, lt in multiword_nymphs:
        roman_guess = ROMAN_1_30[pos_idx - 1] if 1 <= pos_idx <= 30 else "?"
        words_str = " + ".join(f"{w}(ЗУБ {t:02d})" for w, t, _ in lt)
        print(f"  {folio:6s} [{locus:8s}] Поз #{pos_idx:02d} (ожид. {roman_guess:6s}) -> {words_str}")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    test_roman_numerals(Path(arg_path))

