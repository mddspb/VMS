import re
import sys
import random
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Настоящий 20-буквенный латинский алфавит XV века (без нелатинских W, K, Z!)
R1_POOL = ["C", "P", "T", "S", "D", "M", "R", "V", "L", "N", "F", "G", "H", "B", "Q"]
R2_POOL = ["A", "E", "I", "O", "V", "L", "R", "N", "S"]
R4_POOL = ["T", "S", "M", "R", "N", "D", "C", "L", "X", "B", "P", "G"]

# Общелатинский словарь для настройки машины (без ботанической подгонки!)
GENERAL_LATIN = {
    "ET": 5.5, "IN": 5.5, "AD": 5.0, "DE": 5.0, "EX": 4.5, "AB": 4.5, "AC": 4.5, "AT": 4.5,
    "NON": 6.0, "NEC": 5.5, "EST": 6.0, "SVNT": 6.0, "ERIT": 6.0, "ESSE": 6.0, "SIT": 5.5,
    "PER": 5.5, "CVM": 5.5, "SINE": 6.0, "PRO": 5.5, "SVB": 5.5, "SVPER": 6.5, "CONTRA": 7.0,
    "QVI": 5.5, "QVAE": 6.0, "QVOD": 6.0, "QVE": 5.0, "QVIA": 6.0, "SED": 5.5, "VEL": 5.5,
    "AVT": 5.5, "ITEM": 6.5, "SIC": 5.5, "ITA": 5.5, "ENIM": 6.0, "AVTEM": 6.5,
    "OMNIS": 6.5, "OMNIA": 6.5, "ALIA": 6.0, "ALIVD": 6.5, "TOTA": 6.0, "TOTVM": 6.5,
    "DAT": 5.5, "DATVR": 6.5, "DICITVR": 7.0, "VIDETVR": 7.0, "HABET": 6.5, "FACIT": 6.5,
    "FIT": 5.5, "POTEST": 6.5, "DEBET": 6.5, "DEVS": 6.5, "DEI": 6.0, "DEO": 6.0,
    "NATVRA": 7.0, "VITA": 6.5, "VITAE": 7.0, "ARS": 6.0, "ARTIS": 7.0, "RES": 5.5, "REM": 5.5,
    "REI": 5.5, "PARS": 6.0, "MODO": 6.0, "ORDO": 6.0, "LOCO": 6.0, "DIES": 6.0, "DIE": 5.5,
    "VIS": 5.5, "VIRTVS": 7.0, "MINVS": 6.5, "MAGIS": 6.5, "BENE": 6.0, "CAPVT": 7.0, "CORPVS": 7.0
}

# Ботанико-фармацевтический словарь — подключается ТОЛЬКО при чтении ботанических листов!
BOTANY_EXTRA = {
    "HERBA": 7.5, "HERBAE": 8.0, "HERBAM": 8.0, "RADIX": 7.5, "RADICES": 8.5, "RADICE": 8.0,
    "FLOS": 7.0, "FLORES": 8.0, "FLORE": 7.5, "FOLIA": 7.5, "FOLIVM": 8.0, "FOLIIS": 8.0,
    "SEMEN": 7.5, "SEMINA": 8.0, "ARBOR": 7.5, "FRVCTVS": 8.0, "CORTEX": 7.5,
    "SVCCVS": 8.0, "SVCCO": 7.5, "OLEVM": 7.5, "OLEO": 7.0, "AQVA": 7.0, "AQVAE": 7.5,
    "VINVM": 7.5, "VINO": 7.0, "VINI": 7.0, "MEL": 7.0, "MELLIS": 8.0, "SAL": 7.0, "SALIS": 7.5,
    "TERRA": 7.0, "TERRAE": 7.5, "IGNIS": 7.0, "SOL": 6.5, "SOLIS": 7.5, "LVNA": 7.0,
    "VALET": 7.5, "PRODEST": 8.0, "SANAT": 7.5, "SOLVIT": 8.0, "MOVET": 7.0, "RECIPE": 8.0,
    "MISCE": 7.5, "COQVE": 7.5, "TERE": 7.0, "PONE": 7.0, "BIBAT": 7.5, "DATE": 7.0,
    "DOLOR": 7.5, "DOLOREM": 8.5, "MORBVS": 8.0, "FEBRIS": 8.0, "CVRA": 7.0, "VVLNVS": 8.0,
    "COR": 6.5, "VENTER": 8.0, "OCVLI": 7.5, "SANGVIS": 8.5, "CALIDA": 8.0, "FRIGIDA": 8.5,
    "HVMIDA": 8.0, "SICCA": 7.5, "CALOR": 7.5, "ALBA": 7.0, "NIGRA": 7.5, "RVBRA": 7.5,
    "VIRIDIS": 8.5, "DVLCE": 7.5, "AMARA": 7.5, "ROSA": 7.0, "RUTA": 7.0, "MENTA": 7.5,
    "SALVIA": 8.0, "MALVA": 7.5, "VIOLA": 7.5
}

