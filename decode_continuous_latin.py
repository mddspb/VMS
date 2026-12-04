import re
import sys
import random
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Ядро частотного словаря средневековой латыни (травники, медицина, астрология, натурфилософия XV в.)
LATIN_LEXICON = {
    # Служебные слова, предлоги, союзы, местоимения (высокий вес)
    "ET": 5.5, "IN": 5.5, "AD": 5.0, "DE": 5.0, "EX": 4.5, "AB": 4.5,
    "NON": 6.0, "EST": 6.0, "SVNT": 6.0, "PER": 5.5, "CVM": 5.5, "SINE": 6.0,
    "QVI": 5.5, "QVAE": 6.0, "QVOD": 6.0, "QVE": 5.0, "SED": 5.5, "PRO": 5.5,
    "SVB": 5.5, "SVPER": 6.5, "INTER": 6.5, "ANTE": 6.0, "POST": 6.0,
    "ITEM": 6.5, "SIC": 5.5, "ITA": 5.5, "NAM": 5.5, "ENIM": 6.0, "AVTEM": 6.5,
    "VEL": 5.5, "AVT": 5.5, "NEC": 5.5, "NISI": 6.0, "DVM": 5.5, "CVI": 5.5,
    "EIVS": 6.0, "EORVM": 6.5, "OMNIS": 6.5, "OMNIA": 6.5, "ALIA": 6.0, "ALIAD": 6.0,
    "ALIVD": 6.5, "ALII": 6.0, "PARS": 6.5, "PARTES": 7.0, "MODO": 6.0, "MODVS": 6.5,
    "HIC": 5.5, "HAEC": 6.0, "HOC": 5.5, "ILLE": 6.0, "ILLA": 6.0, "ILLVD": 6.5,
    "IPSE": 6.0, "IPSA": 6.0, "IPSVM": 6.5, "TOTA": 6.0, "TOTVM": 6.5,
    "BENE": 6.0, "MALE": 6.0, "MAGIS": 6.5, "MINVS": 6.5, "PRIMO": 6.5, "SECVNDO": 7.5,

    # Натурфилософия, ботаника, алхимия, медицина, астрология
    "VITA": 7.0, "VITAE": 7.5, "VITAM": 7.5, "ARS": 6.5, "ARTIS": 7.5, "ARTEM": 7.5,
    "RES": 6.0, "REM": 6.0, "RERVM": 7.0, "NATVRA": 7.5, "NATVRAE": 8.0,
    "TERRA": 7.0, "TERRAE": 7.5, "TERRAM": 7.5, "AQVA": 7.0, "AQVAE": 7.5, "AQVAM": 7.5,
    "IGNIS": 7.0, "IGNE": 6.5, "IGNEM": 7.0, "AER": 6.0, "AERIS": 7.0,
    "SOL": 6.5, "SOLIS": 7.0, "SOLEM": 7.0, "LVNA": 7.0, "LVNAE": 7.5, "LVNAM": 7.5,
    "STELLA": 7.5, "STELLAE": 8.0, "CAELVM": 7.5, "CAELI": 7.0, "MUNDVS": 7.5,
    "HERBA": 7.0, "HERBAE": 7.5, "HERBAM": 7.5, "RADIX": 7.0, "RADICES": 8.0,
    "FLOS": 6.5, "FLORES": 7.5, "FOLIA": 7.0, "FOLIVM": 7.5, "SEMEN": 7.0, "SEMINA": 7.5,
    "ARBOR": 7.0, "FRVCTVS": 7.5, "CORTEX": 7.0, "SVCCVS": 7.5, "OLEVM": 7.0,
    "VINVM": 7.0, "VINI": 6.5, "MEL": 6.5, "MELLIS": 7.5, "SAL": 6.5, "SALIS": 7.0,
    "CORPVS": 7.5, "CORPORIS": 8.5, "SANGVIS": 8.0, "CAPVT": 7.0, "COR": 6.0,
    "MANVS": 7.0, "PES": 6.0, "PEDES": 7.0, "OCVLI": 7.0, "VENTER": 7.5, "VENA": 6.5, "VENAE": 7.0,
    "MORBVS": 7.5, "DOLOR": 7.0, "FEBRIS": 7.5, "CVRA": 6.5, "REMEDIVM": 8.5,
    "CALOR": 7.0, "CALIDA": 7.5, "FRIGIDA": 8.0, "HVMIDA": 7.5, "SICCA": 7.0,
    "DIES": 6.5, "DIE": 6.0, "NOX": 6.5, "NOCTE": 7.0, "HORA": 6.5, "ANNVS": 7.0, "MENSIS": 7.5,
    "PRIMVS": 7.5, "SECVNDVS": 8.5, "TERTIVS": 8.0, "QVARTVS": 8.0,
    "VALET": 7.0, "PRODEST": 8.0, "SANAT": 7.0, "SOLVIT": 7.5, "MOVET": 7.0,
    "FACIT": 7.0, "HABET": 7.0, "DICIT": 7.0, "VIDE": 6.5, "CIPE": 6.5, "RECIPE": 7.5,
    "MISCE": 7.0, "COQVE": 7.0, "TERE": 6.5, "PONE": 6.5, "DATE": 6.5, "BIBAT": 7.0,
    "Nomen": 7.0, "NOMEN": 7.0, "SIGNVM": 7.5, "GRADVS": 7.5, "LOCVS": 7.0, "VAS": 6.5, "VASE": 7.0,
    "ALBA": 6.5, "ALBVM": 7.0, "NIGRA": 7.0, "RVBRA": 7.0, "VIRIDIS": 8.0,
    "DVLCE": 7.0, "AMARA": 7.0, "ACVTA": 7.0, "FORTIS": 7.5, "LEVIS": 7.0, "GRAVIS": 7.5,
    "MATER": 7.0, "PATER": 7.0, "FILIVS": 7.5, "HOMO": 6.5, "HOMINIS": 8.0,
    "DEVS": 6.5, "DEI": 6.0, "DEO": 6.0, "ANIMA": 7.0, "SPIRITVS": 8.5,
    "RATIO": 7.0, "ORDO": 6.5, "FINIS": 7.0, "INITIVM": 8.0, "CAVSA": 7.0,
    "VNUM": 6.5, "DVO": 6.0, "TRES": 6.5, "QVATVOR": 8.0, "QVINQVE": 8.0, "SEX": 6.0, "SEPTEM": 7.5
}

