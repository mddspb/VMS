import math
import random
import re
import sys
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

LATIN_FREQ = {
    'E': 0.115, 'I': 0.105, 'A': 0.088, 'U': 0.082, 'T': 0.080, 'S': 0.075,
    'R': 0.065, 'N': 0.062, 'O': 0.055, 'M': 0.052, 'C': 0.042, 'L': 0.036,
    'P': 0.030, 'D': 0.028, 'B': 0.016, 'Q': 0.015, 'G': 0.014, 'F': 0.012,
    'H': 0.008, 'X': 0.004, 'Z': 0.001, 'K': 0.001
}
ALPHABET = sorted(LATIN_FREQ.keys())

TOP_LATIN_BIGRAMS = {
    'QU': 3.2, 'ET': 2.6, 'IN': 2.5, 'ER': 2.4, 'ES': 2.3, 'IS': 2.3,
    'AT': 2.2, 'EN': 2.2, 'TI': 2.2, 'US': 2.2, 'UM': 2.2, 'OR': 2.1,
    'AR': 2.0, 'RE': 2.0, 'NT': 2.0, 'TE': 2.0, 'IT': 1.9, 'AL': 1.9,
    'AN': 1.9, 'ON': 1.9, 'TA': 1.8, 'RA': 1.8, 'DE': 1.8, 'AD': 1.8,
    'CO': 1.7, 'SE': 1.7, 'NE': 1.7, 'AM': 1.7, 'EM': 1.7,
    'UA': 2.0, 'UI': 1.9, 'UE': 1.9, 'IA': 1.6, 'IO': 1.6, 'IU': 1.6,
    'RI': 1.7, 'RO': 1.7, 'LA': 1.6, 'LI': 1.6, 'LE': 1.6, 'LU': 1.5,
    'CA': 1.6, 'CU': 1.6, 'BA': 1.5
}

FORBIDDEN_BIGRAMS = {
    'QQ', 'QX', 'QZ', 'QJ', 'QK', 'BQ', 'FQ', 'GQ', 'HQ', 'KQ', 'PQ', 'VQ', 'XQ', 'ZQ',
    'XX', 'ZZ', 'KK', 'HH', 'WW', 'BX', 'CX', 'DX', 'FX', 'GX', 'HX', 'PX', 'TX', 'VX',
    'KZ', 'TZ', 'PZ', 'FZ', 'GZ', 'HZ'
}


def build_bigram_matrix():
    mat = {}
    for a in ALPHABET:
        for b in ALPHABET:
            bg = a + b
            if bg in FORBIDDEN_BIGRAMS:
                mat[bg] = -4.5
            elif bg in TOP_LATIN_BIGRAMS:
                mat[bg] = TOP_LATIN_BIGRAMS[bg]
            else:
                mat[bg] = math.log(LATIN_FREQ[a] * LATIN_FREQ[b] + 1e-6) + 5.5
    return mat


BIGRAM_SCORE = build_bigram_matrix()


def compute_ic(seq):
    n = len(seq)
    if n < 2:
        return 0.0
    cnt = Counter(seq)
    return sum(c * (c - 1) for c in cnt.values()) / (n * (n - 1))


