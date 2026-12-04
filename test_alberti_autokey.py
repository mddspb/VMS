import re
import sys
import random
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

LATIN_LEXICON = {
    "ET": 5.5, "IN": 5.5, "AD": 5.0, "DE": 5.0, "EX": 4.5, "AB": 4.5, "AC": 4.5, "AT": 4.5,
    "NON": 6.0, "NEC": 5.5, "NEQVE": 6.5, "NISI": 6.0, "NIHIL": 6.5, "NVLLA": 6.5,
    "EST": 6.0, "SVNT": 6.0, "ERIT": 6.0, "ERAT": 6.0, "ESSE": 6.0, "SIT": 5.5, "SINT": 6.0,
    "PER": 5.5, "CVM": 5.5, "SINE": 6.0, "PRO": 5.5, "PRAE": 6.0, "PROPTER": 7.0,
    "SVB": 5.5, "SVPER": 6.5, "SVPRA": 6.5, "INFRA": 6.5, "INTER": 6.5, "INTRA": 6.5,
    "ANTE": 6.0, "POST": 6.0, "CIRCA": 6.5, "CONTRA": 7.0, "SECVNDVM": 7.5,
    "QVI": 5.5, "QVAE": 6.0, "QVOD": 6.0, "QVEM": 6.0, "QVAM": 6.0, "QVO": 5.5, "QVA": 5.5,
    "QVIBVS": 7.0, "QVORVM": 7.0, "CVI": 5.5, "CVIVS": 6.5, "QVE": 5.0, "QVIA": 6.0,
    "SED": 5.5, "VEL": 5.5, "AVT": 5.5, "SIVE": 6.0, "TAMEN": 6.5, "ERGO": 6.0,
    "IGITVR": 6.5, "NAM": 5.5, "ENIM": 6.0, "AVTEM": 6.5, "VERO": 6.0, "ITEM": 6.5,
    "SIC": 5.5, "ITA": 5.5, "TAM": 5.5, "TVM": 5.5, "TVNC": 6.0, "NVNC": 6.0,
    "SEMPER": 6.5, "SAEPE": 6.0, "DVM": 5.5, "DONEC": 6.5, "VBI": 5.5, "VNDE": 6.0, "INDE": 6.0,
    "HIC": 5.5, "HAEC": 6.0, "HOC": 5.5, "HVIC": 6.0, "HIS": 5.5, "ILLE": 6.0, "ILLA": 6.0,
    "ILLVD": 6.5, "IPSE": 6.0, "IPSA": 6.0, "IPSVM": 6.5, "IDEM": 6.0, "IS": 4.5, "EA": 4.5,
    "ID": 4.5, "EIVS": 6.0, "EI": 4.5, "EVM": 5.5, "EAM": 5.5, "EO": 4.5, "EORVM": 6.5,
    "OMNIS": 6.5, "OMNE": 6.0, "OMNIA": 6.5, "OMNES": 6.5, "ALIVS": 6.5, "ALIA": 6.0, "ALIVD": 6.5,
    "TOTA": 6.0, "TOTVS": 6.5, "TOTVM": 6.5, "SOLVS": 6.5, "SOLA": 6.0, "SOLVM": 6.5,
    "DAT": 5.5, "DANT": 6.0, "DARE": 6.0, "DATVR": 6.5, "DATA": 6.0, "DATVM": 6.5,
    "DICIT": 6.5, "DICITVR": 7.0, "VIDET": 6.5, "VIDETVR": 7.0, "VIDE": 6.0,
    "HABET": 6.5, "HABENT": 6.5, "FACIT": 6.5, "FIT": 5.5, "FIVNT": 6.5, "POTEST": 6.5,
    "DEBET": 6.5, "MOVET": 6.5, "AGIT": 6.0, "SEQVITVR": 7.5, "VALET": 6.5, "SANAT": 6.5,
    "DEVS": 6.5, "DEI": 6.0, "DEO": 6.0, "DEVM": 6.5, "NATVRA": 7.0, "NATVRAE": 7.5,
    "VITA": 6.5, "VITAE": 7.0, "VITAM": 7.0, "ANIMA": 6.5, "SPIRITVS": 7.5, "CORPVS": 7.0,
    "ARS": 6.0, "ARTIS": 7.0, "ARTEM": 7.0, "ARTE": 6.5, "RATIO": 6.5, "RES": 5.5, "REM": 5.5,
    "REI": 5.5, "RERVM": 6.5, "PARS": 6.0, "PARTEM": 6.5, "MODVS": 6.5, "MODO": 6.0,
    "ORDO": 6.0, "LOCVS": 6.5, "LOCO": 6.0, "TEMPVS": 6.5, "TEMPORE": 7.0, "DIES": 6.0, "DIE": 5.5,
    "CAVSA": 6.5, "FINIS": 6.5, "VIS": 5.5, "VIRTVS": 7.0, "LVX": 6.0, "MOTVS": 6.5,
    "IGNIS": 6.5, "AER": 5.5, "AQVA": 6.5, "TERRA": 6.5, "SOL": 6.0, "LVNA": 6.5,
    "BENE": 6.0, "MALE": 6.0, "MAGIS": 6.5, "MINVS": 6.5, "ALTA": 6.5, "PRIMVS": 6.5, "PRIMO": 6.5
}

