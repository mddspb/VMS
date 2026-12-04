import re
import sys
import math
import random
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Эталонный латинский корпус натурфилософии и гербариев XV века (для извлечения 4-грамм и словаря)
REFERENCE_LATIN_CORPUS = """
IN PRINCIPIO NATVRA RERVM OMNIVM PER VIRTVTEM DEI ET ORDINEM CAELESTEM MOVETVR
OMNIS HERBA ET OMNIS RADIX HABET PROPRIAM VIRTVTEM IN CORPORE HVMANO
QVANDO SOL INTRAT IN SIGNVM ARIETIS TVNC TERRA APERITVR ET HERBAE CRESCVNT
RECIPE RADICEM HVIVS HERBAE ET TERE CVM VINO ALBO VEL CVM AQVA FONTIS
VALET CONTRA DOLOREM CAPITIS ET CONTRA FEBRIM ET SANAT VVLNERA ANTIQVA
FOLIA EIVS SVNT VIRIDIA ET FLORES ALBI VEL RVBEI IN TEMPORE AESTATIS
SVCCVS HERBAE MIXTVS CVM MELLE ET OLEO PRODEST OCVLIS ET STOMACHO
DEBET COLLIGI IN DIE IOVIS VEL IN HORA SOLIS LVNA CRESCENTE
SIC DICITVR IN LIBRO DE VIRTVTIBVS HERBARVM ET DE NATVRA ANIMALIVM
POTEST DARI IN POTV CONTRA VENENVM ET CONTRA OMNEM INFIRMITATEM CORPORIS
SPIRITVS VITALIS PER SANGVINEM ET CALOREM NATVRALEM CONSERVAT VITAM
AQVA VITAE DISTILLATA PER IGNEM LENTVM HABET MAXIMAM POTENTIAM
SECVNDVM ARTEM MEDICINAE OMNIS MORBVS CVRATVR PER CONTRARIVM SVVM
"""

def build_latin_ngram_model(text: str):
    clean = re.sub(r"[^A-Z]", "", text.upper())
    n4 = Counter(clean[i:i+4] for i in range(len(clean) - 3))
    n3 = Counter(clean[i:i+3] for i in range(len(clean) - 2))
    tot4 = sum(n4.values())
    tot3 = sum(n3.values())
    # Логарифмические вероятности 4-грамм с отступом на 3-граммы
    logp4 = {k: math.log((v + 0.5) / tot4) for k, v in n4.items()}
    logp3 = {k: math.log((v + 0.5) / tot3) for k, v in n3.items()}
    floor = math.log(0.05 / tot4)
    return logp4, logp3, floor

LOGP4, LOGP3, FLOOR_LOGP = build_latin_ngram_model(REFERENCE_LATIN_CORPUS)

