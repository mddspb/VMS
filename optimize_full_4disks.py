import re
import sys
import random
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Общелатинский словарь XV века (без ботанической подгонки — для честного слепого теста ботаники позже!)
LATIN_LEXICON = {
    # Служебные слова, союзы, предлоги, местоимения
    "ET": 5.5, "IN": 5.5, "AD": 5.0, "DE": 5.0, "EX": 4.5, "AB": 4.5, "AC": 4.5, "AT": 4.5,
    "NON": 6.0, "NEC": 5.5, "NEQVE": 6.5, "NISI": 6.0, "NIHIL": 6.5, "NVLLA": 6.5,
    "EST": 6.0, "SVNT": 6.0, "ERIT": 6.0, "ERAT": 6.0, "ESSE": 6.0, "SIT": 5.5, "SINT": 6.0,
    "PER": 5.5, "CVM": 5.5, "SINE": 6.0, "PRO": 5.5, "PRAE": 6.0, "PROPTER": 7.0,
    "SVB": 5.5, "SVPER": 6.5, "SVPRA": 6.5, "INFRA": 6.5, "INTER": 6.5, "INTRA": 6.5,
    "ANTE": 6.0, "POST": 6.0, "CIRCA": 6.5, "CONTRA": 7.0, "SECVNDVM": 7.5,
    "QVI": 5.5, "QVAE": 6.0, "QVOD": 6.0, "QVEM": 6.0, "QVAM": 6.0, "QVO": 5.5, "QVA": 5.5,
    "QVIBVS": 7.0, "QVORVM": 7.0, "QVARVM": 7.0, "CVI": 5.5, "CVIVS": 6.5,
    "QVE": 5.0, "QVIA": 6.0, "QVONIAM": 7.0, "QVOMODO": 7.0, "QVALIS": 6.5, "QVANTVM": 7.0,
    "SED": 5.5, "VEL": 5.5, "AVT": 5.5, "SIVE": 6.0, "SEV": 5.5, "TAMEN": 6.5, "ERGO": 6.0,
    "IGITVR": 6.5, "ITAQVE": 6.5, "NAM": 5.5, "ENIM": 6.0, "AVTEM": 6.5, "VERO": 6.0,
    "ITEM": 6.5, "ITERUM": 6.5, "SIC": 5.5, "ITA": 5.5, "TAM": 5.5, "TVM": 5.5, "TVNC": 6.0,
    "NVNC": 6.0, "SEMPER": 6.5, "SAEPE": 6.0, "NVMQVAM": 7.0, "DVM": 5.5, "DONEC": 6.5,
    "VBI": 5.5, "VNDE": 6.0, "INDE": 6.0, "HIC": 5.5, "HAEC": 6.0, "HOC": 5.5, "HVIC": 6.0,
    "HVIVS": 6.5, "HIS": 5.5, "HOS": 5.5, "HAS": 5.5, "ILLE": 6.0, "ILLA": 6.0, "ILLVD": 6.5,
    "ILLI": 6.0, "ILLO": 6.0, "IPSE": 6.0, "IPSA": 6.0, "IPSVM": 6.5, "IDEM": 6.0, "EADEM": 6.5,
    "IS": 4.5, "EA": 4.5, "ID": 4.5, "EIVS": 6.0, "EI": 4.5, "EVM": 5.5, "EAM": 5.5,
    "EO": 4.5, "EORVM": 6.5, "EARVM": 6.5, "EIS": 5.5, "EOS": 5.5, "EAS": 5.5,
    "OMNIS": 6.5, "OMNE": 6.0, "OMNIA": 6.5, "OMNES": 6.5, "OMNIVM": 7.0, "OMNIBVS": 7.0,
    "ALIVS": 6.5, "ALIA": 6.0, "ALIVD": 6.5, "ALII": 6.0, "ALIOS": 6.5, "ALIQVIS": 7.0,
    "TOTA": 6.0, "TOTVS": 6.5, "TOTVM": 6.5, "TOTO": 6.0, "SOLVS": 6.5, "SOLA": 6.0, "SOLVM": 6.5,

    # Глаголы и научные обороты трактатов XV века
    "DAT": 5.5, "DANT": 6.0, "DARE": 6.0, "DATVR": 6.5, "DATA": 6.0, "DATVM": 6.5,
    "DICIT": 6.5, "DICVNT": 6.5, "DICERE": 6.5, "DICITVR": 7.0, "DICTA": 6.5, "DICTVM": 6.5,
    "VIDET": 6.5, "VIDENT": 6.5, "VIDERE": 6.5, "VIDETVR": 7.0, "VIDE": 6.0,
    "HABET": 6.5, "HABENT": 6.5, "HABERE": 6.5, "HABETVR": 7.0,
    "FACIT": 6.5, "FACIVNT": 7.0, "FACERE": 6.5, "FIT": 5.5, "FIVNT": 6.5, "FIERI": 6.5,
    "POTEST": 6.5, "POSSVNT": 7.0, "DEBET": 6.5, "DEBENT": 6.5, "OPORTET": 7.0,
    "MOVET": 6.5, "MOVETVR": 7.0, "AGIT": 6.0, "PATITVR": 7.0, "SEQVITVR": 7.5,
    "CONVENIT": 7.5, "PRODEST": 7.0, "VALET": 6.5, "NOCET": 6.5, "SANAT": 6.5,
    "SCIT": 6.0, "SCIRE": 6.5, "NOTAT": 6.5, "SIGNAT": 6.5, "OSTENDIT": 7.5,
    "PONIT": 6.5, "PONATVR": 7.0, "PONE": 6.0, "MISCE": 6.5, "RECIPE": 7.0, "CIPE": 6.0,

    # Базовые понятия натурфилософии, времени, числа и структуры
    "DEVS": 6.5, "DEI": 6.0, "DEO": 6.0, "DEVM": 6.5, "DOMINVS": 7.0,
    "NATVRA": 7.0, "NATVRAE": 7.5, "NATVRAM": 7.5, "MUNDVS": 7.0, "MVNDI": 6.5,
    "VITA": 6.5, "VITAE": 7.0, "VITAM": 7.0, "ANIMA": 6.5, "ANIMAE": 7.0, "SPIRITVS": 7.5,
    "CORPVS": 7.0, "CORPORIS": 7.5, "CORPORE": 7.5, "MATERIA": 7.0, "FORMA": 6.5,
    "ARS": 6.0, "ARTIS": 7.0, "ARTEM": 7.0, "ARTE": 6.5, "ARTES": 7.0,
    "RATIO": 6.5, "RATIONE": 7.0, "SCIENTIA": 7.5, "DOCTRINA": 7.5,
    "RES": 5.5, "REM": 5.5, "REI": 5.5, "RERVM": 6.5, "REBVS": 6.5,
    "PARS": 6.0, "PARTIS": 6.5, "PARTEM": 6.5, "PARTE": 6.5, "PARTES": 6.5,
    "MODVS": 6.5, "MODO": 6.0, "MODVM": 6.5, "MODIS": 6.5,
    "ORDO": 6.0, "ORDINE": 6.5, "LOCVS": 6.5, "LOCO": 6.0, "LOCVM": 6.5,
    "TEMPVS": 6.5, "TEMPORIS": 7.5, "TEMPORE": 7.0, "HORA": 6.0, "DIES": 6.0, "DIE": 5.5,
    "NOX": 6.0, "NOCTE": 6.5, "ANNVS": 6.5, "MENSIS": 6.5,
    "CAVSA": 6.5, "CAVSAE": 7.0, "FINIS": 6.5, "FINE": 6.0, "INITIVM": 7.0, "PRINCIPIVM": 8.0,
    "VIS": 5.5, "VIRES": 6.5, "VIRTVS": 7.0, "VIRTVTE": 7.5,
    "LVX": 6.0, "LVCIS": 6.5, "LVMEN": 6.5, "MOTVS": 6.5, "MOTV": 6.0,
    "CALOR": 6.5, "FRIGVS": 6.5, "HVMOR": 6.5, "SICCITAS": 7.5,
    "IGNIS": 6.5, "AER": 5.5, "AQVA": 6.5, "TERRA": 6.5, "SOL": 6.0, "LVNA": 6.5, "STELLA": 7.0,
    "BENE": 6.0, "MALE": 6.0, "MAGIS": 6.5, "MINVS": 6.5, "MAXIME": 7.0, "MINIME": 7.0,
    "MAGNVS": 6.5, "MAGNA": 6.5, "MAGNVM": 7.0, "PARVVS": 6.5, "PARVA": 6.5,
    "ALTUS": 6.5, "ALTA": 6.5, "ALTVM": 6.5, "ALTE": 6.0, "PROFVNDVS": 7.5,
    "PRIMVS": 6.5, "PRIMA": 6.5, "PRIMO": 6.5, "SECVNDVS": 7.5, "SECVNDO": 7.0,
    "TERTIVS": 7.0, "TERTIO": 6.5, "QVARTVS": 7.0, "QVARTO": 6.5,
    "VNVS": 6.0, "VNA": 6.0, "VNVM": 6.0, "DVO": 5.5, "TRES": 6.0, "QVATVOR": 7.0,
    "HOMO": 6.0, "HOMINIS": 7.0, "HOMINES": 7.0, "NOMEN": 6.5, "NOMINE": 7.0, "SIGNVM": 6.5
}

