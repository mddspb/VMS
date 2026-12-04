import re
import sys
import random
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

LATIN_BIGRAMS = {
    "ET": 3.0, "IN": 3.0, "ER": 2.5, "ES": 2.5, "RE": 2.5, "ON": 2.2,
    "AT": 2.2, "EN": 2.2, "TI": 2.2, "TE": 2.2, "OR": 2.5, "AL": 2.5,
    "AR": 2.5, "IS": 2.5, "VS": 2.8, "VM": 2.8, "DE": 2.5, "AD": 2.5,
    "QV": 3.0, "SE": 2.0, "NT": 2.2, "IT": 2.2, "TA": 2.0, "RA": 2.2,
    "LA": 2.0, "RO": 2.0, "CO": 2.2, "NE": 2.0, "RI": 2.2, "DI": 2.0,
    "VE": 2.0, "VI": 2.2, "VA": 2.0, "SO": 2.0, "SA": 2.0, "PA": 2.0,
    "PE": 2.2, "PO": 2.0, "MA": 2.0, "ME": 2.0, "MI": 2.0, "CA": 2.0,
    "CE": 2.0, "CI": 2.0, "CV": 2.2, "LV": 2.0, "NA": 2.0, "NO": 2.0
}

LATIN_TRIGRAMS = {
    "EST": 5.0, "NON": 5.0, "PER": 5.0, "CVM": 5.0, "QVI": 5.0, "QVE": 5.0,
    "SED": 4.5, "PRO": 4.5, "SVB": 4.5, "TER": 4.5, "CON": 4.5, "SOL": 5.0,
    "RES": 4.5, "VIT": 4.5, "AQV": 5.0, "HER": 4.5, "ORN": 4.0, "ENT": 4.5,
    "ANT": 4.5, "IVS": 4.5, "IVM": 4.5, "TIS": 4.5, "TVR": 5.0, "BVS": 4.5
}

R1_POOL = ["C", "P", "T", "S", "D", "F", "M", "L", "R", "V", "N", "G", "B", "Q", "A", "E", "I", "O"]
R2_POOL = ["A", "E", "I", "O", "V", "R", "L", "N", "S", "T", "C", "M", "D", "P"]
R4_POOL = ["S", "M", "R", "T", "E", "I", "O", "A", "N", "L", "V", "D", "C", "Q"]

def score_mapping(r1_map, r2_map, r4_map, tuple_weights):
    total_score = 0.0
    total_chars = 0
    for (r1, r2, r3, r4), w_cnt in tuple_weights.items():
        syl = f"{r1_map[r1]}{r2_map[r2]}{r4_map[r4]}"
        L = len(syl)
        if L == 0:
            continue
        total_chars += L * w_cnt
        sc = 0.0
        if L >= 2:
            for i in range(L - 1):
                bg = syl[i:i+2]
                if bg in LATIN_BIGRAMS:
                    sc += LATIN_BIGRAMS[bg]
                elif syl[i] == syl[i+1] and syl[i] not in "LSRNMTCP":
                    sc -= 3.0
        if L == 3 and syl in LATIN_TRIGRAMS:
            sc += LATIN_TRIGRAMS[syl]
        total_score += sc * w_cnt
    return total_score / max(total_chars, 1)