# Богатый словарь латинских словоформ XV века (длинные слова получают прогрессивный вес!)
LATIN_WORDS = {
    # 2-3 буквы (умеренный вес, чтобы не забивали длинные слова)
    "ET": 2.2, "IN": 2.2, "AD": 2.0, "DE": 2.0, "EX": 1.8, "AB": 1.8, "AC": 1.8,
    "NON": 3.0, "NEC": 2.8, "EST": 3.2, "SIT": 2.8, "PER": 3.0, "CVM": 3.0, "PRO": 2.8,
    "SVB": 2.8, "QVI": 3.0, "QVO": 2.8, "QVA": 2.8, "CVI": 2.8, "SED": 3.0, "VEL": 2.8,
    "AVT": 2.8, "SIC": 3.0, "ITA": 2.8, "NAM": 2.8, "TVM": 2.8, "VBI": 2.8, "HIC": 2.8,
    "HOC": 2.8, "HIS": 2.8, "EOS": 2.8, "EIS": 2.8, "DAT": 3.0, "FIT": 2.8, "DEI": 3.2,
    "DEO": 3.2, "ARS": 3.0, "RES": 3.0, "REM": 3.0, "REI": 3.0, "DIE": 3.0, "VIS": 3.0,
    "LVX": 3.0, "AER": 2.8, "SOL": 3.0, "MEL": 3.0, "SAL": 3.0, "COR": 2.8, "FLOS": 4.8,

    # 4-9 букв (высокий вес за целые латинские лексемы!)
    "SVNT": 4.8, "ERIT": 4.5, "ESSE": 4.5, "SINT": 4.5, "SINE": 4.5, "PRAE": 4.5,
    "QVAE": 4.8, "QVOD": 4.8, "QVEM": 4.5, "QVAM": 4.5, "QVIA": 4.8, "QVE": 3.2,
    "SIVE": 4.5, "ERGO": 4.5, "ENIM": 4.5, "VERO": 4.5, "ITEM": 4.8, "TVNC": 4.5,
    "NVNC": 4.5, "VNDE": 4.5, "INDE": 4.5, "HAEC": 4.8, "HVIC": 4.5, "ILLE": 4.5,
    "ILLA": 4.5, "IPSE": 4.5, "IPSA": 4.5, "IDEM": 4.5, "EIVS": 4.8, "OMNE": 4.8,
    "ALIA": 4.5, "TOTA": 4.8, "SOLA": 4.5, "DANT": 4.5, "DARE": 4.5, "DATA": 4.5,
    "VIDE": 4.5, "AGIT": 4.5, "DEVS": 4.8, "DEVM": 4.8, "VITA": 5.0, "ARTE": 4.8,
    "PARS": 4.8, "MODO": 4.8, "ORDO": 4.8, "LOCO": 4.8, "DIES": 4.8, "FINE": 4.5,
    "MOTV": 4.5, "AQVA": 5.2, "LVNA": 4.8, "BENE": 4.5, "MALE": 4.5, "ALTA": 4.5,
    "OMNIS": 6.2, "OMNIA": 6.5, "OMNES": 6.2, "ALIVS": 6.0, "ALIVD": 6.0, "TOTVS": 6.0,
    "TOTVM": 6.2, "DATVR": 6.5, "DATVM": 6.2, "DICIT": 6.2, "VIDET": 6.2, "HABET": 6.5,
    "FACIT": 6.5, "FIVNT": 6.2, "DEBET": 6.5, "MOVET": 6.2, "VALET": 6.8, "SANAT": 6.8,
    "NOTAT": 6.0, "PONIT": 6.0, "MISCE": 6.5, "COQVE": 6.5, "TERE": 5.0, "PONE": 5.0,
    "VITAE": 6.5, "VITAM": 6.5, "ANIMA": 6.5, "FORMA": 6.2, "ARTIS": 6.5, "ARTEM": 6.5,
    "RATIO": 6.5, "RERVM": 6.5, "PARTE": 6.2, "MODVS": 6.2, "MODVM": 6.2, "LOCVS": 6.2,
    "CAVSA": 6.5, "FINIS": 6.2, "VIRES": 6.2, "LVCIS": 6.2, "LVMEN": 6.2, "MOTVS": 6.2,
    "CALOR": 6.5, "HVMOR": 6.5, "IGNIS": 6.5, "AQVAE": 6.5, "AQVAM": 6.5, "TERRA": 6.5,
    "VINVM": 6.8, "VINO": 5.2, "VINI": 5.2, "OLEVM": 6.8, "OLEO": 5.2, "SALIS": 6.2,
    "HERBA": 7.2, "RADIX": 7.2, "FOLIA": 7.2, "SEMEN": 7.0, "ARBOR": 6.8, "DOLOR": 7.0,
    "CAPVT": 6.8, "OCVLI": 6.8, "ALBA": 5.2, "NIGRA": 6.5, "RVBRA": 6.5, "DVLCE": 6.5,
    "AMARA": 6.5, "ROSA": 5.2, "RVTA": 5.2, "MENTA": 6.5, "MALVA": 6.5, "VIOLA": 6.5,
    "MAGIS": 6.2, "MINVS": 6.2, "PRIMO": 6.2, "PRIMVS": 7.5, "NATVRA": 7.8, "CORPVS": 7.8,
    "TEMPVS": 7.5, "VIRTVS": 7.8, "POTEST": 7.5, "HABENT": 7.5, "FACIVNT": 8.2,
    "DICITVR": 8.5, "VIDETVR": 8.5, "SEQVITVR": 9.0, "PRODEST": 8.2, "RECIPE": 8.0,
    "HERBAE": 8.2, "HERBAM": 8.2, "RADICE": 8.2, "FLORES": 8.2, "FOLIVM": 8.2,
    "SEMINA": 8.2, "SVCCVS": 8.2, "MELLIS": 8.0, "TERRAE": 7.8, "FEBRIS": 8.2,
    "VENTER": 8.0, "CALIDA": 8.2, "FRIGIDA": 9.0, "HVMIDA": 8.2, "SICCA": 7.0,
    "CONTRA": 7.8, "INTER": 7.0, "SVPER": 7.0, "TAMEN": 7.0, "IGITVR": 7.8,
    "AVTEM": 7.2, "SEMPER": 7.8, "OMNIVM": 7.8, "PRINCIPIO": 9.5, "SPIRITVS": 9.0,
    "MATERIA": 8.8, "SCIENTIA": 8.8, "RATIONE": 8.5, "TEMPORE": 8.5, "SANGVIS": 8.8,
    "DOLOREM": 8.8, "VIRIDIS": 8.8, "SALVIA": 8.0, "CORPORIS": 9.0, "CORPORE": 8.5
}

