import json
import random
import re
import sys
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def extract_token_stream(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    stream = []

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f_in:
        for line in f_in:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            match = line_pattern.match(line)
            if not match:
                continue

            folio, locus, transcriber, raw_text = match.groups()
            if transcriber and transcriber not in ("H", "U", "T"):
                continue

            is_para = (",@P" in locus) or ("<%>" in raw_text)
            has_end = "<$>" in raw_text

            clean = re.sub(r"\{[^}]*\}", "", raw_text)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            f_num = int(re.search(r"\d+", folio).group())
            section = "basins" if 75 <= f_num <= 84 else ("zodiac" if 67 <= f_num <= 73 else "other")
            is_label = any(t in locus for t in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L"))

            for idx, tok in enumerate(words):
                low = tok.lower()
                is_new = is_para and (idx == 0)
                starts_g = any(
                    low.startswith(g) or any(low.startswith(p + g) for p in ("o", "qo", "q", "d", "y"))
                    for g in ("k", "t", "p", "f", "cph", "cth", "ckh", "cfh")
                )
                is_long_g = is_new and starts_g and len(low) > 3
                has_m = low.endswith("m")

                if is_long_g:
                    bucket = "RESET"
                elif has_m:
                    bucket = "CARRIAGE_M"
                else:
                    bucket = "REGULAR"

                stream.append({
                    "word": tok,
                    "is_new": is_new,
                    "is_long_g": is_long_g,
                    "is_end": idx == len(words) - 1,
                    "is_label": is_label,
                    "section": section,
                    "bucket": bucket,
                })

            if has_end:
                stream.append({"ctrl": "SOFT_SHIFT"})

    return stream


def max_consecutive_run(sorted_ids):
    if not sorted_ids:
        return 0
    best = cur = 1
    for i in range(1, len(sorted_ids)):
        if sorted_ids[i] == sorted_ids[i - 1] + 1:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best


def evaluate_stream(stream, words_override=None):
    codec = RosetteVolvelleCodec()
    basins_ids, zodiac_ids = set(), set()
    w_idx = 0

    for item in stream:
        if item.get("ctrl") == "SOFT_SHIFT":
            codec.shift_soft()
            continue

        tok = words_override[w_idx] if words_override is not None else item["word"]
        w_idx += 1

        try:
            dec = codec.decode_word(
                tok,
                is_new_entry=item["is_new"],
                is_long_gallows=item["is_long_g"],
                is_line_end=item["is_end"],
            )
        except ValueError:
            continue

        if dec.get("is_control") or not item["is_label"]:
            continue

        if item["section"] == "basins":
            basins_ids.add(dec["node_id"])
        elif item["section"] == "zodiac":
            zodiac_ids.add(dec["node_id"])

    shared = sorted(basins_ids & zodiac_ids)
    return len(shared), max_consecutive_run(shared), shared
def run_monte_carlo(corpus_path: Path, iterations: int = 500):
    random.seed(42)
    stream = extract_token_stream(corpus_path)
    real_shared_cnt, real_max_run, real_shared_ids = evaluate_stream(stream)

    word_items = [x for x in stream if "word" in x]
    buckets = {"RESET": [], "CARRIAGE_M": [], "REGULAR": []}
    for idx, item in enumerate(word_items):
        buckets[item["bucket"]].append((idx, item["word"]))

    sim_shared_counts = []
    sim_max_runs = []

    for _ in range(iterations):
        shuffled_words = [None] * len(word_items)
        for b_name, pairs in buckets.items():
            words_only = [w for _, w in pairs]
            random.shuffle(words_only)
            for (orig_idx, _), new_w in zip(pairs, words_only):
                shuffled_words[orig_idx] = new_w

        s_cnt, s_run, _ = evaluate_stream(stream, shuffled_words)
        sim_shared_counts.append(s_cnt)
        sim_max_runs.append(s_run)

    p_shared = sum(1 for c in sim_shared_counts if c >= real_shared_cnt) / iterations
    p_run = sum(1 for r in sim_max_runs if r >= real_max_run) / iterations

    report = {
        "iterations": iterations,
        "real_shared_nodes_count": real_shared_cnt,
        "real_max_consecutive_series": real_max_run,
        "real_shared_ids": real_shared_ids,
        "monte_carlo_mean_shared": round(sum(sim_shared_counts) / iterations, 2),
        "monte_carlo_max_shared": max(sim_shared_counts),
        "p_value_shared_count": round(p_shared, 4),
        "monte_carlo_mean_consecutive_run": round(sum(sim_max_runs) / iterations, 2),
        "monte_carlo_max_consecutive_run": max(sim_max_runs),
        "p_value_consecutive_series": round(p_run, 4),
    }

    out_path = Path("docs/validation_report.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(
        f"Monte Carlo ({iterations} итераций): "
        f"Общих узлов={real_shared_cnt} (ср. случайное={report['monte_carlo_mean_shared']}, p={p_shared:.4f}) | "
        f"Макс. серия подряд={real_max_run} (ср. случайное={report['monte_carlo_mean_consecutive_run']}, p={p_run:.4f})"
    )


if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    run_monte_carlo(c_path, iterations=500)