def run_optimization(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    tuple_weights = Counter()
    f1r_lines = []
    baths_chains = []
    zodiac_chains = []
    total_words = 0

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
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            seq = []
            for idx, w in enumerate(words):
                if idx == 0 or (75 <= f_num <= 84 and "L" in locus) or (70 <= f_num <= 73 and "Lz" in locus):
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    r_tup = tuple(int(x) for x in dec["code"].split("."))
                    tuple_weights[r_tup] += 1
                    total_words += 1
                    seq.append((w, r_tup))

            if not seq:
                continue
            if folio == "f1r" and len(f1r_lines) < 12:
                f1r_lines.append((locus, seq))
            elif 75 <= f_num <= 84 and "L" in locus and len(baths_chains) < 20:
                baths_chains.append((folio, locus, seq))
            elif 70 <= f_num <= 73 and "Lz" in locus and len(zodiac_chains) < 20:
                zodiac_chains.append((folio, locus, seq))

    random.seed(42)
    best_overall = (-1e9, None, None, None)

    for _ in range(30):
        r1_map = [""] + random.sample(R1_POOL, 7)
        r2_map = random.sample(R2_POOL, 9)
        r4_map = [""] + random.sample(R4_POOL, 7)
        cur_score = score_mapping(r1_map, r2_map, r4_map, tuple_weights)

        improved = True
        while improved:
            improved = False
            for idx in range(1, 8):
                orig = r1_map[idx]
                for cand in R1_POOL:
                    if cand in r1_map[1:] and cand != orig:
                        continue
                    r1_map[idx] = cand
                    sc = score_mapping(r1_map, r2_map, r4_map, tuple_weights)
                    if sc > cur_score + 1e-6:
                        cur_score = sc
                        orig = cand
                        improved = True
                    else:
                        r1_map[idx] = orig

            for idx in range(9):
                orig = r2_map[idx]
                for cand in R2_POOL:
                    if cand in r2_map and cand != orig:
                        continue
                    r2_map[idx] = cand
                    sc = score_mapping(r1_map, r2_map, r4_map, tuple_weights)
                    if sc > cur_score + 1e-6:
                        cur_score = sc
                        orig = cand
                        improved = True
                    else:
                        r2_map[idx] = orig

            for idx in range(1, 8):
                orig = r4_map[idx]
                for cand in R4_POOL:
                    if cand in r4_map[1:] and cand != orig:
                        continue
                    r4_map[idx] = cand
                    sc = score_mapping(r1_map, r2_map, r4_map, tuple_weights)
                    if sc > cur_score + 1e-6:
                        cur_score = sc
                        orig = cand
                        improved = True
                    else:
                        r4_map[idx] = orig

        if cur_score > best_overall[0]:
            best_overall = (cur_score, list(r1_map), list(r2_map), list(r4_map))

    best_sc, r1_best, r2_best, r4_best = best_overall
    total_latin_chars = sum(
        len(f"{r1_best[r1]}{r2_best[r2]}{r4_best[r4]}") * cnt
        for (r1, r2, r3, r4), cnt in tuple_weights.items()
    )

    print("=== ОПТИМАЛЬНАЯ РАЗМЕТКА 3 РАБОЧИХ КОЛЕЦ ВОЛЬВЕЛЛЫ (R1, R2, R4) ===")
    print(f"Индекс латинской читаемости: {best_sc:.4f}")
    print(f"Всего декодировано слов рукописи: {total_words}")
    print(f"Суммарный объем открытого латинского текста: {total_latin_chars} букв (~{total_latin_chars // 5} слов, коэф. сжатия ~{total_latin_chars / max(total_words,1):.2f} букв/слово)")
    print(f"  Диск R1 (0..7): {r1_best}")
    print(f"  Диск R2 (0..8): {r2_best}")
    print(f"  Диск R4 (0..7): {r4_best}")

    def decode_seq(seq):
        res = []
        for w, (r1, r2, r3, r4) in seq:
            syl = f"{r1_best[r1]}{r2_best[r2]}{r4_best[r4]}"
            res.append(syl if r3 != 1 else f"[{syl}]")
        return " ".join(res)

    print("\n=== 1. ПЕРВЫЕ 12 СТРОК РУКОПИСИ (f1r) В ДЕКОДИРОВАННОЙ ЛАТЫНИ ===")
    for locus, seq in f1r_lines:
        print(f"  [{locus:6s}] {decode_seq(seq)}")
        print(f"           (ориг: {' '.join(w for w, _ in seq)})")

    print("\n=== 2. ДЕВУШКИ-КЛАПАНЫ В БАССЕЙНАХ (f75r..f84v, метки L) ===")
    for folio, locus, seq in baths_chains:
        print(f"  {folio:6s} [{locus:6s}]: {decode_seq(seq)}   <- ({' '.join(w for w, _ in seq)})")

    print("\n=== 3. НИМФЫ ЗОДИАКА (f70v..f73v, метки Lz) ===")
    for folio, locus, seq in zodiac_chains:
        print(f"  {folio:6s} [{locus:6s}]: {decode_seq(seq)}   <- ({' '.join(w for w, _ in seq)})")

if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    run_optimization(c_path)