# Свободный латинский алфавит XV века (без нелатинских W, K, Z)
R1_POOL = ["C", "P", "T", "S", "D", "M", "R", "V", "L", "N", "F", "G", "H", "B", "Q"]
R2_POOL = ["E", "I", "A", "O", "V", "R", "L", "N", "S", "T", "M", "C"]
R4_POOL = ["T", "S", "M", "R", "N", "D", "C", "L", "E", "I", "A", "X", "B"]

def decode_tok(r_tup, r1_map, r2_map, r4_map, s2, s4, mid):
    r1, r2, r3, r4 = r_tup
    c1 = r1_map[r1]
    c2 = r2_map[(r2 + s2 * r3) % 9]
    cmid = mid if (r3 == 1 and mid) else ""
    c4 = "" if r4 == 0 else r4_map[1 + ((r4 - 1 + s4 * r3) % 7)]
    return f"{c1}{c2}{cmid}{c4}"

def segment_phrase(text: str):
    n = len(text)
    dp = [-1e9] * (n + 1)
    back = [0] * (n + 1)
    is_word = [False] * (n + 1)
    dp[0] = 0.0

    for i in range(n):
        if dp[i] < -1e8:
            continue
        # Бонус за непрерывную цепочку двух словарных слов подряд!
        chain_bonus = 2.5 if is_word[i] else 0.0
        for L in range(2, min(11, n - i + 1)):
            sub = text[i:i+L]
            if sub in LATIN_WORDS:
                val = dp[i] + LATIN_WORDS[sub] * (1.0 + 0.15 * L) + chain_bonus
                if val > dp[i + L]:
                    dp[i + L] = val
                    back[i + L] = i
                    is_word[i + L] = True
        if dp[i] - 2.0 > dp[i + 1]:
            dp[i + 1] = dp[i] - 2.0
            back[i + 1] = i
            is_word[i + 1] = False

    tokens, matched_chars, long_words, chained_pairs, cur = [], 0, 0, 0, n
    prev_was_word = False
    while cur > 0:
        prev = back[cur]
        tok = text[prev:cur]
        if tok in LATIN_WORDS:
            tokens.append(tok)
            matched_chars += len(tok)
            if len(tok) >= 4:
                long_words += 1
            if prev_was_word:
                chained_pairs += 1
            prev_was_word = True
        else:
            tokens.append(tok.lower())
            prev_was_word = False
        cur = prev
    tokens.reverse()
    return " ".join(tokens), matched_chars, long_words, chained_pairs

def eval_sentence_quality(r1_map, r2_map, r4_map, s2, s4, mid, streams):
    tot_ch, mat_ch, long_w, chains, ng_sum, tri = 0, 0, 0, 0, 0.0, 0
    for seq in streams:
        s = "".join(decode_tok(r, r1_map, r2_map, r4_map, s2, s4, mid) for r in seq)
        L = len(s)
        if L < 5:
            continue
        tot_ch += L
        for j in range(L - 3):
            g4 = s[j:j+4]
            if g4 in LOGP4:
                ng_sum += LOGP4[g4]
            elif g4[:3] in LOGP3:
                ng_sum += LOGP3[g4[:3]] - 1.2
            else:
                ng_sum += FLOOR_LOGP
        for j in range(L - 2):
            if s[j] == s[j+1] == s[j+2]:
                tri += 1
        _, m, lw, ch = segment_phrase(s)
        mat_ch += m
        long_w += lw
        chains += ch

    if tot_ch == 0:
        return -1e9
    lex_ratio = mat_ch / tot_ch
    chain_bonus = (chains * 2.2 + long_w * 1.8) / tot_ch
    ng_norm = (ng_sum / tot_ch + 8.0) / 8.0  # нормализованный 4-граммный лог-скор
    tri_pen = (tri * 3.5) / tot_ch
    return lex_ratio * 0.45 + chain_bonus * 0.35 + ng_norm * 0.20 - tri_pen

