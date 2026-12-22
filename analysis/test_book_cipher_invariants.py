import re
import sys
import math
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec
from analysis.reporting import publish_report

def entropy(counter: Counter) -> float:
    tot = sum(counter.values())
    if tot == 0:
        return 0.0
    return -sum((c / tot) * math.log2(c / tot) for c in counter.values() if c > 0)

def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    raw_words_cnt = Counter()
    addr_1728_cnt = Counter()
    node_216_cnt = Counter()

    marginal_labels = []   # (@Lz, @Ln, @Lf)
    body_trigrams = defaultdict(list)  # (addr1, addr2, addr3) -> [(folio, locus, raw_words)]

    with c_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_pattern.match(line.strip())
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            clean = re.sub(
                r"[.,]+", " ",
                re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw))
            )
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            seq = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    d = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if d.get("node_id") is not None:
                    addr = d["code"]        # r1.r2.r3.r4 (1,728 addresses)
                    node = d["node_id"]     # VALVA_000..215 (216 nodes)
                    raw_words_cnt[w] += 1
                    addr_1728_cnt[addr] += 1
                    node_216_cnt[node] += 1
                    seq.append((w, addr, node))

            if not seq:
                continue

            # Isolated labels on nymphs, stars, and vessels
            if any(tag in locus for tag in ("Lz", "Ln", "Lf")) and len(seq) <= 2:
                marginal_labels.append((folio, locus, seq))

            # Address trigrams in the main text
            if len(seq) >= 3:
                for i in range(len(seq) - 2):
                    tri = (seq[i][1], seq[i+1][1], seq[i+2][1])
                    raw_tri = f"{seq[i][0]} {seq[i+1][0]} {seq[i+2][0]}"
                    body_trigrams[tri].append((folio, locus, raw_tri))

    print("=== 1. VOLVELLE SMOOTHING EFFECT (ENTROPY AND TOP CONCENTRATION) ===")
    print(f"Unique EVA words: {len(raw_words_cnt)} | H1 entropy: {entropy(raw_words_cnt):.4f} bits")
    print(f"Unique addresses (1,728): {len(addr_1728_cnt)} | H1 entropy: {entropy(addr_1728_cnt):.4f} bits")
    print(f"Unique rosette nodes (216): {len(node_216_cnt)} | H1 entropy: {entropy(node_216_cnt):.4f} bits")

    top20_addrs = {a for a, _ in addr_1728_cnt.most_common(20)}
    print("\nTop 15 most frequent addresses (potential key-book function words):")
    for a, c in addr_1728_cnt.most_common(15):
        print(f"  Address {a:8s}: {c:4d} occurrences")

    print("\n=== 2. AUDIT OF ISOLATED NYMPH/STAR LABELS (@Lz, @Ln, @Lf) ===")
    label_addrs = Counter()
    overlap_with_top20 = 0
    for folio, locus, seq in marginal_labels:
        for w, a, n in seq:
            label_addrs[a] += 1
            if a in top20_addrs:
                overlap_with_top20 += 1
    tot_lbl_tokens = sum(label_addrs.values())
    print(f"Isolated labels: {len(marginal_labels)} ({tot_lbl_tokens} tokens, {len(label_addrs)} unique addresses)")
    print(f"Occurrences among the top 20 function-word candidates: {overlap_with_top20} ({overlap_with_top20 / max(1, tot_lbl_tokens) * 100:.1f}%)")
    print("Examples of repeated addresses in labels:")
    for a, c in label_addrs.most_common(10):
        examples = [f"{fol}:{loc}({s[0][0]})" for fol, loc, s in marginal_labels if s[0][1] == a][:4]
        print(f"  Address {a:8s} ({c} occurrences): {', '.join(examples)}")

    print("\n=== 3. REPEATED ADDRESS TRIGRAMS ACROSS THE MANUSCRIPT ===")
    repeated_tris = [(tri, occ) for tri, occ in body_trigrams.items() if len(occ) >= 3]
    repeated_tris.sort(key=lambda x: len(x[1]), reverse=True)
    print(f"Address trigrams occurring at least three times: {len(repeated_tris)}")
    for tri, occ in repeated_tris[:12]:
        distinct_raw = len({x[2] for x in occ})
        sample = "; ".join(f"{fol}[{loc}]='{rw}'" for fol, loc, rw in occ[:3])
        print(f"  {tri[0]} -> {tri[1]} -> {tri[2]} (total {len(occ)}, unique EVA forms: {distinct_raw}): {sample}")

    report = "\n".join(
        [
            "### Codec Entropy and Invariants",
            "",
            "| Level | Unique units | Entropy $H_1$ (bits) |",
            "| :--- | ---: | ---: |",
            f"| EVA words | {len(raw_words_cnt):,} | {entropy(raw_words_cnt):.4f} |",
            f"| Addresses (of 1,728) | {len(addr_1728_cnt):,} | {entropy(addr_1728_cnt):.4f} |",
            f"| Rosette nodes (of 216) | {len(node_216_cnt):,} | {entropy(node_216_cnt):.4f} |",
            "",
            "### Label and Repeated-Sequence Audit",
            "",
            "| Measure | Value |",
            "| :--- | ---: |",
            f"| Isolated labels (`@Lz`, `@Ln`, `@Lf`) | {len(marginal_labels):,} |",
            f"| Tokens in labels | {tot_lbl_tokens:,} |",
            f"| Unique addresses in labels | {len(label_addrs):,} |",
            f"| Overlap with top 20 frequent addresses | {overlap_with_top20:,} ({overlap_with_top20 / max(1, tot_lbl_tokens) * 100:.1f}%) |",
            f"| Repeated address trigrams (at least 3 occurrences) | {len(repeated_tris):,} |",
        ]
    )
    publish_report("BOOK_INVARIANTS", report, "BOOK_CIPHER_INVARIANTS.md")


if __name__ == "__main__":
    main()
