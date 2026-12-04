import re
import sys
import math
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Классический средневековый 24-буквенный латинский алфавит XV века
LATIN_24 = [
    "A", "B", "C", "D", "E", "F", "G", "H",
    "I", "K", "L", "M", "N", "O", "P", "Q",
    "R", "S", "T", "V", "X", "Y", "Z", "&"
]

# Эталонные частоты (в %) средневековой латыни для 24 букв
LATIN_24_FREQ = {
    "E": 11.5, "I": 10.8, "A": 8.6, "T": 8.0, "S": 7.6, "N": 6.8,
    "O": 6.6,  "R": 6.4,  "V": 6.2, "L": 4.3, "C": 4.1, "M": 3.9,
    "D": 3.3,  "P": 2.9,  "G": 1.7, "B": 1.5, "Q": 1.4, "F": 1.1,
    "H": 0.9,  "X": 0.5,  "K": 0.2, "Y": 0.1, "Z": 0.1, "&": 1.5
}

LATIN_BIGRAMS = {
    "ET", "IN", "ER", "ES", "RE", "ON", "AT", "EN", "TI", "TE",
    "OR", "AL", "AR", "IS", "VS", "VM", "DE", "AD", "QV", "SE",
    "NT", "IT", "TA", "RA", "LA", "RO", "CO", "NE", "RI", "DI"
}

ROMAN_1_30 = {
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
    "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX", "XXX"
}

def cosine_sim(v1, v2):
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(b * b for b in v2))
    return dot / (n1 * n2) if n1 and n2 else 0.0

def parse_code(code_str: str):
    return [int(x) for x in code_str.split(".")]  # [r1(0..7), r2(0..8), r3(0..2), r4(0..7)]

def run_latin24_test(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    # Все чистые 24-позиционные комбинации колец (8 x 3 = 24 и циклический сдвиг mod 24)
    modes = {
        "A: r1*3 + r3 (8 секторов x 3 дуги)": lambda r: (r[0] * 3 + r[2]) % 24,
        "B: r4*3 + r3 (8 окончаний x 3 дуги)": lambda r: (r[3] * 3 + r[2]) % 24,
        "C: r3*8 + r4 (3 дуги x 8 окончаний)": lambda r: (r[2] * 8 + r[3]) % 24,
        "D: (r1*3 + r4) mod 24 (сдвиг 8x8 по кругу 24)": lambda r: (r[0] * 3 + r[3]) % 24,
    }

    counts = {m: Counter() for m in modes}
    lines_data = {m: [] for m in modes}
    zodiac_lz = {m: [] for m in modes}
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

            f_num = int(re.search(r"\d+", folio).group())
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            line_regs = []
            for idx, w in enumerate(words):
                if idx == 0 or (70 <= f_num <= 73 and "Lz" in locus):
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    regs = parse_code(dec["code"])
                    total_words += 1
                    line_regs.append((w, regs))
                    for m_name, fn in modes.items():
                        counts[m_name][fn(regs)] += 1

            if len(line_regs) >= 3:
                for m_name, fn in modes.items():
                    lines_data[m_name].append((folio, locus, [fn(r) for _, r in line_regs]))

            if 70 <= f_num <= 73 and "Lz" in locus and line_regs:
                for m_name, fn in modes.items():
                    zodiac_lz[m_name].append((folio, locus, [w for w, _ in line_regs], [fn(r) for _, r in line_regs]))

    valid_k = [k for k in range(1, 24) if math.gcd(k, 24) == 1]

    for m_name in modes:
        print(f"\n=======================================================================")
        print(f"РЕЖИМ {m_name}")
        print(f"=======================================================================")
        obs_vec = [counts[m_name][i] * 100.0 / total_words for i in range(24)]
        eval_lines = [seq for _, _, seq in lines_data[m_name][:500]]

        results = []
        for k in valid_k:
            for shift in range(24):
                lets = [LATIN_24[(i * k + shift) % 24] for i in range(24)]
                freqs = [LATIN_24_FREQ[ch] for ch in lets]
                f_sim = cosine_sim(obs_vec, freqs)

                bg_hits, bg_tot = 0, 0
                for seq in eval_lines:
                    s = "".join(lets[i] for i in seq)
                    for j in range(len(s) - 1):
                        bg_tot += 1
                        if s[j:j+2] in LATIN_BIGRAMS:
                            bg_hits += 1
                bg_rate = (bg_hits * 100.0 / bg_tot) if bg_tot else 0.0

                rom_hits = 0
                rom_samples = []
                for folio, locus, words, zseq in zodiac_lz[m_name]:
                    token = "".join(lets[i] for i in zseq)
                    if token in ROMAN_1_30:
                        rom_hits += 1
                        if len(rom_samples) < 8:
                            rom_samples.append(f"{folio}:{' '.join(words)}={token}")

                combo = f_sim * 0.45 + (bg_rate / 30.0) * 0.35 + (rom_hits / 150.0) * 0.20
                results.append((combo, f_sim, bg_rate, rom_hits, k, shift, lets, rom_samples))

        results.sort(reverse=True)
        for rank, (combo, f_sim, bg_rate, rom_hits, k, shift, lets, rom_samples) in enumerate(results[:2], 1):
            print(f"\nТОП-{rank} | Шаг k={k:02d} | Сдвиг={shift:02d} | Частоты: {f_sim:.4f} | Биграммы: {bg_rate:.2f}% | Римских Lz: {rom_hits}/287")
            print("  Шкала 00..23: " + " ".join(f"{i:02d}:{lets[i]}" for i in range(24)))
            if rom_samples:
                print("  Примеры римских Lz: " + ", ".join(rom_samples))
            for folio, locus, seq in lines_data[m_name][:4]:
                print(f"    {folio:6s} [{locus:7s}]: " + "".join(lets[i] for i in seq))

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_latin24_test(Path(arg_path))