LATIN_BIGRAMS = {
    "ET", "IN", "ER", "ES", "RE", "ON", "AT", "EN", "TI", "TE",
    "OR", "AL", "AR", "IS", "VS", "VM", "DE", "AD", "QV", "SE",
    "NT", "IT", "TA", "RA", "LA", "RO", "CO", "NE", "RI", "DI",
    "VE", "VI", "VA", "SO", "SA", "PA", "PE", "PO", "MA", "ME",
    "MI", "CA", "CE", "CI", "CV", "LV", "NA", "NO", "LI", "LE"
}

# Специализированные фонетические пулы для 3 колец вольвеллы
R1_CONS_POOL = ["C", "P", "T", "S", "D", "M", "R", "V", "L", "N", "F", "G", "Q"]
R2_NUC_POOL  = ["A", "E", "I", "O", "V", "R", "L", "N", "S", "T", "M", "C"]
R4_END_POOL  = ["S", "M", "T", "R", "N", "L", "E", "I", "A", "D", "C", "O"]

def segment_latin_stream(text: str):
    """Сегментирует непрерывную строку латинских букв на слова по словарю методом Витерби."""
    n = len(text)
    dp = [-1e9] * (n + 1)
    back = [0] * (n + 1)
    dp[0] = 0.0

    for i in range(n):
        if dp[i] < -1e8:
            continue
        # Пробуем слова длиной от 2 до 9 букв
        for L in range(2, min(10, n - i + 1)):
            sub = text[i:i+L]
            if sub in LATIN_LEXICON:
                val = dp[i] + LATIN_LEXICON[sub] * L
                if val > dp[i + L]:
                    dp[i + L] = val
                    back[i + L] = i
        # Шаг 1 символа (неизвестная буква / остаток) со штрафом
        if dp[i] - 1.5 > dp[i + 1]:
            dp[i + 1] = dp[i] - 1.5
            back[i + 1] = i

    tokens = []
    matched_chars = 0
    cur = n
    while cur > 0:
        prev = back[cur]
        tok = text[prev:cur]
        if tok in LATIN_LEXICON:
            tokens.append(tok)
            matched_chars += len(tok)
        else:
            tokens.append(tok.lower())
        cur = prev
    tokens.reverse()
    return " ".join(tokens), matched_chars

def eval_continuous_lines(r1_map, r2_map, r4_map, sample_streams):
    total_chars = 0
    matched_chars = 0
    bg_hits = 0
    for seq in sample_streams:
        s = "".join(f"{r1_map[r1]}{r2_map[r2]}{r4_map[r4]}" for r1, r2, _, r4 in seq)
        L = len(s)
        if L < 4:
            continue
        total_chars += L
        for j in range(L - 1):
            if s[j:j+2] in LATIN_BIGRAMS:
                bg_hits += 1
        _, m_ch = segment_latin_stream(s)
        matched_chars += m_ch

    if total_chars == 0:
        return 0.0
    lex_cov = matched_chars / total_chars
    bg_rate = bg_hits / total_chars
    return lex_cov * 0.70 + bg_rate * 0.30

