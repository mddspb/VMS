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


def extract_4ring_stream(corpus_path: Path, target_section: str = "basins"):
    codec = RosetteVolvelleCodec(use_rosette_graph=False)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    word_quads = []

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

            is_para = (",@P" in locus) or ("<%>" in raw)
            has_end = "<$>" in raw
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            for idx, w in enumerate(words):
                low = w.lower()
                is_new = is_para and (idx == 0)
                starts_g = any(
                    low.startswith(g) or any(low.startswith(p + g) for p in ("o", "qo", "q", "d", "y"))
                    for g in ("k", "t", "p", "f", "cph", "cth", "ckh", "cfh")
                )
                try:
                    dec = codec.decode_word(
                        w,
                        is_new_entry=is_new,
                        is_long_gallows=is_new and starts_g and len(low) > 3,
                        is_line_end=idx == len(words) - 1,
                    )
                except ValueError:
                    continue

                if not dec.get("is_control") and dec["node_id"] is not None:
                    if target_section == "all" or sec == target_section:
                        r1, r2, r3, r4 = map(int, dec["code"].split("."))
                        # Применяем сдвиг стопора вольвеллы к r1 и r4
                        st_idx = [s["name"] for s in codec.STOPPERS].index(dec["stopper"])
                        eff_r1 = (r1 + st_idx) % 8
                        eff_r4 = (r4 + st_idx) % 8
                        quad = (f"R1_{eff_r1}", f"R2_{r2}", f"R3_{r3}", f"R4_{eff_r4}")
                        word_quads.append(quad)

            if has_end:
                codec.shift_soft()

    return word_quads


def solve_4ring_latin(flat_stream: list, vocab: list, steps: int = 20000, seed: int = 42):
    random.seed(seed)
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
    quads = extract_4ring_stream(c_path, target_section="basins")
    print(f"Извлечено 4-позиционных блоков в секции бассейнов: {len(quads)} ({len(quads)*4} букво-позиций)")

    # Статистика IC по каждому из 4 колец отдельно
    for pos in range(4):
        col = [q[pos] for q in quads]
        uniq = len(set(col))
        print(f"  Кольцо {pos+1} (уникальных={uniq:2d}, шум={1/uniq:.4f}) -> IC = {compute_ic(col):.5f}")

    flat_real = [tok for q in quads for tok in q]
    vocab = sorted(set(flat_real))

    real_txt, real_bg, real_ic = solve_4ring_latin(flat_real, vocab, steps=25000, seed=42)
    print(f"\n[РЕАЛЬНЫЙ ПОТОК 4-КОЛЕЦ] Средний балл биграмм = {real_bg:.4f} | Итоговый IC = {real_ic:.5f}")
    print(f"Образец (первые 240 символов, по 4 буквы на слово):\n{' '.join(real_txt[i:i+4] for i in range(0, 240, 4))}\n")

    # Контроль 1: перемешиваем порядок слов (проверка межсловных связей)
    shuffled_quads = list(quads)
    random.seed(123)
    random.shuffle(shuffled_quads)
    flat_shuf_words = [tok for q in shuffled_quads for tok in q]
    w_txt, w_bg, w_ic = solve_4ring_latin(flat_shuf_words, vocab, steps=25000, seed=42)
    print(f"[КОНТРОЛЬ: ПЕРЕМЕШАНЫ СЛОВА] Средний балл биграмм = {w_bg:.4f} | Итоговый IC = {w_ic:.5f}")

    # Контроль 2: полностью перемешаны все позиции
    flat_shuf_all = list(flat_real)
    random.shuffle(flat_shuf_all)
    a_txt, a_bg, a_ic = solve_4ring_latin(flat_shuf_all, vocab, steps=25000, seed=42)
    print(f"[КОНТРОЛЬ: ПОЛНЫЙ ШУМ]      Средний балл биграмм = {a_bg:.4f} | Итоговый IC = {a_ic:.5f}")