def extract_lines_raw_codes(corpus_path: Path, target_section: str = "basins"):
    """Извлекает строки секции в виде списка строк, где каждое слово — сырой кортеж (r1, r2, r3, r4)."""
    codec = RosetteVolvelleCodec(use_rosette_graph=False)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    lines_data = []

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
            sec = "basins" if 75 <= f_num <= 84 else ("zodiac" if 67 <= f_num <= 73 else "other")
            if target_section != "all" and sec != target_section:
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            line_codes = []
            for idx, w in enumerate(words):
                try:
                    dec = codec.decode_word(w, is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if not dec.get("is_control") and dec["code"]:
                    r1, r2, r3, r4 = map(int, dec["code"].split("."))
                    line_codes.append((r1, r2, r3, r4))
            if line_codes:
                lines_data.append(line_codes)

    return lines_data


def apply_stepping_mode(lines_data: list, mode: str) -> list:
    """Применяет выбранный закон поворота вольвеллы и возвращает плоский поток токенов."""
    stream = []
    for line in lines_data:
        prev_r1, prev_r4 = 0, 0
        for idx_in_line, (r1, r2, r3, r4) in enumerate(line):
            if mode == "line_cycle":
                st = idx_in_line % 4
            elif mode == "autokey_r4":
                st = 0 if idx_in_line == 0 else (prev_r4 % 4)
            elif mode == "autokey_r1":
                st = 0 if idx_in_line == 0 else (prev_r1 % 4)
            else:
                st = 0

            eff_r1 = (r1 + st) % 8
            eff_r4 = (r4 + st) % 8
            stream.extend([f"R1_{eff_r1}", f"R2_{r2}", f"R3_{r3}", f"R4_{eff_r4}"])
            prev_r1, prev_r4 = r1, r4
    return stream


def score_stream_latin(flat_stream: list, steps: int = 20000, seed: int = 42):
    random.seed(seed)
    vocab = sorted(set(flat_stream))
    idx_map = {tok: i for i, tok in enumerate(vocab)}
    n_tok = len(vocab)

    pool = []
    for ch, freq in LATIN_FREQ.items():
        pool.extend([ch] * max(1, round(freq * n_tok)))
    while len(pool) < n_tok:
        pool.append('E')
    pool = pool[:n_tok]
    random.shuffle(pool)
    key = list(pool)

    num_stream = [idx_map[t] for t in flat_stream]
    pair_counts = Counter(zip(num_stream[:-1], num_stream[1:]))

    def eval_key(k):
        return sum(cnt * BIGRAM_SCORE[k[u] + k[v]] for (u, v), cnt in pair_counts.items())

    cur_score = eval_key(key)
    best_key = list(key)
    best_score = cur_score

    for step in range(steps):
        temp = max(0.05, 2.0 * (1.0 - step / steps))
        i, j = random.sample(range(n_tok), 2)
        if key[i] == key[j]:
            continue
        key[i], key[j] = key[j], key[i]
        new_score = eval_key(key)
        delta = new_score - cur_score
        if delta > 0 or random.random() < math.exp(delta / temp):
            cur_score = new_score
            if new_score > best_score:
                best_score = new_score
                best_key = list(key)
        else:
            key[i], key[j] = key[j], key[i]

    decoded = [best_key[x] for x in num_stream]
    return "".join(decoded), best_score / max(1, len(num_stream)), compute_ic(decoded)


if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    lines = extract_lines_raw_codes(c_path, target_section="basins")
    total_w = sum(len(l) for l in lines)
    print(f"Загружено строк в секции бассейнов (f75-f84): {len(lines)}, слов: {total_w}\n")

    modes = [
        ("MODE A: Строчный цикл (idx_in_line % 4)", "line_cycle"),
        ("MODE B: Автоключ по выходу (prev_r4 % 4)", "autokey_r4"),
        ("MODE C: Автоключ по входу (prev_r1 % 4)", "autokey_r1"),
    ]

    for title, m_code in modes:
        real_stream = apply_stepping_mode(lines, m_code)
        r_txt, r_bg, r_ic = score_stream_latin(real_stream, steps=20000, seed=42)

        # Контроль: перемешиваем слова внутри каждой строки
        shuf_lines = []
        rng = random.Random(123)
        for l in lines:
            lc = list(l)
            rng.shuffle(lc)
            shuf_lines.append(lc)
        ctrl_stream = apply_stepping_mode(shuf_lines, m_code)
        _, c_bg, c_ic = score_stream_latin(ctrl_stream, steps=20000, seed=42)

        diff = r_bg - c_bg
        print(f"=== {title} ===")
        print(f"  [РЕАЛЬНЫЙ ПОТОК]     балл биграмм = {r_bg:.4f} | IC = {r_ic:.5f}")
        print(f"  [ПЕРЕМЕШАНЫ В СТРОКЕ] балл биграмм = {c_bg:.4f} | IC = {c_ic:.5f} | Разница (Real - Ctrl) = {diff:+.4f}")
        print(f"  Образец: {' '.join(r_txt[i:i+4] for i in range(0, 120, 4))}\n")
