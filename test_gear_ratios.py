import re
import sys
import math
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

LATIN_27 = [
    "A", "B", "C", "D", "E", "F", "G", "H", "I",
    "K", "L", "M", "N", "O", "P", "Q", "R", "S",
    "T", "V", "X", "Y", "Z", "&", "9", "4", "3"
]

LATIN_27_FREQ = {
    "E": 11.2, "I": 10.5, "A": 8.4, "T": 7.8, "S": 7.4, "N": 6.6,
    "O": 6.4,  "R": 6.2,  "V": 6.0, "L": 4.2, "C": 4.0, "M": 3.8,
    "D": 3.2,  "P": 2.8,  "G": 1.6, "B": 1.5, "Q": 1.4, "F": 1.1,
    "H": 0.9,  "X": 0.5,  "K": 0.2, "Y": 0.1, "Z": 0.1,
    "&": 1.2,  "9": 1.0,  "4": 0.9,  "3": 1.0
}

# Частые латинские биграммы и триграммы (для оценки осмысленности декодированного текста)
LATIN_BIGRAMS = {
    "ET", "IN", "ER", "ES", "RE", "ON", "AT", "EN", "TI", "TE",
    "OR", "AL", "AR", "IS", "VS", "VM", "DE", "AD", "QV", "SE",
    "NT", "IT", "TA", "RA", "LA", "RO", "CO", "NE", "RI", "DI"
}

def cosine_sim(v1, v2):
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(b * b for b in v2))
    return dot / (n1 * n2) if n1 and n2 else 0.0

def test_all_gear_ratios(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    tooth_counts = Counter()
    all_lines_teeth = []
    total_words = 0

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

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            line_t = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                nid = dec.get("node_id")
                if nid is not None:
                    t = nid % 27
                    tooth_counts[t] += 1
                    total_words += 1
                    line_t.append(t)

            if len(line_t) >= 3:
                all_lines_teeth.append((folio, locus, line_t))

    obs_vec = [tooth_counts[t] * 100.0 / total_words for t in range(27)]

    # Все 18 передаточных чисел k, взаимно простых с 27
    valid_k = [k for k in range(1, 27) if math.gcd(k, 27) == 1]
    results = []

    # Берем первые 400 строк корпуса для быстрой оценки биграмм
    eval_lines = [lt for _, _, lt in all_lines_teeth[:400]]

    for k in valid_k:
        for shift in range(27):
            # Отображение: ЗУБ t -> LATIN_27[(t * k + shift) % 27]
            perm_lets = [LATIN_27[(t * k + shift) % 27] for t in range(27)]
            perm_freq = [LATIN_27_FREQ[ch] for ch in perm_lets]
            freq_sim = cosine_sim(obs_vec, perm_freq)

            # Считаем долю валидных латинских биграмм в декодированном потоке
            bg_hits = 0
            bg_total = 0
            for lt in eval_lines:
                s = "".join(perm_lets[t] for t in lt)
                for i in range(len(s) - 1):
                    bg_total += 1
                    if s[i:i+2] in LATIN_BIGRAMS:
                        bg_hits += 1
            bg_rate = (bg_hits * 100.0 / bg_total) if bg_total else 0.0

            # Комбинированный индекс (частоты + доля латинских биграмм)
            combo = freq_sim * 0.6 + (bg_rate / 35.0) * 0.4
            results.append((combo, freq_sim, bg_rate, k, shift, perm_lets))

    results.sort(reverse=True)

    print("=== ТОП-5 ЗАЦЕПЛЕНИЙ ШЕСТЕРНИ (ИЗ 486 ВАРИАНТОВ k * t + shift mod 27) ===")
    for rank, (combo, f_sim, bg_rate, k, shift, lets) in enumerate(results[:5], 1):
        print(f"\nТОП-{rank} | Шаг k = {k:02d} | Сдвиг = {shift:02d} | Сходство частот: {f_sim:.4f} | Латин. биграммы: {bg_rate:.2f}%")
        print("  Шкала: " + " ".join(f"{t:02d}:{lets[t]}" for t in range(27)))
        # Показываем первые 5 строк f1r в этом зацеплении
        for folio, locus, lt in all_lines_teeth[:5]:
            decoded = "".join(lets[t] for t in lt)
            print(f"    {folio:6s} [{locus:7s}]: {decoded}")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    test_all_gear_ratios(Path(arg_path))