LATIN_BIGRAMS = {
    "ET", "IN", "ER", "ES", "RE", "ON", "AT", "EN", "TI", "TE", "OR", "AL", "AR", "IS",
    "VS", "VM", "DE", "AD", "QV", "SE", "NT", "IT", "TA", "RA", "LA", "RO", "CO", "NE",
    "RI", "DI", "VE", "VI", "VA", "SO", "SA", "PA", "PE", "PO", "MA", "ME", "MI", "CA"
}

def decode_tok(r_tup, r1_map, r2_map, r4_map, s2, s4, mid):
    r1, r2, r3, r4 = r_tup
    c1 = r1_map[r1]
    c2 = r2_map[(r2 + s2 * r3) % 9]
    cmid = mid if (r3 == 1 and mid) else ""
    c4 = "" if r4 == 0 else r4_map[1 + ((r4 - 1 + s4 * r3) % 7)]
    return f"{c1}{c2}{cmid}{c4}"

def segment_text(text: str, lexicon: dict):
    n = len(text)
    dp = [-1e9] * (n + 1)
    back = [0] * (n + 1)
    dp[0] = 0.0
    for i in range(n):
        if dp[i] < -1e8:
            continue
        for L in range(2, min(10, n - i + 1)):
            sub = text[i:i+L]
            if sub in lexicon:
                val = dp[i] + lexicon[sub] * L
                if val > dp[i + L]:
                    dp[i + L], back[i + L] = val, i
        if dp[i] - 1.5 > dp[i + 1]:
            dp[i + 1], back[i + 1] = dp[i] - 1.5, i

    tokens, matched, hits, cur = [], 0, [], n
    while cur > 0:
        prev = back[cur]
        tok = text[prev:cur]
        if tok in lexicon:
            tokens.append(tok)
            matched += len(tok)
            if len(tok) >= 3:
                hits.append(tok)
        else:
            tokens.append(tok.lower())
        cur = prev
    tokens.reverse()
    return " ".join(tokens), matched, hits

def eval_streams(r1_map, r2_map, r4_map, s2, s4, mid, streams):
    tot, mat, bg, tri = 0, 0, 0, 0
    for seq in streams:
        s = "".join(decode_tok(r, r1_map, r2_map, r4_map, s2, s4, mid) for r in seq)
        L = len(s)
        if L < 4:
            continue
        tot += L
        for j in range(L - 1):
            if s[j:j+2] in LATIN_BIGRAMS:
                bg += 1
        for j in range(L - 2):
            if s[j] == s[j+1] == s[j+2]:
                tri += 1
        _, m, _ = segment_text(s, GENERAL_LATIN)
        mat += m
    return 0.0 if tot == 0 else (mat / tot) * 0.72 + (bg / tot) * 0.28 - (tri * 3.0) / tot

