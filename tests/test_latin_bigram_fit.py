import json
import math
from collections import Counter
from pathlib import Path

# Эталонное распределение топ-27 биграмм средневековой латыни (фармакопея / трактаты XV в., %)
LATIN_TOP27_BIGRAMS = [
    ("IN", 3.45), ("ER", 3.10), ("ES", 2.95), ("ET", 2.80), ("TI", 2.65),
    ("ON", 2.50), ("AR", 2.40), ("AL", 2.30), ("OR", 2.25), ("DE", 2.15),
    ("EN", 2.10), ("RE", 2.05), ("US", 2.00), ("UM", 1.95), ("IS", 1.90),
    ("AT", 1.80), ("IT", 1.75), ("AM", 1.70), ("NT", 1.65), ("QU", 1.60),
    ("AD", 1.55), ("CO", 1.50), ("ST", 1.45), ("EL", 1.40), ("RO", 1.35),
    ("PR", 1.30), ("EX", 1.25),
]

def test_latin_bigram_distribution():
    prof_path = Path("docs/valva_bigram_profile.json")
    if not prof_path.exists():
        print("Не найден docs/valva_bigram_profile.json")
        return

    data = json.loads(prof_path.read_text(encoding="utf-8"))
    nodes = data["nodes"]

    # Сворачиваем 216 узлов по модулю 27 (8 положений стопора x 27 базовых ячеек)
    base27_counts = Counter()
    base27_start = Counter()
    base27_end = Counter()
    base27_examples = {i: Counter() for i in range(27)}

    total_all = 0
    for valva_str, info in nodes.items():
        nid = int(valva_str.split("_")[1])
        b27 = nid % 27
        cnt = info["total"]
        total_all += cnt
        base27_counts[b27] += cnt
        base27_start[b27] += cnt * (info["start_pct"] / 100.0)
        base27_end[b27] += cnt * (info["end_pct"] / 100.0)
        for w, wc in info["top_words"].items():
            base27_examples[b27][w] += wc

    ranked_b27 = base27_counts.most_common(27)

    # Нормализуем оба распределения на сумму топ-27 для точного сравнения формы кривой (Косинусное сходство и Корреляция Пирсона)
    v_probs = [cnt / total_all for _, cnt in ranked_b27]
    v_norm = [p / sum(v_probs) for p in v_probs]

    l_probs = [p for _, p in LATIN_TOP27_BIGRAMS]
    l_norm = [p / sum(l_probs) for p in l_probs]

    dot = sum(a * b for a, b in zip(v_norm, l_norm))
    norm_v = math.sqrt(sum(a * a for a in v_norm))
    norm_l = math.sqrt(sum(b * b for b in l_norm))
    cosine_sim = dot / (norm_v * norm_l)

    mean_v = sum(v_norm) / 27
    mean_l = sum(l_norm) / 27
    cov = sum((a - mean_v) * (b - mean_l) for a, b in zip(v_norm, l_norm))
    std_v = math.sqrt(sum((a - mean_v) ** 2 for a in v_norm))
    std_l = math.sqrt(sum((b - mean_l) ** 2 for b in l_norm))
    pearson_r = cov / (std_v * std_l)

    print("=== СРАВНЕНИЕ 27 БАЗОВЫХ КЛАССОВ ВОЛЬВЕЛЛЫ (node_id % 27) С БИГРАММАМИ ЛАТЫНИ ===")
    print(f"Косинусное сходство частотных кривых: {cosine_sim:.4f} (из 1.0000)")
    print(f"Корреляция Пирсона (r):               {pearson_r:.4f}\n")

    print(f"{'Ранг':4s} | {'Класс':7s} | {'Доля %':7s} | {'Нач.%':6s} | {'Кон.%':6s} | {'Кандидат (Лат.)':15s} | {'Главные формы Войнича'}")
    print("-" * 88)
    for rank, ((b27, cnt), (lat_bg, _)) in enumerate(zip(ranked_b27, LATIN_TOP27_BIGRAMS), 1):
        pct = 100.0 * cnt / total_all
        st_p = 100.0 * base27_start[b27] / cnt
        en_p = 100.0 * base27_end[b27] / cnt
        ex = ", ".join(f"{w}({c})" for w, c in base27_examples[b27].most_common(3))
        print(f"  {rank:2d} | BASE_{b27:02d} | {pct:6.2f}% | {st_p:5.1f}% | {en_p:5.1f}% | {lat_bg:15s} | {ex}")

if __name__ == "__main__":
    test_latin_bigram_distribution()
