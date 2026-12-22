import math
import random
import re
import sys
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec
from analysis.reporting import publish_report

def calc_text_metrics(words: list[str]) -> dict:
    if not words:
        return {}
    char_counts = Counter()
    bigram_counts = Counter()
    total_chars = 0
    total_bigrams = 0

    for w in words:
        padded = f"^{w}$"
        for ch in w:
            char_counts[ch] += 1
            total_chars += 1
        for i in range(len(padded) - 1):
            bigram_counts[(padded[i], padded[i + 1])] += 1
            total_bigrams += 1

    # First-order entropy H1
    h1 = -sum((c / total_chars) * math.log2(c / total_chars) for c in char_counts.values())

    # Second-order conditional entropy H2 = H(X_t | X_{t-1})
    first_char_totals = Counter()
    for (c1, _), cnt in bigram_counts.items():
        first_char_totals[c1] += cnt

    h2 = 0.0
    for (c1, c2), cnt in bigram_counts.items():
        p_joint = cnt / total_bigrams
        p_cond = cnt / first_char_totals[c1]
        h2 -= p_joint * math.log2(p_cond)

    avg_len = sum(len(w) for w in words) / len(words)
    ttr = len(set(words)) / len(words)

    return {
        "words": len(words),
        "unique": len(set(words)),
        "TTR": round(ttr, 4),
        "avg_word_len": round(avg_len, 2),
        "H1": round(h1, 4),
        "H2": round(h2, 4),
        "top5": Counter(words).most_common(5),
    }

def run_generation_benchmark(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    real_words = []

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
            real_words.extend(w.lower() for w in re.findall(r"[a-zA-Z]+", clean))

    # Use the first 15,000 manuscript words as the reference sample
    sample_real = real_words[:15000]
    real_stats = calc_text_metrics(sample_real)

    # 1. Bijective reconstruction with the new codec (round trip)
    dec_codec = RosetteVolvelleCodec(use_rosette_graph=True)
    enc_codec = RosetteVolvelleCodec(use_rosette_graph=True)
    reconstructed = []
    for idx, w in enumerate(sample_real):
        try:
            d = dec_codec.decode_word(w, is_new_entry=(idx % 45 == 0), is_line_end=(idx % 9 == 8))
            if d.get("is_control"):
                enc_codec.apply_control_token(w)
                reconstructed.append(w)
            else:
                gen_w = enc_codec.encode_node(
                    d["node_id"], prefix_mod=d["prefix_mod"], stateful=True, homophonic=True
                )
                reconstructed.append(gen_w)
        except ValueError:
            pass
    roundtrip_stats = calc_text_metrics(reconstructed)

    # 2. Autonomous generation without a lexicon (random walk on the 3x3 graph and volvelle)
    rng = random.Random(42)
    gen_codec = RosetteVolvelleCodec(use_rosette_graph=True)
    synthetic = []
    cur_bus = 4
    prefix_weights = [0, 1, 1, 2, 2, 4, 5, 6]
    control_pool = ['y', 'o', 's', 'l', 'r', 'd']

    for step in range(15000):
        # Reset at a gallows approximately every 45 words
        if step % 45 == 0:
            gen_codec.reset_full(stopper_idx=rng.randint(0, 3), to_center=rng.choice([True, False]))
            cur_bus = 4
        # Infrequent isolated control token (~3.5% of tokens, as in the manuscript)
        if rng.random() < 0.035:
            ctrl = rng.choice(control_pool)
            gen_codec.apply_control_token(ctrl)
            synthetic.append(ctrl)
            continue

        # Step through the 3x3 rosette graph
        neighbors = list(gen_codec.ROSETTE_ADJACENCY[cur_bus]) + [cur_bus, cur_bus]
        cur_bus = rng.choice(neighbors)
        r3 = rng.choices([0, 1, 2], weights=[0.42, 0.36, 0.22])[0]
        r4 = rng.choices(range(8), weights=[0.12, 0.14, 0.08, 0.14, 0.22, 0.18, 0.06, 0.06])[0]
        base_node = (cur_bus * 24 + r3 * 8 + r4) % 216

        p_mod = rng.choice(prefix_weights)
        shift = (p_mod + gen_codec._stopper_index) % 8
        target_node = (base_node + shift * 27) % 216
        w_gen = gen_codec.encode_node(
            target_node, prefix_mod=p_mod, stateful=True, homophonic=True
        )
        synthetic.append(w_gen)

    synth_stats = calc_text_metrics(synthetic)

    print("=== COMPARING THE UPDATED CODEC WITH THE VOYNICH MANUSCRIPT REFERENCE (15,000 WORDS) ===")
    print(f"{'Metric':22s} | {'Original ZL3b':16s} | {'Round-trip codec':16s} | {'Autonomous generation':20s}")
    print("-" * 82)
    for key in ("H1", "H2", "avg_word_len", "TTR", "unique"):
        print(
            f"  {key:20s} | {str(real_stats[key]):16s} | {str(roundtrip_stats[key]):16s} | {str(synth_stats[key]):20s}"
        )
    print("\nTop five words in original:      ", real_stats["top5"])
    print("Top five words in round trip:    ", roundtrip_stats["top5"])
    print("Top five words in generated text:", synth_stats["top5"])

    metrics = (
        ("H1 (bits)", "H1"),
        ("H2 (bits)", "H2"),
        ("Mean word length", "avg_word_len"),
        ("TTR", "TTR"),
        ("Unique words", "unique"),
    )
    rows = [
        f"| {label} | {real_stats[key]} | {roundtrip_stats[key]} | {synth_stats[key]} |"
        for label, key in metrics
    ]
    report = "\n".join(
        [
            "### Corpus, Round-Trip, and Generation Comparison",
            "",
            f"Sample: the first {len(sample_real):,} corpus words; generation is reproducible (`seed=42`).",
            "",
            "| Metric | Original ZL3b | Round-trip codec | Autonomous generation |",
            "| :--- | ---: | ---: | ---: |",
            *rows,
        ]
    )
    publish_report("CODEC_BENCHMARK", report, "CODEC_GENERATION_BENCHMARK.md")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_generation_benchmark(Path(arg_path))
