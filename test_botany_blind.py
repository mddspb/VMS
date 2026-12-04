import re
import sys
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Замороженная конфигурация 4-дисковой вольвеллы из предыдущего шага
R1_BEST = ['', 'R', 'S', 'T', 'D', 'C', 'M', 'N']
R2_BEST = ['E', 'I', 'A', 'N', 'S', 'R', 'T', 'O', 'V']
R4_BEST = ['', 'A', 'I', 'T', 'O', 'E', 'S', 'D']
S2_BEST = 7
S4_BEST = 0
MID_BEST = 'E'

# Общелатинский + ботанико-фармацевтический словарь XV века (для слепого теста)
BOTANY_LEXICON = {
    # Общелатинские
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
    "VIS": 5.5, "VIRTVS": 7.0, "MINVS": 6.5, "MAGIS": 6.5, "BENE": 6.0,

    # Ботаника, фармакология и медицина (слепой тест!)
    "HERBA": 7.5, "HERBAE": 8.0, "HERBAM": 8.0, "RADIX": 7.5, "RADICES": 8.5, "RADICE": 8.0,
    "FLOS": 7.0, "FLORES": 8.0, "FLORE": 7.5, "FOLIA": 7.5, "FOLIVM": 8.0, "FOLIIS": 8.0,
    "SEMEN": 7.5, "SEMINA": 8.0, "ARBOR": 7.5, "FRVCTVS": 8.0, "CORTEX": 7.5,
    "SVCCVS": 8.0, "SVCCO": 7.5, "OLEVM": 7.5, "OLEO": 7.0, "AQVA": 7.0, "AQVAE": 7.5,
    "VINVM": 7.5, "VINO": 7.0, "VINI": 7.0, "MEL": 7.0, "MELLIS": 8.0, "SAL": 7.0, "SALIS": 7.5,
    "TERRA": 7.0, "TERRAE": 7.5, "IGNIS": 7.0, "SOL": 6.5, "SOLIS": 7.5, "LVNA": 7.0,
    "VALET": 7.5, "PRODEST": 8.0, "SANAT": 7.5, "SOLVIT": 8.0, "MOVET": 7.0, "RECIPE": 8.0,
    "MISCE": 7.5, "COQVE": 7.5, "TERE": 7.0, "PONE": 7.0, "BIBAT": 7.5, "DATE": 7.0,
    "DOLOR": 7.5, "DOLOREM": 8.5, "MORBVS": 8.0, "FEBRIS": 8.0, "CVRA": 7.0, "VVLNVS": 8.0,
    "CAPVT": 7.5, "COR": 6.5, "VENTER": 8.0, "OCVLI": 7.5, "SANGVIS": 8.5, "CORPVS": 7.5,
    "CALIDA": 8.0, "FRIGIDA": 8.5, "HVMIDA": 8.0, "SICCA": 7.5, "CALOR": 7.5,
    "ALBA": 7.0, "NIGRA": 7.5, "RVBRA": 7.5, "VIRIDIS": 8.5, "DVLCE": 7.5, "AMARA": 7.5,
    "ROSA": 7.0, "RUTA": 7.0, "MENTA": 7.5, "SALVIA": 8.0, "MALVA": 7.5, "VIOLA": 7.5
}

def decode_4disk_token(r_tup):
    r1, r2, r3, r4 = r_tup
    c1 = R1_BEST[r1]
    c2 = R2_BEST[(r2 + S2_BEST * r3) % 9]
    cmid = MID_BEST if (r3 == 1 and MID_BEST) else ""
    c4 = "" if r4 == 0 else R4_BEST[1 + ((r4 - 1 + S4_BEST * r3) % 7)]
    return f"{c1}{c2}{cmid}{c4}"

def segment_stream(text: str):
    n = len(text)
    dp = [-1e9] * (n + 1)
    back = [0] * (n + 1)
    dp[0] = 0.0
    for i in range(n):
        if dp[i] < -1e8:
            continue
        for L in range(2, min(10, n - i + 1)):
            sub = text[i:i+L]
            if sub in BOTANY_LEXICON:
                val = dp[i] + BOTANY_LEXICON[sub] * L
                if val > dp[i + L]:
                    dp[i + L], back[i + L] = val, i
        if dp[i] - 1.5 > dp[i + 1]:
            dp[i + 1], back[i + 1] = dp[i] - 1.5, i

    tokens, found_words, cur = [], [], n
    while cur > 0:
        prev = back[cur]
        tok = text[prev:cur]
        if tok in BOTANY_LEXICON:
            tokens.append(tok)
            if len(tok) >= 3:
                found_words.append(tok)
        else:
            tokens.append(tok.lower())
        cur = prev
    tokens.reverse()
    return " ".join(tokens), found_words

def run_botany_test(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    target_folios = {"f2r", "f2v", "f3r", "f3v", "f4r", "f5r"}

    folio_lines = {f: [] for f in target_folios}
    botany_hits = Counter()

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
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
                    r_tup = tuple(int(x) for x in dec["code"].split("."))
                    seq.append((w, r_tup))

            if folio in target_folios and seq:
                syls = [decode_4disk_token(r) for _, r in seq]
                seg_text, hits = segment_stream("".join(syls))
                for h in hits:
                    botany_hits[h] += 1
                folio_lines[folio].append((locus, seg_text, "-".join(syls), " ".join(w for w, _ in seq)))

    print("=== СЛЕПОЙ БОТАНИЧЕСКИЙ ТЕСТ (f2r - f5r) НА ЗАМОРОЖЕННОЙ МАШИНЕ ===")
    print("Топ найденных латинских слов (длина >= 3) в ботаническом разделе:")
    for word, cnt in botany_hits.most_common(30):
        print(f"  {word:12s}: {cnt}")

    for folio in ["f2r", "f2v", "f3r", "f3v", "f4r", "f5r"]:
        print(f"\n=== ЛИСТ {folio} (первые 8 строк) ===")
        for locus, seg_text, syl_str, orig_str in folio_lines[folio][:8]:
            print(f"  [{locus:6s}] {seg_text}")
            print(f"           поток: {syl_str}")

if __name__ == "__main__":
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    run_botany_test(c_path)
