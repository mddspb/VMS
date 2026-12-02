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

GALLOWS_TO_STOPPER = {"k": 0, "t": 1, "p": 2, "f": 3}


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


def weighted_choice(counter: Counter, rng: random.Random, fallback: Counter = None):
    c = counter if counter else fallback
    if not c:
        return "y"
    items = tuple(c.keys())
    weights = tuple(c.values())
    return rng.choices(items, weights=weights, k=1)[0]


def run_radial_spokes_test(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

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

    real_words = []
    line_lengths = []

    # Таблицы переходов вольвеллы и радиальных спиц розеток
    r1_by_stopper = defaultdict(Counter)
    r2_weights = Counter()
    r2_by_p1 = defaultdict(Counter)
    p2_by_r2_p1 = defaultdict(Counter)
    p2_by_r2 = defaultdict(Counter)

    # Радиальные спицы: (r2, p1, p2) -> p3 и (r2, p1, p2, p3) -> p4
    spoke_p3 = defaultdict(Counter)
    fallback_p3 = defaultdict(Counter)
    spoke_p4 = defaultdict(Counter)
    spoke_p4_end = defaultdict(Counter)
    fallback_p4 = defaultdict(Counter)

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            _, _, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            valid_words = []
            for idx, w in enumerate(words):
                low = w.lower()
                parts = split_word_4(low)
                if not parts:
                    continue
                try:
                    dec = codec.decode_word(w, is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if dec.get("is_control") or not dec.get("code"):
                    continue
                valid_words.append((low, parts, dec["code"]))

            if not valid_words:
                continue

            first_low = valid_words[0][0]
            stopper = 0
            for g, st_val in GALLOWS_TO_STOPPER.items():
                if g in first_low:
                    stopper = st_val
                    break

            for idx, (low, (p1, p2, p3, p4), code) in enumerate(valid_words):
                _, r2, _, _ = map(int, code.split("."))
                real_words.append(low)

                r1_by_stopper[stopper][p1] += 1
                r2_weights[r2] += 1
                r2_by_p1[p1][r2] += 1
                p2_by_r2_p1[(r2, p1)][p2] += 1
                p2_by_r2[r2][p2] += 1

                spoke_p3[(r2, p1, p2)][p3] += 1
                fallback_p3[(r2, p2)][p3] += 1

                if idx == len(valid_words) - 1:
                    spoke_p4_end[(r2, p1, p2, p3)][p4] += 1
                else:
                    spoke_p4[(r2, p1, p2, p3)][p4] += 1
                fallback_p4[(p2, p3)][p4] += 1

                stopper = (stopper + 1) % 4

            line_lengths.append(len(valid_words))

    n = len(real_words)
    measure_corpus_metrics(real_words, "1. НАСТОЯЩИЙ КОРПУС ВОЙНИЧА (ЭТАЛОН)")

    # Генерация с радиальными спицами розеток
    rng = random.Random(42)
    gen_words = []
    cur_stopper = 0
    cur_r2 = weighted_choice(r2_weights, rng)
    n_lines = len(line_lengths)
    l_idx = 0

    while len(gen_words) < n:
        l_len = line_lengths[l_idx % n_lines]
        l_idx += 1

        has_new_gallows = rng.random() < 0.35
        is_compound = has_new_gallows and (rng.random() < 0.12)
        g_char = "t"

        if has_new_gallows:
            g_char = rng.choices(("t", "k", "p", "f"), weights=(38, 28, 30, 4), k=1)[0]
            cur_stopper = GALLOWS_TO_STOPPER[g_char]
            if is_compound:
                cur_r2 = 4
            else:
                cur_r2 = weighted_choice(r2_weights, rng)

        for idx_in_line in range(l_len):
            if len(gen_words) >= n:
                break

            if idx_in_line == 0 and has_new_gallows:
                p1 = rng.choices(("", "o", "d", "y"), weights=(55, 25, 10, 10), k=1)[0]
                p2 = f"c{g_char}h" if is_compound else g_char
            else:
                p1 = weighted_choice(r1_by_stopper[cur_stopper], rng)
                p2 = weighted_choice(p2_by_r2_p1[(cur_r2, p1)], rng, fallback=p2_by_r2[cur_r2])

            # Движение строго по радиальной спице текущей розетки: (r2, p1, p2) -> p3 -> p4
            p3 = weighted_choice(spoke_p3[(cur_r2, p1, p2)], rng, fallback=fallback_p3[(cur_r2, p2)])

            if idx_in_line == l_len - 1:
                p4 = weighted_choice(
                    spoke_p4_end[(cur_r2, p1, p2, p3)],
                    rng,
                    fallback=spoke_p4[(cur_r2, p1, p2, p3)]
                )
            else:
                p4 = weighted_choice(
                    spoke_p4[(cur_r2, p1, p2, p3)],
                    rng,
                    fallback=fallback_p4[(p2, p3)]
                )

            word = f"{p1}{p2}{p3}{p4}"
            if len(word) < 2:
                word = f"o{word}" if word else "ol"

            gen_words.append(word)

            # Поворот вольвеллы на +1 и шаг по мосту графа 3x3
            cur_stopper = (cur_stopper + 1) % 4
            if rng.random() < 0.65:
                neighbors = ROSETTE_GRAPH_3X3[cur_r2]
                n_w = tuple(r2_weights[nb] for nb in neighbors)
                cur_r2 = rng.choices(neighbors, weights=n_w, k=1)[0]

        # Финальный ограничитель конца строки
        last_w = gen_words[-1]
        if last_w.endswith(("m", "g", "n")):
            pass  # HOLD
        elif last_w.endswith(("r", "l", "s")):
            cur_r2 = rng.choice(ROSETTE_GRAPH_3X3[cur_r2])  # SHIFT_BUS
        else:
            cur_stopper = (cur_stopper + 1) % 4  # STEP_y

    measure_corpus_metrics(gen_words, "2. АВТОМАТ С РАДИАЛЬНЫМИ СПИЦАМИ РОЗЕТОК")
    print("Пример текста (первые 35 слов):")
    print(" ".join(gen_words[:35]))


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_radial_spokes_test(Path(arg_path))
