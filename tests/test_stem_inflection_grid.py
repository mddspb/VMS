import re
import sys
import random
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# 72 элемента наборного поля 9x8:
# (основа, тип: 'IND' = неизменяемое слово, 'N1' = 1 скл. -a, 'N2' = 2 скл. -us/-um, 'N3' = 3 скл., 'V' = глагол)
LEXEMES_72 = [
    # 24 неизменяемых служебных слова (предлоги, союзы, связки)
    ("ET", "IND"), ("IN", "IND"), ("AD", "IND"), ("DE", "IND"),
    ("EX", "IND"), ("AB", "IND"), ("PER", "IND"), ("CVM", "IND"),
    ("PRO", "IND"), ("SVB", "IND"), ("CONTRA", "IND"), ("INTER", "IND"),
    ("NON", "IND"), ("NEC", "IND"), ("SED", "IND"), ("VEL", "IND"),
    ("SIC", "IND"), ("ITEM", "IND"), ("QVIA", "IND"), ("ERGO", "IND"),
    ("ENIM", "IND"), ("AVTEM", "IND"), ("TAMEN", "IND"), ("SEMPER", "IND"),

    # 12 глаголов (спрягаются через вольвеллу: -et, -at, -it, -ent, -ant, -tur)
    ("EST", "IND"), ("SVNT", "IND"), ("SIT", "IND"), ("ESSE", "IND"),
    ("HAB", "V2"), ("VAL", "V2"), ("DEB", "V2"), ("MOV", "V2"),
    ("SAN", "V1"), ("DAT", "IND"), ("FAC", "V3"), ("POTEST", "IND"),

    # 18 натурфилософских и общих основ (склоняются по падежам через вольвеллу!)
    ("NATVR", "N1"), ("VIT", "N1"), ("ANIM", "N1"), ("TERR", "N1"),
    ("AQV", "N1"), ("LVN", "N1"), ("CAUS", "N1"), ("FORM", "N1"),
    ("DE", "N2"), ("MOD", "N2"), ("LOC", "N2"), ("ORDIN", "N3"),
    ("VIRTVT", "N3"), ("CORPOR", "N3"), ("ART", "N3"), ("TEMPOR", "N3"),
    ("IGN", "N3"), ("SOL", "N3"), ("OMN", "N3"), ("RERVM", "IND"),

    # 18 ботанико-фармацевтических основ (слепой тест на f2r-f3v!)
    ("HERB", "N1"), ("RADIC", "N3"), ("FOLI", "N2"), ("FLOR", "N3"),
    ("SEMIN", "N3"), ("ARBOR", "N3"), ("SVCC", "N2"), ("OLE", "N2"),
    ("VIN", "N2"), ("MELL", "N3"), ("SAL", "N3"), ("DOLOR", "N3"),
    ("MORB", "N2"), ("FEBR", "N3"), ("CAPIT", "N3"), ("OCVL", "N2"),
    ("CALID", "N1"), ("FRIGID", "N1")
]

# Таблица латинских флексий по каналу вольвеллы R1 (0..7)
ENDINGS = {
    "N1": ["A", "AE", "AM", "A", "AE", "IS", "AS", "ARVM"],
    "N2": ["VS", "I", "O", "VM", "O", "ORVM", "IS", "A"],
    "N3": ["", "IS", "I", "EM", "E", "ES", "VM", "IBVS"],
    "V1": ["AT", "ANT", "ET", "ENT", "ATVR", "ARE", "ATA", "ATVM"],
    "V2": ["ET", "ENT", "EAT", "EANT", "ETVR", "ERE", "ITA", "ITVM"],
    "V3": ["IT", "VNT", "AT", "ANT", "ITVR", "ERE", "TA", "TVM"],
}

PREPOSITIONS = {"IN", "AD", "DE", "EX", "AB", "PER", "CVM", "PRO", "SVB", "CONTRA", "INTER"}
CONJUNCTIONS = {"ET", "NEC", "SED", "VEL", "QVIA", "ERGO", "ENIM", "AVTEM", "TAMEN"}
VERBS_SET = {"EST", "SVNT", "SIT", "ESSE", "DAT", "POTEST"}

def inflect_lexeme(lex_tuple, r1, r3):
    stem, kind = lex_tuple
    if kind == "IND":
        return stem
    idx = (r1 + r3 * 2) % 8
    end = ENDINGS[kind][idx]
    # Особый случай 3-го склонения с нулевым окончанием (номинатив)
    if kind == "N3" and end == "":
        nom_map = {
            "RADIC": "RADIX", "FLOR": "FLOS", "SEMIN": "SEMEN", "ARBOR": "ARBOR",
            "MELL": "MEL", "SAL": "SAL", "DOLOR": "DOLOR", "FEBR": "FEBRIS",
            "CAPIT": "CAPVT", "VIRTVT": "VIRTVS", "CORPOR": "CORPVS", "ART": "ARS",
            "TEMPOR": "TEMPVS", "IGN": "IGNIS", "SOL": "SOL", "ORDIN": "ORDO", "OMN": "OMNIS"
        }
        return nom_map.get(stem, stem)
    return f"{stem}{end}"

def word_pos(lex_tuple):
    stem, kind = lex_tuple
    if stem in PREPOSITIONS:
        return "PREP"
    if stem in CONJUNCTIONS:
        return "CONJ"
    if stem in VERBS_SET or kind.startswith("V"):
        return "VERB"
    return "NOUN"