LATIN_BIGRAMS = {
    "ET", "IN", "ER", "ES", "RE", "ON", "AT", "EN", "TI", "TE", "OR", "AL", "AR", "IS",
    "VS", "VM", "DE", "AD", "QV", "SE", "NT", "IT", "TA", "RA", "LA", "RO", "CO", "NE",
    "RI", "DI", "VE", "VI", "VA", "SO", "SA", "PA", "PE", "PO", "MA", "ME", "MI", "CA"
}

R1_POOL = ["C", "P", "T", "S", "D", "M", "R", "V", "L", "N", "F", "G", "Q"]
R2_POOL = ["A", "E", "I", "O", "V", "R", "L", "N", "S", "T", "M", "C"]
R4_POOL = ["S", "M", "T", "R", "N", "L", "E", "I", "A", "D", "C", "O"]

def decode_line_autokey(seq_r, mode, r1_map, r2_map, r4_map, s2, s4, r3_mid):
    syls = []
    prev_r2, prev_r4, acc_r2 = 0, 0, 0
    for idx, (r1, r2, r3, r4) in enumerate(seq_r):
        acc_r2 = (acc_r2 + r2) % 9
        if mode == "MODE_0_STATIC":
            eff_r2 = (r2 + s2 * r3) % 9
        elif mode == "MODE_1_PREV_R2":
            eff_r2 = (r2 + prev_r2 + s2 * r3) % 9
        elif mode == "MODE_2_PREV_R4":
            eff_r2 = (r2 + prev_r4 + s2 * r3) % 9
        elif mode == "MODE_3_CUMULATIVE_SUM":
            eff_r2 = (acc_r2 + s2 * r3) % 9
        else:  # MODE_4_STEP_INDEX
            eff_r2 = (r2 + idx + s2 * r3) % 9

        c1 = r1_map[r1]
        c2 = r2_map[eff_r2]
        cmid = r3_mid if (r3 == 1 and r3_mid) else ""
        c4 = "" if r4 == 0 else r4_map[1 + ((r4 - 1 + s4 * r3) % 7)]
        syls.append(f"{c1}{c2}{cmid}{c4}")
        prev_r2, prev_r4 = r2, r4
    return syls

def segment_latin(text: str):
    n = len(text)
    dp = [-1e9] * (n + 1)
    back = [0] * (n + 1)
    dp[0] = 0.0
    for i in range(n):
        if dp[i] < -1e8:
            continue
        for L in range(2, min(10, n - i + 1)):
            sub = text[i:i+L]
            if sub in LATIN_LEXICON:
                val = dp[i] + LATIN_LEXICON[sub] * L
                if val > dp[i + L]:
                    dp[i + L], back[i + L] = val, i
        if dp[i] - 1.5 > dp[i + 1]:
            dp[i + 1], back[i + 1] = dp[i] - 1.5, i

    tokens, matched, cur = [], 0, n
    while cur > 0:
        prev = back[cur]
        tok = text[prev:cur]
        if tok in LATIN_LEXICON:
            tokens.append(tok)
            matched += len(tok)
        else:
            tokens.append(tok.lower())
        cur = prev
    tokens.reverse()
    return " ".join(tokens), matched

def eval_mode(mode, r1_map, r2_map, r4_map, s2, s4, r3_mid, streams):
    tot_ch, mat_ch, bg_hits, tri_pen = 0, 0, 0, 0
    for seq in streams:
        s = "".join(decode_line_autokey(seq, mode, r1_map, r2_map, r4_map, s2, s4, r3_mid))
        L = len(s)
        if L < 4:
            continue
        tot_ch += L
        for j in range(L - 1):
            if s[j:j+2] in LATIN_BIGRAMS:
                bg_hits += 1
        for j in range(L - 2):
            if s[j] == s[j+1] == s[j+2]:
                tri_pen += 1
        _, m = segment_latin(s)
        mat_ch += m
    if tot_ch == 0:
        return 0.0
    return (mat_ch / tot_ch) * 0.72 + (bg_hits / tot_ch) * 0.28 - (tri_pen * 3.0) / tot_ch

