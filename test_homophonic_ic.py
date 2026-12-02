import re
import sys
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def compute_ic(symbols: list) -> float:
    n = len(symbols)
    if n < 2:
        return 0.0
    counts = Counter(symbols)
    num = sum(c * (c - 1) for c in counts.values())
    return num / (n * (n - 1))


def analyze_homophonic_ic(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    tokens = []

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
                tokens.append((w, is_new, is_new and starts_g and len(low) > 3, idx == len(words) - 1))
            if has_end:
                tokens.append(("__SOFT__", False, False, False))

    print(f"Всего токенов в потоке (транскрибер H): {len(tokens)}")
    print("Эталон случайного распределения (24 класса): IC = 0.0417")
    print("Эталон латинского / старо-итальянского текста: IC = 0.0725\n")

    for graph_mode in [False, True]:
        codec = RosetteVolvelleCodec(use_rosette_graph=graph_mode)
        node_stream = []
        skipped = 0

        for w, is_new, is_long_g, is_end in tokens:
            if w == "__SOFT__":
                codec.shift_soft()
                continue
            try:
                dec = codec.decode_word(w, is_new_entry=is_new, is_long_gallows=is_long_g, is_line_end=is_end)
                if not dec.get("is_control") and dec["node_id"] is not None:
                    node_stream.append(dec["node_id"])
            except ValueError:
                skipped += 1

        # Проекции 216 омофонов -> 24 класса букв (9 омофонов на букву)
        projections = {
            "P1_mod24 (шаг по сектору-букве)": [nid % 24 for nid in node_stream],
            "P2_div9  (9 омофонов подряд = 1 буква)": [nid // 9 for nid in node_stream],
            "P3_zone_sector (3 зоны x 8 секторов)": [nid % 24 for nid in node_stream],
            "P4_rosette_zone (9 розеток x 3 зоны = 27)": [nid // 8 for nid in node_stream],
            "P5_raw_216 (без свертки омофонов, шум=0.0046)": node_stream,
        }

        print(f"=== РЕЖИМ ГРАФА РОЗЕТОК: use_rosette_graph={graph_mode} (обработано={len(node_stream)}, пропущено={skipped}) ===")
        for name, sym_list in projections.items():
            ic_val = compute_ic(sym_list)
            print(f"  {name:46s} -> IC = {ic_val:.5f}")
        print()


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    analyze_homophonic_ic(p)
