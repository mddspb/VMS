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


def evaluate_stream(stream, words_override=None, static_labels=False):
    codec = RosetteVolvelleCodec()
    basins_ids, zodiac_ids = set(), set()
    w_idx = 0

    for item in stream:
        if item.get("ctrl") == "SOFT_SHIFT":
            codec.shift_soft()
            continue

        tok = words_override[w_idx] if words_override is not None else item["word"]
        w_idx += 1

        # Для подписей на чертежах в статическом режиме фиксируем стопор на 0° (N_male_V)
        if static_labels and item["is_label"]:
            codec.reset_full()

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
    word_items = [x for x in stream if "word" in x]
    buckets = {"RESET": [], "CARRIAGE_M": [], "REGULAR": []}
    for idx, item in enumerate(word_items):
        buckets[item["bucket"]].append((idx, item["word"]))

    modes = {}
    for mode_name, is_static in [("dynamic_step17", False), ("static_diagram_labels", True)]:
        real_cnt, real_run, real_ids = evaluate_stream(stream, static_labels=is_static)
        sim_cnts, sim_runs = [], []

        for _ in range(iterations):
            shuffled = [None] * len(word_items)
            for pairs in buckets.values():
                w_only = [w for _, w in pairs]
                random.shuffle(w_only)
                for (orig_idx, _), new_w in zip(pairs, w_only):
                    shuffled[orig_idx] = new_w

            s_cnt, s_run, _ = evaluate_stream(stream, shuffled, static_labels=is_static)
            sim_cnts.append(s_cnt)
            sim_runs.append(s_run)

        p_cnt = sum(1 for c in sim_cnts if c >= real_cnt) / iterations
        p_run = sum(1 for r in sim_runs if r >= real_run) / iterations

        modes[mode_name] = {
            "real_shared_count": real_cnt,
            "real_max_consecutive_series": real_run,
            "real_shared_ids": real_ids,
            "mean_random_shared": round(sum(sim_cnts) / iterations, 2),
            "p_value_shared": round(p_cnt, 4),
            "mean_random_series": round(sum(sim_runs) / iterations, 2),
            "p_value_series": round(p_run, 4),
        }
        print(
            f"[{mode_name}] Общих={real_cnt} (случ.={modes[mode_name]['mean_random_shared']}, p={p_cnt:.4f}) | "
            f"Серия={real_run} (случ.={modes[mode_name]['mean_random_series']}, p={p_run:.4f})"
        )

    out_path = Path("docs/validation_report.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump({"iterations": iterations, "modes": modes}, f, ensure_ascii=False, indent=2)

def test_basins_clustering(stream, iterations: int = 500):
    from collections import Counter

    basins_labels = [
        x for x in stream
        if "word" in x and x["section"] == "basins" and x["is_label"]
    ]

    def score_labels(word_list, static_mode=True):
        codec = RosetteVolvelleCodec()
        counts = Counter()
        for item, w in zip(basins_labels, word_list):
            if static_mode:
                codec.reset_full()
            try:
                dec = codec.decode_word(
                    w,
                    is_new_entry=item["is_new"],
                    is_long_gallows=item["is_long_g"],
                    is_line_end=item["is_end"],
                )
            except ValueError:
                continue
            if not dec.get("is_control") and dec["node_id"] is not None:
                counts[dec["node_id"]] += 1

        repeated = sum(1 for c in counts.values() if c >= 2)
        run = max_consecutive_run(sorted(counts.keys()))
        return repeated, run, len(counts)

    real_words = [x["word"] for x in basins_labels]
    for mode_name, is_static in [("basins_dynamic", False), ("basins_static", True)]:
        r_rep, r_run, r_uniq = score_labels(real_words, static_mode=is_static)
        sim_reps, sim_runs = [], []
        for _ in range(iterations):
            shuf = list(real_words)
            random.shuffle(shuf)
            s_rep, s_run, _ = score_labels(shuf, static_mode=is_static)
            sim_reps.append(s_rep)
            sim_runs.append(s_run)

        p_rep = sum(1 for x in sim_reps if x >= r_rep) / iterations
        p_run = sum(1 for x in sim_runs if x >= r_run) / iterations
        print(
            f"[{mode_name}] Уникальных={r_uniq}, Повторов(>=2)={r_rep} "
            f"(случ.={sum(sim_reps)/iterations:.2f}, p={p_rep:.4f}) | "
            f"Серия={r_run} (случ.={sum(sim_runs)/iterations:.2f}, p={p_run:.4f})"
        )

# Вывод кандидатов на «розеттский ключ» (повторяющиеся узлы и непрерывная серия из 5 узлов)
def print_anchor_candidates(stream):
    from collections import defaultdict
    codec = RosetteVolvelleCodec()
    by_node = defaultdict(list)

    for item in stream:
        if item.get("ctrl") == "SOFT_SHIFT":
            codec.shift_soft()
            continue
        try:
            dec = codec.decode_word(
                item["word"],
                is_new_entry=item["is_new"],
                is_long_gallows=item["is_long_g"],
                is_line_end=item["is_end"],
            )
        except ValueError:
            continue
        if dec.get("is_control") or not item["is_label"] or item["section"] != "basins":
            continue
        by_node[dec["node_id"]].append((item["word"], dec["code"], dec["stopper"]))

    sorted_ids = sorted(by_node.keys())
    print("\n=== ПОВТОРЯЮЩИЕСЯ УЗЛЫ НА ЧЕРТЕЖАХ БАССЕЙНОВ (ЯКОРЯ КЛЮЧА) ===")
    for nid in sorted_ids:
        if len(by_node[nid]) >= 2:
            print(f"VALVA_{nid:03d} ({len(by_node[nid])}x): {by_node[nid]}")

    print("\n=== ВСЕ ЗАНЯТЫЕ УЗЛЫ БАССЕЙНОВ ПО ПОРЯДКУ ===")
    for nid in sorted_ids:
        print(f"VALVA_{nid:03d}: {by_node[nid]}")

if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    stream = extract_token_stream(c_path)
    run_monte_carlo(c_path, iterations=500)
    test_basins_clustering(stream, iterations=500)
    print_anchor_candidates(stream)