def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    streams, f1r_lines = [], []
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
            if len(seq) >= 5 and len(streams) < 120:
                streams.append([r for _, r in seq])
            if folio == "f1r" and len(f1r_lines) < 12:
                f1r_lines.append((locus, seq))

    modes = ["MODE_0_STATIC", "MODE_1_PREV_R2", "MODE_2_PREV_R4", "MODE_3_CUMULATIVE_SUM", "MODE_4_STEP_INDEX"]
    r3_choices = ["", "E", "I", "A", "T", "R"]
    random.seed(1467)

    print("=== СРАВНЕНИЕ 5 РЕЖИМОВ АВТОКЛЮЧА АЛЬБЕРТИ НА 4-ДИСКОВОЙ ВОЛЬВЕЛЛЕ ===")
    best_global = (-1.0, None)

    for mode in modes:
        best_m = (-1.0, None)
        for _ in range(12):
            r1 = [""] + random.sample(R1_POOL, 7)
            r2 = random.sample(R2_POOL, 9)
            r4 = [""] + random.sample(R4_POOL, 7)
            s2, s4, mid = random.randint(0, 8), random.randint(0, 6), random.choice(r3_choices)
            sc = eval_mode(mode, r1, r2, r4, s2, s4, mid, streams)
            imp = True
            while imp:
                imp = False
                for cs2 in range(9):
                    v = eval_mode(mode, r1, r2, r4, cs2, s4, mid, streams)
                    if v > sc + 1e-5: sc, s2, imp = v, cs2, True
                for cs4 in range(7):
                    v = eval_mode(mode, r1, r2, r4, s2, cs4, mid, streams)
                    if v > sc + 1e-5: sc, s4, imp = v, cs4, True
                for cm in r3_choices:
                    v = eval_mode(mode, r1, r2, r4, s2, s4, cm, streams)
                    if v > sc + 1e-5: sc, mid, imp = v, cm, True
                for i in range(1, 8):
                    orig = r1[i]
                    for c in R1_POOL:
                        if c in r1[1:] and c != orig: continue
                        r1[i] = c
                        v = eval_mode(mode, r1, r2, r4, s2, s4, mid, streams)
                        if v > sc + 1e-5: sc, orig, imp = v, c, True
                        else: r1[i] = orig
                for i in range(9):
                    orig = r2[i]
                    for c in R2_POOL:
                        if c in r2 and c != orig: continue
                        r2[i] = c
                        v = eval_mode(mode, r1, r2, r4, s2, s4, mid, streams)
                        if v > sc + 1e-5: sc, orig, imp = v, c, True
                        else: r2[i] = orig
                for i in range(1, 8):
                    orig = r4[i]
                    for c in R4_POOL:
                        if c in r4[1:] and c != orig: continue
                        r4[i] = c
                        v = eval_mode(mode, r1, r2, r4, s2, s4, mid, streams)
                        if v > sc + 1e-5: sc, orig, imp = v, c, True
                        else: r4[i] = orig
            if sc > best_m[0]:
                best_m = (sc, (mode, list(r1), list(r2), list(r4), s2, s4, mid))
        print(f"  {mode:24s} -> Индекс латыни: {best_m[0]:.4f}")
        if best_m[0] > best_global[0]:
            best_global = best_m

    g_sc, (g_mode, r1_b, r2_b, r4_b, s2_b, s4_b, mid_b) = best_global
    print(f"\n=== ПОБЕДИТЕЛЬ: {g_mode} (Индекс: {g_sc:.4f}) ===")
    print(f"  R1: {r1_b} | R2: {r2_b} | R4: {r4_b} | s2=+{s2_b}, s4=+{s4_b}, mid='{mid_b}'\n")

    for locus, seq in f1r_lines:
        syls = decode_line_autokey([r for _, r in seq], g_mode, r1_b, r2_b, r4_b, s2_b, s4_b, mid_b)
        seg, _ = segment_latin("".join(syls))
        print(f"  [{locus:6s}] {seg}")
        print(f"           поток: {'-'.join(syls)}")


if __name__ == "__main__":
    main()