def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    streams, f1r_lines, bot_lines = [], [], []
    with c_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_pattern.match(line.strip())
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue
            clean = re.sub(
                r"[.,]+",
                " ",
                re.sub(
                    r"\[([^:\]]+):[^\]]+\]",
                    r"\1",
                    re.sub(r"<[^>]*>|\{[^}]*\}", "", raw),
                ),
            )
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue
            seq = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(
                        w,
                        is_new_entry=(idx == 0),
                        is_line_end=(idx == len(words) - 1),
                    )
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    seq.append((w, tuple(int(x) for x in dec["code"].split("."))))
            if not seq:
                continue
            if len(seq) >= 6 and len(streams) < 150:
                streams.append([r for _, r in seq])
            if folio == "f1r" and len(f1r_lines) < 16:
                f1r_lines.append((locus, seq))
            if folio in ("f2r", "f2v", "f3r") and len(bot_lines) < 18:
                bot_lines.append((folio, locus, seq))

    random.seed(1452)
    best = (-1e9, None, None, None, 0, 0, "")
    r3_choices = ["", "E", "I", "A", "T", "R"]

    for _ in range(30):
        r1 = [""] + random.sample(R1_POOL, 7)
        r2 = random.sample(R2_POOL, 9)
        r4 = [""] + random.sample(R4_POOL, 7)
        s2, s4, mid = random.randint(0, 8), random.randint(0, 6), random.choice(r3_choices)
        sc = eval_sentence_quality(r1, r2, r4, s2, s4, mid, streams)
        imp = True
        while imp:
            imp = False
            for cs2 in range(9):
                v = eval_sentence_quality(r1, r2, r4, cs2, s4, mid, streams)
                if v > sc + 1e-5:
                    sc, s2, imp = v, cs2, True
            for cs4 in range(7):
                v = eval_sentence_quality(r1, r2, r4, s2, cs4, mid, streams)
                if v > sc + 1e-5:
                    sc, s4, imp = v, cs4, True
            for cm in r3_choices:
                v = eval_sentence_quality(r1, r2, r4, s2, s4, cm, streams)
                if v > sc + 1e-5:
                    sc, mid, imp = v, cm, True
            for i in range(1, 8):
                orig = r1[i]
                for c in R1_POOL:
                    if c in r1[1:] and c != orig:
                        continue
                    r1[i] = c
                    v = eval_sentence_quality(r1, r2, r4, s2, s4, mid, streams)
                    if v > sc + 1e-5:
                        sc, orig, imp = v, c, True
                    else:
                        r1[i] = orig
            for i in range(9):
                orig = r2[i]
                for c in R2_POOL:
                    if c in r2 and c != orig:
                        continue
                    r2[i] = c
                    v = eval_sentence_quality(r1, r2, r4, s2, s4, mid, streams)
                    if v > sc + 1e-5:
                        sc, orig, imp = v, c, True
                    else:
                        r2[i] = orig
            for i in range(1, 8):
                orig = r4[i]
                for c in R4_POOL:
                    if c in r4[1:] and c != orig:
                        continue
                    r4[i] = c
                    v = eval_sentence_quality(r1, r2, r4, s2, s4, mid, streams)
                    if v > sc + 1e-5:
                        sc, orig, imp = v, c, True
                    else:
                        r4[i] = orig
        if sc > best[0]:
            best = (sc, list(r1), list(r2), list(r4), s2, s4, mid)

    bsc, r1_b, r2_b, r4_b, s2_b, s4_b, mid_b = best
    print(f"=== ОПТИМИЗАТОР СВЯЗНЫХ ЛАТИНСКИХ СТРОК (Скор: {bsc:.4f}) ===")
    print(f"  R1: {r1_b}")
    print(f"  R2: {r2_b}")
    print(f"  R3: s2=+{s2_b}, s4=+{s4_b}, mid='{mid_b}'")
    print(f"  R4: {r4_b}\n")

    print("=== 1. ВВЕДЕНИЕ f1r (СВЯЗНЫЕ ЦЕПОЧКИ СЛОВ) ===")
    for locus, seq in f1r_lines:
        syls = [decode_tok(r, r1_b, r2_b, r4_b, s2_b, s4_b, mid_b) for _, r in seq]
        seg, _, _, _ = segment_phrase("".join(syls))
        print(f"  [{locus:6s}] {seg}")

    print("\n=== 2. ПЕРВЫЕ СТРОКИ БОТАНИКИ (f2r - f3r) ===")
    for folio, locus, seq in bot_lines:
        syls = [decode_tok(r, r1_b, r2_b, r4_b, s2_b, s4_b, mid_b) for _, r in seq]
        seg, _, _, _ = segment_phrase("".join(syls))
        print(f"  {folio:4s} [{locus:6s}] {seg}")


if __name__ == "__main__":
    main()