LATIN_BIGRAMS = {
    "ET", "IN", "ER", "ES", "RE", "ON", "AT", "EN", "TI", "TE",
    "OR", "AL", "AR", "IS", "VS", "VM", "DE", "AD", "QV", "SE",
    "NT", "IT", "TA", "RA", "LA", "RO", "CO", "NE", "RI", "DI",
    "VE", "VI", "VA", "SO", "SA", "PA", "PE", "PO", "MA", "ME",
    "MI", "CA", "CE", "CI", "CV", "LV", "NA", "NO", "LI", "LE"
}

# Строго непересекающиеся пулы: полный 21-буквенный латинский алфавит XV века без дублей!
R1_CONS_POOL = ["H", "F", "P", "B", "G", "Q", "C", "M"]          # 7 из 8 начальных согласных/придыханий
R2_NUC_POOL  = ["A", "E", "I", "O", "V", "L", "R", "N", "S"]     # все 9 гласных + сонорных ядра
R4_END_POOL  = ["T", "D", "X", "C", "M", "H", "G", "B", "P"]     # 7 конечных флексий (без дублей с R2!)


def decode_4disk_token(r_tup, r1_map, r2_map, r4_map, s2, s4, r3_mid):
    r1, r2, r3, r4 = r_tup
    c1 = r1_map[r1]
    # Полиалфавитный сдвиг диска R2 на s2*r3 шагов
    c2 = r2_map[(r2 + s2 * r3) % 9]
    # Средняя вставка диска R3 (если включена для режима r3 == 1)
    cmid = r3_mid if (r3 == 1 and r3_mid) else ""
    # Полиалфавитный сдвиг диска R4 по 7 рабочим слотам (0 остаётся пустым окном)
    if r4 == 0:
        c4 = ""
    else:
        c4 = r4_map[1 + ((r4 - 1 + s4 * r3) % 7)]
    return f"{c1}{c2}{cmid}{c4}"