def run_continuous_decoder(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    all_streams = []
    f1r_lines = []
    baths_chains = []
    zodiac_chains = []
    tuple_weights = Counter()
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
            if len(seq) >= 5 and len(all_streams) < 120:
                all_streams.append([r for _, r in seq])
            if folio == "f1r" and len(f1r_lines) < 16:
                f1r_lines.append((locus, seq))
            elif 75 <= f_num <= 84 and "L" in locus and len(baths_chains) < 20:
                baths_chains.append((folio, locus, seq))
            elif 70 <= f_num <= 73 and "Lz" in locus and len(zodiac_chains) < 20:
                zodiac_chains.append((folio, locus, seq))

    random.seed(1420)
    best_overall = (-1.0, None, None, None)

    for _ in range(18):
        r1_map = [""] + random.sample(R1_CONS_POOL, 7)
        r2_map = random.sample(R2_NUC_POOL, 9)
        r4_map = [""] + random.sample(R4_END_POOL, 7)
        cur_sc = eval_continuous_lines(r1_map, r2_map, r4_map, all_streams)

        improved = True
        while improved:
            improved = False
            for idx in range(1, 8):
                orig = r1_map[idx]
                for cand in R1_CONS_POOL:
                    if cand in r1_map[1:] and cand != orig:
                        continue
                    r1_map[idx] = cand
                    sc = eval_continuous_lines(r1_map, r2_map, r4_map, all_streams)
                    if sc > cur_sc + 1e-5:
                        cur_sc = sc
                        orig = cand
                        improved = True
                    else:
                        r1_map[idx] = orig

            for idx in range(9):
                orig = r2_map[idx]
                for cand in R2_NUC_POOL:
                    if cand in r2_map and cand != orig:
                        continue
                    r2_map[idx] = cand
                    sc = eval_continuous_lines(r1_map, r2_map, r4_map, all_streams)
                    if sc > cur_sc + 1e-5:
                        cur_sc = sc
                        orig = cand
                        improved = True
                    else:
                        r2_map[idx] = orig

            for idx in range(1, 8):
                orig = r4_map[idx]
                for cand in R4_END_POOL:
                    if cand in r4_map[1:] and cand != orig:
                        continue
                    r4_map[idx] = cand
                    sc = eval_continuous_lines(r1_map, r2_map, r4_map, all_streams)
                    if sc > cur_sc + 1e-5:
                        cur_sc = sc
                        orig = cand
                        improved = True
                    else:
                        r4_map[idx] = orig

        if cur_sc > best_overall[0]:
            best_overall = (cur_sc, list(r1_map), list(r2_map), list(r4_map))

    best_sc, r1_best, r2_best, r4_best = best_overall
    total_latin_chars = sum(
        len(f"{r1_best[r1]}{r2_best[r2]}{r4_best[r4]}") * cnt
        for (r1, r2, _, r4), cnt in tuple_weights.items()
    )

    print("=== ДЕШИФРОВКА НЕПРЕРЫВНОГО ЛАТИНСКОГО ТЕКСТА (ВОЛЬВЕЛЛА R1 + R2 + R4) ===")
    print(f"Покрытие словарём средневековой латыни + биграммы: {best_sc:.4f}")
    print(f"Всего слов рукописи: {total_words} -> Открытый текст: {total_latin_chars} букв (~{total_latin_chars // 5} слов)")
    print(f"  Диск R1 (начало, 0..7): {r1_best}")
    print(f"  Диск R2 (ядро,   0..8): {r2_best}")
    print(f"  Диск R4 (конец,  0..7): {r4_best}")

    print("\n=== 1. ПЕРВЫЕ 16 СТРОК f1r (ЗАГЛАВНЫМИ — СЛОВАРНЫЕ ЛАТИНСКИЕ СЛОВА) ===")
    for locus, seq in f1r_lines:
        syls = [f"{r1_best[r1]}{r2_best[r2]}{r4_best[r4]}" for _, (r1, r2, _, r4) in seq]
        stream = "".join(syls)
        seg_text, _ = segment_latin_stream(stream)
        print(f"  [{locus:6s}] {seg_text}")
        print(f"           поток : {'-'.join(syls)}")
        print(f"           ориг  : {' '.join(w for w, _ in seq)}\n")

    print("=== 2. ДЕВУШКИ-КЛАПАНЫ В БАССЕЙНАХ (f75v, метки L) ===")
    for folio, locus, seq in baths_chains:
        syls = [f"{r1_best[r1]}{r2_best[r2]}{r4_best[r4]}" for _, (r1, r2, _, r4) in seq]
        seg_text, _ = segment_latin_stream("".join(syls))
        print(f"  {folio:6s} [{locus:6s}]: {seg_text:15s} | слоги: {'-'.join(syls):12s} <- ({' '.join(w for w, _ in seq)})")

    print("\n=== 3. НИМФЫ ЗОДИАКА (f70v2, метки Lz) ===")
    for folio, locus, seq in zodiac_chains:
        syls = [f"{r1_best[r1]}{r2_best[r2]}{r4_best[r4]}" for _, (r1, r2, _, r4) in seq]
        seg_text, _ = segment_latin_stream("".join(syls))
        print(f"  {folio:6s} [{locus:6s}]: {seg_text:15s} | слоги: {'-'.join(syls):12s} <- ({' '.join(w for w, _ in seq)})")


if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    run_continuous_decoder(c_path)

