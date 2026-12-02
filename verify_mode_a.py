import random
from pathlib import Path
import sys
from test_volvelle_stepping import (
    extract_lines_raw_codes,
    apply_stepping_mode,
    score_stream_latin,
    BIGRAM_SCORE,
    LATIN_FREQ,
)
from collections import Counter


def get_best_key(flat_stream: list, steps: int = 25000, seed: int = 42):
    import math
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

    return {vocab[i]: best_key[i] for i in range(n_tok)}


def apply_key_to_stream(stream: list, key_map: dict):
    chars = [key_map.get(tok, 'E') for tok in stream]
    if len(chars) < 2:
        return "", 0.0
    score = sum(BIGRAM_SCORE[chars[i] + chars[i + 1]] for i in range(len(chars) - 1))
    return "".join(chars), score / len(chars)


if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    basins_lines = extract_lines_raw_codes(c_path, target_section="basins")
    zodiac_lines = extract_lines_raw_codes(c_path, target_section="zodiac")

    # 1. Реальный поток MODE A (idx_in_line % 4)
    real_basins = apply_stepping_mode(basins_lines, "line_cycle")
    _, real_bg, _ = score_stream_latin(real_basins, steps=20000, seed=42)
    print(f"[1. МОНТЕ-КАРЛО ТЕСТ] Реальный балл MODE A на бассейнах: {real_bg:.4f}")

    # 2. 20 случайных перестановок слов внутри строк
    ctrl_scores = []
    for s in range(20):
        rng = random.Random(100 + s)
        shuf_lines = []
        for l in basins_lines:
            lc = list(l)
            rng.shuffle(lc)
            shuf_lines.append(lc)
        c_stream = apply_stepping_mode(shuf_lines, "line_cycle")
        _, c_bg, _ = score_stream_latin(c_stream, steps=15000, seed=42)
        ctrl_scores.append(c_bg)

    mean_c = sum(ctrl_scores) / len(ctrl_scores)
    std_c = (sum((x - mean_c) ** 2 for x in ctrl_scores) / len(ctrl_scores)) ** 0.5
    z_score = (real_bg - mean_c) / max(1e-6, std_c)
    p_val = sum(1 for x in ctrl_scores if x >= real_bg) / len(ctrl_scores)
    print(f"   Контроль (20 прогонов): среднее = {mean_c:.4f} ± {std_c:.4f} | Z-score = {z_score:+.2f} | p-value = {p_val:.3f}")

    # 3. Кросс-секционный перенос ключа: обучаем на Бассейнах -> проверяем на Зодиаке
    trained_key = get_best_key(real_basins, steps=25000, seed=42)
    real_zodiac = apply_stepping_mode(zodiac_lines, "line_cycle")
    z_txt, z_real_score = apply_key_to_stream(real_zodiac, trained_key)

    # Перемешанный Зодиак под тем же обученным ключом
    rng = random.Random(999)
    shuf_zodiac_lines = []
    for l in zodiac_lines:
        lc = list(l)
        rng.shuffle(lc)
        shuf_zodiac_lines.append(lc)
    _, z_shuf_score = apply_key_to_stream(apply_stepping_mode(shuf_zodiac_lines, "line_cycle"), trained_key)

    print(f"\n[2. КРОСС-СЕКЦИОННЫЙ ТЕСТ (ключ с Бассейнов -> Зодиак)]")
    print(f"   Реальный Зодиак (чужой ключ):     {z_real_score:.4f}")
    print(f"   Перемешанный Зодиак (чужой ключ): {z_shuf_score:.4f} | Разница = {z_real_score - z_shuf_score:+.4f}")
    print(f"   Образец Зодиака: {' '.join(z_txt[i:i+4] for i in range(0, 120, 4))}")