def segment_latin_stream(text: str):
    n = len(text)
    dp = [-1e9] * (n + 1)
    back = [0] * (n + 1)
    dp[0] = 0.0

    for i in range(n):
        if dp[i] < -1e8:
            continue
        for L in range(2, min(11, n - i + 1)):
            sub = text[i:i+L]
            if sub in LATIN_LEXICON:
                val = dp[i] + LATIN_LEXICON[sub] * L
                if val > dp[i + L]:
                    dp[i + L] = val
                    back[i + L] = i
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

def eval_4disk_streams(r1_map, r2_map, r4_map, s2, s4, r3_mid, sample_streams):
    total_chars = 0
    matched_chars = 0
    bg_hits = 0
    triple_pen = 0
    for seq in sample_streams:
        s = "".join(decode_4disk_token(r, r1_map, r2_map, r4_map, s2, s4, r3_mid) for r in seq)
        L = len(s)
        if L < 4:
            continue
        total_chars += L
        for j in range(L - 1):
            if s[j:j+2] in LATIN_BIGRAMS:
                bg_hits += 1
        for j in range(L - 2):
            if s[j] == s[j+1] == s[j+2]:
                triple_pen += 1
        _, m_ch = segment_latin_stream(s)
        matched_chars += m_ch

    if total_chars == 0:
        return 0.0
    lex_cov = matched_chars / total_chars
    bg_rate = bg_hits / total_chars
    pen = (triple_pen * 3.0) / total_chars
    return lex_cov * 0.72 + bg_rate * 0.28 - pen

