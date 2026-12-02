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

STOPPER_NAME_TO_IDX = {
    'N_male_V': 0,
    'W_female_45': 1,
    'S_female_V': 2,
    'E_male_ball': 3,
}


def encode_with_radial_spokes(lines_words: list, use_graph: bool = True, radial_mode: bool = True) -> list:
    """
    Прогоняет список строк слов через обновлённый RosetteVolvelleCodec.
    При radial_mode=True использует радиальные спицы розеток:
      - Входная спица: SPOKE_IN_{r2}_{eff_r1}
      - Выходная спица: SPOKE_OUT_{r2}_{r3}_{eff_r4}
    """
    codec = RosetteVolvelleCodec(use_rosette_graph=use_graph)
    stream = []
    for words, is_para in lines_words:
        last_idx = len(words) - 1
        word_idx = 0
        for idx, tok in enumerate(words):
            is_new = is_para and (word_idx == 0)
            g_st, _ = codec.detect_gallows_command(tok)
            is_long = (word_idx == 0) and (g_st is not None)
            try:
                dec = codec.decode_word(
                    tok,
                    is_new_entry=is_new,
                    is_long_gallows=is_long,
                    is_line_end=(idx == last_idx),
                )
            except ValueError:
                continue

            if dec.get('is_control') or not dec.get('code'):
                continue

            word_idx += 1
            r1, r2, r3, r4 = map(int, dec['code'].split('.'))
            st = STOPPER_NAME_TO_IDX.get(dec['stopper'], 0)
            eff_r1 = (r1 + st) % 8
            eff_r4 = (r4 + st) % 8

            if radial_mode:
                stream.append(f"SIN_{r2}_{eff_r1}")
                stream.append(f"SOUT_{r2}_{r3}_{eff_r4}")
            else:
                stream.extend([f"R1_{eff_r1}", f"R2_{r2}", f"R3_{r3}", f"R4_{eff_r4}"])
    return stream


def load_section_lines(corpus_path: Path, target_section: str = "basins") -> list:
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    lines = []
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

            is_para = (",@P" in locus) or ("<%>" in raw)
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if words:
                lines.append((words, is_para))
    return lines


def simulated_annealing_latin(flat_stream: list, steps: int = 35000, seed: int = 42):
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

    decoded = "".join(best_key[x] for x in num_stream)
    return decoded, best_score / max(1, len(num_stream)), {vocab[i]: best_key[i] for i in range(n_tok)}


def score_with_fixed_key(flat_stream: list, key_map: dict) -> float:
    chars = [key_map.get(tok, 'E') for tok in flat_stream]
    if len(chars) < 2:
        return 0.0
    total = sum(BIGRAM_SCORE[chars[i] + chars[i + 1]] for i in range(len(chars) - 1))
    return total / len(chars)


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    c_path = Path(arg_path)
    basins_lines = load_section_lines(c_path, target_section="basins")
    zodiac_lines = load_section_lines(c_path, target_section="zodiac")
    print(f"[SA TEST — КОДЕК + РАДИАЛЬНЫЕ СПИЦЫ] Строк в бассейнах: {len(basins_lines)}, в зодиаке: {len(zodiac_lines)}\n")

    real_stream = encode_with_radial_spokes(basins_lines, use_graph=True, radial_mode=True)
    r_txt, r_score, trained_key = simulated_annealing_latin(real_stream, steps=35000, seed=42)
    print(f"  [1. РЕАЛЬНЫЙ ПОТОК (радиальные спицы)] балл биграмм = {r_score:.4f} (уникальных спиц: {len(trained_key)})")
    print(f"      Образец (по 2 буквы на слово): {' '.join(r_txt[i:i+2] for i in range(0, 90, 2))}\n")

    # 15 случайных перестановок слов внутри строк через тот же радиальный кодек
    ctrl_scores = []
    for s in range(15):
        rng = random.Random(300 + s)
        shuf_lines = []
        for words, is_para in basins_lines:
            wc = list(words)
            rng.shuffle(wc)
            shuf_lines.append((wc, is_para))
        c_stream = encode_with_radial_spokes(shuf_lines, use_graph=True, radial_mode=True)
        _, c_score, _ = simulated_annealing_latin(c_stream, steps=20000, seed=42)
        ctrl_scores.append(c_score)

    mean_c = sum(ctrl_scores) / len(ctrl_scores)
    std_c = (sum((x - mean_c) ** 2 for x in ctrl_scores) / len(ctrl_scores)) ** 0.5
    z_score = (r_score - mean_c) / max(1e-6, std_c)
    p_val = sum(1 for x in ctrl_scores if x >= r_score) / len(ctrl_scores)
    print(f"  [2. КОНТРОЛЬ МОНТЕ-КАРЛО (15 прогонов)] среднее = {mean_c:.4f} ± {std_c:.4f} | Z-score = {z_score:+.2f} | p-value = {p_val:.3f}\n")

    # 3. Кросс-секционный тест: ключ радиальных спиц с Бассейнов -> Зодиак
    z_real_stream = encode_with_radial_spokes(zodiac_lines, use_graph=True, radial_mode=True)
    z_real_score = score_with_fixed_key(z_real_stream, trained_key)

    rng = random.Random(777)
    z_shuf_lines = []
    for words, is_para in zodiac_lines:
        wc = list(words)
        rng.shuffle(wc)
        z_shuf_lines.append((wc, is_para))
    z_shuf_stream = encode_with_radial_spokes(z_shuf_lines, use_graph=True, radial_mode=True)
    z_shuf_score = score_with_fixed_key(z_shuf_stream, trained_key)

    print(f"  [3. КРОСС-СЕКЦИОННЫЙ ТЕСТ (ключ с Бассейнов -> Зодиак)]")
    print(f"      Реальный Зодиак:     {z_real_score:.4f}")
    print(f"      Перемешанный Зодиак: {z_shuf_score:.4f} | Разница = {z_real_score - z_shuf_score:+.4f}")
