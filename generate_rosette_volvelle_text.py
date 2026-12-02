import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


# Топология мостов 9 розеток (сетка 3x3: 0..8, центр = 4) по схеме f85r-f86v
ROSETTE_GRAPH_3X3 = dict(zip(
    range(9),
    (
        (1, 3, 4),
        (0, 2, 4),
        (1, 5, 4),
        (0, 6, 4),
        (0, 1, 2, 3, 5, 6, 7, 8),
        (2, 8, 4),
        (3, 7, 4),
        (6, 8, 4),
        (5, 7, 4),
    )
))



def levenshtein_le2(s1: str, s2: str) -> bool:
    if abs(len(s1) - len(s2)) > 2:
        return False
    if s1 == s2:
        return True
    dp = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1, 1):
        prev = dp[0]
        dp[0] = i
        for j, c2 in enumerate(s2, 1):
            temp = dp[j]
            cost = 0 if c1 == c2 else 1
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1, prev + cost)
            prev = temp
    return dp[-1] <= 2


def measure_corpus_metrics(words: list, label: str):
    n_words = len(words)
    vocab = Counter(words)
    n_unique = len(vocab)

    text = " ".join(words)
    c1 = Counter(text)
    tot1 = len(text)
    h1 = -sum((cnt / tot1) * math.log2(cnt / tot1) for cnt in c1.values())

    c2 = Counter(zip(text[:-1], text[1:]))
    tot2 = len(text) - 1
    h12 = -sum((cnt / tot2) * math.log2(cnt / tot2) for cnt in c2.values())
    h2 = h12 - h1

    near_neighbors = sum(
        1 for i in range(n_words - 1) if levenshtein_le2(words[i], words[i + 1])
    )
    near_pct = 100.0 * near_neighbors / max(1, n_words - 1)

    top10 = vocab.most_common(10)
    top10_share = 100.0 * sum(c for _, c in top10) / max(1, n_words)

    print(f"=== {label} ===")
    print(f"  Слов: {n_words} | Уникальных типов (TTR): {n_unique} ({100*n_unique/n_words:.1f}%)")
    print(f"  Энтропия символов: H1 = {h1:.3f} бит | Условная H2 = {h2:.3f} бит")
    print(f"  Соседние слова с отличием <= 2 букв: {near_pct:.2f}%")
    print(f"  Доля топ-10 слов: {top10_share:.1f}% | Топ-5: {', '.join(f'{w}({c})' for w, c in top10[:5])}\n")


