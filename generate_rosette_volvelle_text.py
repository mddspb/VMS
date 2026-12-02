import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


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
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    # Строим обратные таблицы морфем по индексам (выбираем самые частые морфемы для каждого индекса)
    real_words = []
    line_lengths = []
    r1_by_stopper = defaultdict(Counter)
    r2_weights = Counter()
    r2_morphemes = defaultdict(Counter)
    r3_by_r2 = defaultdict(Counter)
    r4_by_r2_r3 = defaultdict(Counter)

    # Сортируем ключи словарей кодека от длинных к коротким для точного разбиения слова на 4 части
    k1_list = sorted(codec.RING_1_ENTRY.keys(), key=len, reverse=True)
    k2_list = sorted(codec.RING_2_BUS.keys(), key=len, reverse=True)
    k3_list = sorted(codec.RING_3_ZONE.keys(), key=len, reverse=True)
    k4_list = sorted(codec.RING_4_INDEX.keys(), key=len, reverse=True)

    def split_word_4(w_low: str):
        for p1 in k1_list:
            if not w_low.startswith(p1):
                continue
            rem1 = w_low[len(p1):]
            for p2 in k2_list:
                if not rem1.startswith(p2):
                    continue
                rem2 = rem1[len(p2):]
                for p3 in k3_list:
                    if not rem2.startswith(p3):
                        continue
                    p4 = rem2[len(p3):]
                    if p4 in codec.RING_4_INDEX:
                        return p1, p2, p3, p4
        return None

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

                code = dec.get("code")
                if not dec.get("is_control") and code:
                    parts = split_word_4(low)
                    if not parts:
                        continue
                    r1, r2, r3, r4 = map(int, code.split("."))
                    p1, p2, p3, p4 = parts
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


def weighted_choice(counter: Counter, rng: random.Random, fallback: Counter = None):
    c = counter if counter else fallback
    if not c:
        return ""
    items = tuple(c.keys())
    weights = tuple(c.values())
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
    rng = random.Random(seed)
    generated = []
    n_lines = len(line_lengths)
    line_idx = 0

    while len(generated) < n_words:
        l_len = line_lengths[line_idx % n_lines]
        line_idx += 1

        cur_r2 = weighted_choice(r2_weights, rng)
        cur_p3 = weighted_choice(r3_by_r2[cur_r2], rng)
        cur_p4 = weighted_choice(r4_by_r2_r3[(cur_r2, cur_p3)], rng, fallback=r2_weights)


        for idx_in_line in range(l_len):
            if len(generated) >= n_words:
                break

            st = idx_in_line % 4
            p1 = weighted_choice(r1_by_stopper[st], rng)

            if idx_in_line > 0:
                if use_graph:
                    if rng.random() > stay_prob:
                        neighbors = ROSETTE_GRAPH_3X3[cur_r2]
                        n_weights = tuple(r2_weights[nb] for nb in neighbors)
                        cur_r2 = rng.choices(neighbors, weights=n_weights, k=1)[0]
                else:
                    cur_r2 = weighted_choice(r2_weights, rng)

                if rng.random() < 0.55:
                    cur_p3 = weighted_choice(r3_by_r2[cur_r2], rng)
                if rng.random() < 0.65 or cur_p4 not in r4_by_r2_r3[(cur_r2, cur_p3)]:
                    cur_p4 = weighted_choice(r4_by_r2_r3[(cur_r2, cur_p3)], rng, fallback=r2_weights)

            p2 = weighted_choice(r2_morphemes[cur_r2], rng)
            word = f"{p1}{p2}{cur_p3}{cur_p4}"
            if not word:
                word = "ol"
            generated.append(word)

    return generated


def main():
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    c_path = Path(arg_path)
    stats = extract_full_model_stats(c_path)
    real_words = stats[0]
    l_lens = stats[1]
    r1_st = stats[2]
    r2_w = stats[3]
    r2_m = stats[4]
    r3_r2 = stats[5]
    r4_r23 = stats[6]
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


if __name__ == "__main__":
    main()