def decode_sentence(seq, grid, r3_shift):
    words, tags = [], []
    for r1, r2, r3, r4 in seq:
        eff_r2 = (r2 + r3 * r3_shift) % 9
        eff_r4 = (r4 + r3) % 8
        lex = grid[eff_r2 * 8 + eff_r4]
        words.append(inflect_lexeme(lex, r1, r3))
        tags.append(word_pos(lex))
    return words, tags

def eval_syntax_coherence(grid, r3_shift, streams):
    """Оцениваем синтаксическую правильность латинских фраз (предлог+имя, имя+глагол, без повторов)."""
    score = 0.0
    total_pairs = 0
    for seq in streams:
        words, tags = decode_sentence(seq, grid, r3_shift)
        for i in range(len(words) - 1):
            total_pairs += 1
            w1, w2 = words[i], words[i+1]
            t1, t2 = tags[i], tags[i+1]

            # Штраф за два одинаковых слова подряд (например, IN IN или EST EST)
            if w1 == w2:
                score -= 2.5
                continue

            # Грамматически верные латинские связки:
            if t1 == "PREP" and t2 == "NOUN":      # IN AQVA, AD DOLOREM, PER VIRTVTEM
                score += 2.2
            elif t1 == "NOUN" and t2 == "VERB":    # NATVRA EST, VIRTVS HABET
                score += 1.8
            elif t1 == "VERB" and t2 == "NOUN":    # HABET VIRTVTEM, SANAT DOLOREM
                score += 1.6
            elif t1 == "NOUN" and t2 == "NOUN":    # NATVRA RERVM, VIRTVS DEI
                score += 1.2
            elif t1 == "CONJ" and t2 in ("NOUN", "VERB", "PREP"):  # ET IN, ET HABET
                score += 1.3
            elif t1 == "NOUN" and t2 == "CONJ":    # NATVRA ET...
                score += 1.2
            elif t1 == "PREP" and t2 == "PREP":    # запрещённый стык двух предлогов подряд!
                score -= 2.0
            elif t1 == "CONJ" and t2 == "CONJ":    # запрещённый стык двух союзов подряд!
                score -= 1.8

    return 0.0 if total_pairs == 0 else score / total_pairs

def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    train_streams, f1r_lines, bot_lines = [], [], []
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

            f_num = int(re.search(r"\d+", folio).group())
            if (folio == "f1r" or f_num >= 57) and len(seq) >= 5 and len(train_streams) < 120:
                train_streams.append([r for _, r in seq])
            if folio == "f1r" and len(f1r_lines) < 14:
                f1r_lines.append((locus, seq))
            if folio in ("f2r", "f2v", "f3r", "f3v") and len(bot_lines) < 16:
                bot_lines.append((folio, locus, seq))

    random.seed(1508)
    best = (-1e9, None, 0)

    for restart in range(6):
        grid = list(LEXEMES_72)
        random.shuffle(grid)
        r3_sh = random.randint(0, 8)
        sc = eval_syntax_coherence(grid, r3_sh, train_streams)

        for step in range(1000):
            temp = max(0.005, 0.08 * (1.0 - step / 1000.0))
            if random.random() < 0.08:
                old_sh = r3_sh
                r3_sh = random.randint(0, 8)
                nsc = eval_syntax_coherence(grid, r3_sh, train_streams)
                if nsc >= sc or random.random() < (nsc - sc) / temp:
                    sc = nsc
                else:
                    r3_sh = old_sh
            else:
                i, j = random.sample(range(72), 2)
                grid[i], grid[j] = grid[j], grid[i]
                nsc = eval_syntax_coherence(grid, r3_sh, train_streams)
                if nsc >= sc or random.random() < (nsc - sc) / temp:
                    sc = nsc
                else:
                    grid[i], grid[j] = grid[j], grid[i]

        print(f"  Прогон {restart+1}/6 -> Синтаксический индекс латыни: {sc:.4f} (r3_shift=+{r3_sh})")
        if sc > best[0]:
            best = (sc, list(grid), r3_sh)

    bsc, bgrid, bsh = best
    print(f"\n=== НАБОРНОЕ ПОЛЕ ОСНОВ 9x8 + ФЛЕКСИИ ВОЛЬВЕЛЛЫ (Индекс: {bsc:.4f}, r3_shift=+{bsh}) ===")
    for r2 in range(9):
        row = " ".join(f"{bgrid[r2*8 + r4][0]:6s}" for r4 in range(8))
        print(f"  Розетка R2={r2}: {row}")

    print("\n=== 1. КОНТРОЛЬ: ВВЕДЕНИЕ f1r ===")
    for locus, seq in f1r_lines:
        words, _ = decode_sentence([r for _, r in seq], bgrid, bsh)
        print(f"  [{locus:6s}] {' '.join(words)}")

    print("\n=== 2. СЛЕПОЙ ТЕСТ БОТАНИКИ (f2r - f3v, БЕЗ ПЕРЕОБУЧЕНИЯ) ===")
    bot_counts = Counter()
    for folio, locus, seq in bot_lines:
        words, tags = decode_sentence([r for _, r in seq], bgrid, bsh)
        for w, t in zip(words, tags):
            if t == "NOUN":
                bot_counts[w] += 1
        print(f"  {folio:4s} [{locus:6s}] {' '.join(words)}")

    print("\n=== ЧАСТОТНЫЕ СУЩЕСТВИТЕЛЬНЫЕ И ПРИЛАГАТЕЛЬНЫЕ В БОТАНИКЕ ===")
    for w, c in bot_counts.most_common(20):
        print(f"  {w:14s}: {c}")

if __name__ == "__main__":
    main()