def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    streams, f1r_lines = [], []
    botany_folios = {"f2r": [], "f2v": [], "f3r": [], "f3v": [], "f4r": [], "f5r": []}

    with c_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_pattern.match(line.strip())
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue
            clean = re.sub(r"[.,]+", " ", re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw)))
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue
            seq = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    seq.append((w, tuple(int(x) for x in dec["code"].split("."))))
            if not seq:
                continue
            if len(seq) >= 5 and len(streams) < 130:
                streams.append([r for _, r in seq])
            if folio == "f1r" and len(f1r_lines) < 10:
                f1r_lines.append((locus, seq))
            if folio in botany_folios and len(botany_folios[folio]) < 8:
                botany_folios[folio].append((locus, seq))

    random.seed(1455)
    best = (-1.0, None, None, None, 0, 0, "")
    r3_choices = ["", "E", "I", "A", "T", "R"]

    for _ in range(18):
        r1 = [""] + random.sample(R1_POOL, 7)
        r2 = random.sample(R2_POOL, 9)
        r4 = [""] + random.sample(R4_POOL, 7)
        s2, s4, mid = random.randint(0, 8), random.randint(0, 6), random.choice(r3_choices)
        sc = eval_streams(r1, r2, r4, s2, s4, mid, streams)
        imp = True
        while imp:
            imp = False
            for cs2 in range(9):
                v = eval_streams(r1, r2, r4, cs2, s4, mid, streams)
                if v > sc + 1e-5: sc, s2, imp = v, cs2, True
            for cs4 in range(7):
                v = eval_streams(r1, r2, r4, s2, cs4, mid, streams)
                if v > sc + 1e-5: sc, s4, imp = v, cs4, True
            for cm in r3_choices:
                v = eval_streams(r1, r2, r4, s2, s4, cm, streams)
                if v > sc + 1e-5: sc, mid, imp = v, cm, True
            for i in range(1, 8):
                orig = r1[i]
                for c in R1_POOL:
                    if c in r1[1:] and c != orig: continue
                    r1[i] = c
                    v = eval_streams(r1, r2, r4, s2, s4, mid, streams)
                    if v > sc + 1e-5: sc, orig, imp = v, c, True
                    else: r1[i] = orig
            for i in range(9):
                orig = r2[i]
                for c in R2_POOL:
                    if c in r2 and c != orig: continue
                    r2[i] = c
                    v = eval_streams(r1, r2, r4, s2, s4, mid, streams)
                    if v > sc + 1e-5: sc, orig, imp = v, c, True
                    else: r2[i] = orig
            for i in range(1, 8):
                orig = r4[i]
                for c in R4_POOL:
                    if c in r4[1:] and c != orig: continue
                    r4[i] = c
                    v = eval_streams(r1, r2, r4, s2, s4, mid, streams)
                    if v > sc + 1e-5: sc, orig, imp = v, c, True
                    else: r4[i] = orig
        if sc > best[0]:
            best = (sc, list(r1), list(r2), list(r4), s2, s4, mid)

    bsc, r1_b, r2_b, r4_b, s2_b, s4_b, mid_b = best
    full_lexicon = {**GENERAL_LATIN, **BOTANY_EXTRA}

    print(f"=== ЛАТИНСКАЯ ВОЛЬВЕЛЛА XV ВЕКА (Индекс: {bsc:.4f}) ===")
    print(f"  R1: {r1_b} | R2: {r2_b} | R4: {r4_b} | s2=+{s2_b}, s4=+{s4_b}, mid='{mid_b}'\n")
    print("=== КОНТРОЛЬ: ВВЕДЕНИЕ f1r ===")
    for locus, seq in f1r_lines:
        syls = [decode_tok(r, r1_b, r2_b, r4_b, s2_b, s4_b, mid_b) for _, r in seq]
        seg, _, _ = segment_text("".join(syls), full_lexicon)
        print(f"  [{locus:6s}] {seg}")

    bot_hits = Counter()
    print("\n=== СЛЕПОЙ ТЕСТ БОТАНИКИ (f2r - f5r) ===")
    for folio in ["f2r", "f2v", "f3r", "f3v", "f4r", "f5r"]:
        print(f"\n--- Лист {folio} ---")
        for locus, seq in botany_folios[folio]:
            syls = [decode_tok(r, r1_b, r2_b, r4_b, s2_b, s4_b, mid_b) for _, r in seq]
            seg, _, hits = segment_text("".join(syls), full_lexicon)
            for h in hits:
                bot_hits[h] += 1
            print(f"  [{locus:6s}] {seg}")

    print("\n=== ТОП СЛОВ В БОТАНИЧЕСКОМ РАЗДЕЛЕ ===")
    for w, c in bot_hits.most_common(25):
        print(f"  {w:12s}: {c}")

if __name__ == "__main__":
    main()