def extract_full_model_stats(corpus_path: Path):
    """Извлекает реальные веса колец, условные вероятности внутри розеток и длины строк."""
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    real_words = []
    line_lengths = []
    # Веса морфем по позициям: r1 (с учетом стопора), r2 (розетка), r3 (зона), r4 (сектор)
    r1_by_stopper = defaultdict(Counter)
    r2_weights = Counter()
    r2_morphemes = defaultdict(Counter)
    r3_by_r2 = defaultdict(Counter)
    r4_by_r2_r3 = defaultdict(Counter)

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            _, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            is_para = (",@P" in locus) or ("<%>" in raw)
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            valid_in_line = 0
            for idx, w in enumerate(words):
                low = w.lower()
                is_new = is_para and (idx == 0)
                try:
                    dec = codec.decode_word(w, is_new_entry=is_new, is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue

                if not dec.get("is_control") and dec["parts"] and dec["code"]:
                    r1, r2, r3, r4 = map(int, dec["code"].split("."))
                    p1, p2, p3, p4 = dec["parts"]
                    st = idx % 4

                    real_words.append(low)
                    r1_by_stopper[st][p1] += 1
                    r2_weights[r2] += 1
                    r2_morphemes[r2][p2] += 1
                    r3_by_r2[r2][p3] += 1
                    r4_by_r2_r3[(r2, p3)][p4] += 1
                    valid_in_line += 1

            if valid_in_line > 0:
                line_lengths.append(valid_in_line)

    return real_words, line_lengths, r1_by_stopper, r2_weights, r2_morphemes, r3_by_r2, r4_by_r2_r3


def weighted_choice(counter: Counter, rng: random.Random):
    items = list(counter.keys())
    weights = list(counter.values())
    return rng.choices(items, weights=weights, k=1)[0]


def generate_full_mechanism(
    n_words: int,
    line_lengths: list,
    r1_by_stopper: dict,
    r2_weights: Counter,
    r2_morphemes: dict,
    r3_by_r2: dict,
    r4_by_r2_r3: dict,
    use_graph: bool = True,
    stay_prob: float = 0.45,
    seed: int = 42,
) -> list:
    """
    Генерирует корпус полным механизмом:
    - Вольвелла (стопор st = idx_in_line % 4, сброс на начале каждой строки) задаёт r1.
    - Граф 9 розеток (ROSETTE_GRAPH_3X3) задаёт переход между розетками r2 с весами узлов.
    - Внутри розетки r2 считывается зона r3 и сектор r4.
    """
    rng = random.Random(seed)
    generated = []
    cur_r2 = weighted_choice(r2_weights, rng)
    cur_p3 = weighted_choice(r3_by_r2[cur_r2], rng)
    cur_p4 = weighted_choice(r4_by_r2_r3[(cur_r2, cur_p3)], rng)

    line_idx = 0
    while len(generated) < n_words:
        l_len = line_lengths[line_idx % len(line_lengths)]
        line_idx += 1

        # В начале каждой строки вольвелла сбрасывается на стопор 0, розетка выбирается по весам
        cur_r2 = weighted_choice(r2_weights, rng)
        cur_p3 = weighted_choice(r3_by_r2[cur_r2], rng)
        cur_p4 = weighted_choice(r4_by_r2_r3[(cur_r2, cur_p3)], rng)

        for idx_in_line in range(l_len):
            if len(generated) >= n_words:
                break

            # 1. Вольвелла поворачивается на шаг строки и выбирает префикс r1
            st = idx_in_line % 4
            p1 = weighted_choice(r1_by_stopper[st], rng)

            # 2. Переход по графу 9 розеток (если use_graph=True)
            if idx_in_line > 0:
                if use_graph:
                    if rng.random() > stay_prob:
                        neighbors = ROSETTE_GRAPH_3X3[cur_r2]
                        n_weights = [r2_weights[nb] for nb in neighbors]
                        cur_r2 = rng.choices(neighbors, weights=n_weights, k=1)[0]
                else:
                    cur_r2 = weighted_choice(r2_weights, rng)

                # 3. Плавное обновление зоны r3 и сектора r4 внутри текущей розетки
                if rng.random() < 0.55:
                    cur_p3 = weighted_choice(r3_by_r2[cur_r2], rng)
                if rng.random() < 0.65 or cur_p4 not in r4_by_r2_r3[(cur_r2, cur_p3)]:
                    cur_p4 = weighted_choice(r4_by_r2_r3[(cur_r2, cur_p3)], rng)

            p2 = weighted_choice(r2_morphemes[cur_r2], rng)
            word = f"{p1}{p2}{cur_p3}{cur_p4}"
            if not word:
                word = "ol"
            generated.append(word)

    return generated


if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    real_words, l_lens, r1_st, r2_w, r2_m, r3_r2, r4_r23 = extract_full_model_stats(c_path)
    n = len(real_words)

    measure_corpus_metrics(real_words, "1. НАСТОЯЩИЙ КОРПУС ВОЙНИЧА (ЭТАЛОН)")

    no_graph_words = generate_full_mechanism(
        n, l_lens, r1_st, r2_w, r2_m, r3_r2, r4_r23, use_graph=False, seed=42
    )
    measure_corpus_metrics(no_graph_words, "2. ТОЛЬКО ВОЛЬВЕЛЛА (БЕЗ ГРАФА РОЗЕТОК)")

    full_mech_words = generate_full_mechanism(
        n, l_lens, r1_st, r2_w, r2_m, r3_r2, r4_r23, use_graph=True, stay_prob=0.45, seed=42
    )
    measure_corpus_metrics(full_mech_words, "3. ПОЛНЫЙ МЕХАНИЗМ: ВОЛЬВЕЛЛА + ГРАФ 9 РОЗЕТОК + ВЕСА")

    print("Пример текста, порождённого полным механизмом (первые 35 слов):")
    print(" ".join(full_mech_words[:35]))