def run_full_4disk_optimizer(corpus_path: Path):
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
            if len(seq) >= 5 and len(all_streams) < 140:
                all_streams.append([r for _, r in seq])
            if folio == "f1r" and len(f1r_lines) < 16:
                f1r_lines.append((locus, seq))
            elif 75 <= f_num <= 84 and "L" in locus and len(baths_chains) < 20:
                baths_chains.append((folio, locus, seq))
            elif 70 <= f_num <= 73 and "Lz" in locus and len(zodiac_chains) < 20:
                zodiac_chains.append((folio, locus, seq))

    random.seed(1450)
    best_overall = (-1.0, None, None, None, 0, 0, "")
    r3_mid_choices = ["", "E", "I", "A", "T", "R"]

    for _ in range(20):
        r2_map = random.sample(R2_NUC_POOL, 9)
        rem_pool = [c for c in ["H", "F", "P", "B", "G", "Q", "C", "M", "T", "D", "X", "K", "Z", "W"] if c not in r2_map]
        random.shuffle(rem_pool)
        r1_map = [""] + rem_pool[:7]
        r4_map = [""] + rem_pool[7:14]
        s2 = random.randint(0, 8)
        s4 = random.randint(0, 6)
        r3_mid = random.choice(r3_mid_choices)
        cur_sc = eval_4disk_streams(r1_map, r2_map, r4_map, s2, s4, r3_mid, all_streams)

        improved = True
        while improved:
            improved = False
            for cand_s2 in range(9):
                sc = eval_4disk_streams(r1_map, r2_map, r4_map, cand_s2, s4, r3_mid, all_streams)
                if sc > cur_sc + 1e-5:
                    cur_sc, s2, improved = sc, cand_s2, True
            for cand_s4 in range(7):
                sc = eval_4disk_streams(r1_map, r2_map, r4_map, s2, cand_s4, r3_mid, all_streams)
                if sc > cur_sc + 1e-5:
                    cur_sc, s4, improved = sc, cand_s4, True
            for cand_mid in r3_mid_choices:
                sc = eval_4disk_streams(r1_map, r2_map, r4_map, s2, s4, cand_mid, all_streams)
                if sc > cur_sc + 1e-5:
                    cur_sc, r3_mid, improved = sc, cand_mid, True

            for idx in range(1, 8):
                orig = r1_map[idx]
                used = set(r1_map[1:]) | set(r2_map) | set(r4_map[1:])
                for cand in R1_CONS_POOL:
                    if cand in used and cand != orig:
                        continue
                    r1_map[idx] = cand
                    sc = eval_4disk_streams(r1_map, r2_map, r4_map, s2, s4, r3_mid, all_streams)
                    if sc > cur_sc + 1e-5:
                        cur_sc, orig, improved = sc, cand, True
                    else:
                        r1_map[idx] = orig

            for idx in range(9):
                orig = r2_map[idx]
                used = set(r1_map[1:]) | set(r2_map) | set(r4_map[1:])
                for cand in R2_NUC_POOL:
                    if cand in used and cand != orig:
                        continue
                    r2_map[idx] = cand
                    sc = eval_4disk_streams(r1_map, r2_map, r4_map, s2, s4, r3_mid, all_streams)
                    if sc > cur_sc + 1e-5:
                        cur_sc, orig, improved = sc, cand, True
                    else:
                        r2_map[idx] = orig

            for idx in range(1, 8):
                orig = r4_map[idx]
                used = set(r1_map[1:]) | set(r2_map) | set(r4_map[1:])
                for cand in R4_END_POOL:
                    if cand in used and cand != orig:
                        continue
                    r4_map[idx] = cand
                    sc = eval_4disk_streams(r1_map, r2_map, r4_map, s2, s4, r3_mid, all_streams)
                    if sc > cur_sc + 1e-5:
                        cur_sc, orig, improved = sc, cand, True
                    else:
                        r4_map[idx] = orig

        if cur_sc > best_overall[0]:
            best_overall = (cur_sc, list(r1_map), list(r2_map), list(r4_map), s2, s4, r3_mid)

    best_sc, r1_best, r2_best, r4_best, s2_b, s4_b, mid_b = best_overall
    total_latin_chars = sum(
        len(decode_4disk_token(r_tup, r1_best, r2_best, r4_best, s2_b, s4_b, mid_b)) * cnt
        for r_tup, cnt in tuple_weights.items()
    )

    print("=== ПОЛНАЯ 4-ДИСКОВАЯ ВОЛЬВЕЛЛА (R1 + R2 + R3-СДВИГ + R4) ===")
    print(f"Индекс связной латыни (словарь + биграммы - повторы): {best_sc:.4f}")
    print(f"Всего слов рукописи: {total_words} -> Открытый текст: {total_latin_chars} букв (~{total_latin_chars // 5} слов)")
    print(f"  Диск R1 (начало, 0..7): {r1_best}")
    print(f"  Диск R2 (ядро,   0..8): {r2_best}")
    print(f"  Диск R3 (режим,  0..2): сдвиг R2 = +{s2_b}, сдвиг R4 = +{s4_b}, вставка(r3=1) = '{mid_b}'")
    print(f"  Диск R4 (конец,  0..7): {r4_best}")

    print("\n=== 1. ПЕРВЫЕ 16 СТРОК f1r (ЗАГЛАВНЫМИ — СЛОВАРНЫЕ ЛАТИНСКИЕ СЛОВА) ===")
    for locus, seq in f1r_lines:
        syls = [decode_4disk_token(r, r1_best, r2_best, r4_best, s2_b, s4_b, mid_b) for _, r in seq]
        seg_text, _ = segment_latin_stream("".join(syls))
        print(f"  [{locus:6s}] {seg_text}")
        print(f"           поток : {'-'.join(syls)}")
        print(f"           ориг  : {' '.join(w for w, _ in seq)}\n")

    print("=== 2. ДЕВУШКИ-КЛАПАНЫ В БАССЕЙНАХ (f75v, метки L) ===")
    for folio, locus, seq in baths_chains:
        syls = [decode_4disk_token(r, r1_best, r2_best, r4_best, s2_b, s4_b, mid_b) for _, r in seq]
        seg_text, _ = segment_latin_stream("".join(syls))
        print(f"  {folio:6s} [{locus:6s}]: {seg_text:15s} | слоги: {'-'.join(syls):12s} <- ({' '.join(w for w, _ in seq)})")

    print("\n=== 3. НИМФЫ ЗОДИАКА (f70v2, метки Lz) ===")
    for folio, locus, seq in zodiac_chains:
        syls = [decode_4disk_token(r, r1_best, r2_best, r4_best, s2_b, s4_b, mid_b) for _, r in seq]
        seg_text, _ = segment_latin_stream("".join(syls))
        print(f"  {folio:6s} [{locus:6s}]: {seg_text:15s} | слоги: {'-'.join(syls):12s} <- ({' '.join(w for w, _ in seq)})")


if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    run_full_4disk_optimizer(c_path)
