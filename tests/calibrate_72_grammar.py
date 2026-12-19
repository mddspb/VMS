import re
import sys
import json
import random
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Каталог из 72 калибруемых лексических ячеек наборного поля 9x8:
# (id_основы, грамматический_класс, [8 форм для r1_eff = 0..7], [8 падежей/чисел для проверки согласования])
# Теги падежей/форм: NOM_S, GEN_S, DAT_S, ACC_S, ABL_S, NOM_P, ACC_P, ABL_P, V3S, V3P, SUBJ_S, INF, IND

LEXEMES_72 = [
    # --- 24 Неизменяемых служебных слова ---
    ("ET",     "CONJ", ["ET"]*8,     ["IND"]*8),
    ("NEC",    "CONJ", ["NEC"]*8,    ["IND"]*8),
    ("SED",    "CONJ", ["SED"]*8,    ["IND"]*8),
    ("VEL",    "CONJ", ["VEL"]*8,    ["IND"]*8),
    ("QVIA",   "CONJ", ["QVIA"]*8,   ["IND"]*8),
    ("ERGO",   "CONJ", ["ERGO"]*8,   ["IND"]*8),
    ("ENIM",   "CONJ", ["ENIM"]*8,   ["IND"]*8),
    ("AVTEM",  "CONJ", ["AVTEM"]*8,  ["IND"]*8),
    ("TAMEN",  "CONJ", ["TAMEN"]*8,  ["IND"]*8),
    ("SIC",    "ADV",  ["SIC"]*8,    ["IND"]*8),
    ("ITEM",   "ADV",  ["ITEM"]*8,   ["IND"]*8),
    ("SEMPER", "ADV",  ["SEMPER"]*8, ["IND"]*8),
    ("NON",    "ADV",  ["NON"]*8,    ["IND"]*8),

    # Предлоги с точным управлением падежом: PREP_ABL и PREP_ACC
    ("IN",     "PREP_ABL", ["IN"]*8,     ["IND"]*8),
    ("DE",     "PREP_ABL", ["DE"]*8,     ["IND"]*8),
    ("EX",     "PREP_ABL", ["EX"]*8,     ["IND"]*8),
    ("AB",     "PREP_ABL", ["AB"]*8,     ["IND"]*8),
    ("CVM",    "PREP_ABL", ["CVM"]*8,    ["IND"]*8),
    ("PRO",    "PREP_ABL", ["PRO"]*8,    ["IND"]*8),
    ("SVB",    "PREP_ABL", ["SVB"]*8,    ["IND"]*8),
    ("AD",     "PREP_ACC", ["AD"]*8,     ["IND"]*8),
    ("PER",    "PREP_ACC", ["PER"]*8,    ["IND"]*8),
    ("CONTRA", "PREP_ACC", ["CONTRA"]*8, ["IND"]*8),
    ("INTER",  "PREP_ACC", ["INTER"]*8,  ["IND"]*8),

    # --- 12 Глаголов и связок с точными личными/инфинитивными формами ---
    ("EST",    "VERB", ["EST", "SVNT", "SIT", "ESSE", "EST", "SVNT", "SINT", "ERIT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "SUBJ_S", "V3S"]),
    ("HAB",    "VERB", ["HABET", "HABENT", "HABEAT", "HABERE", "HABETVR", "HABENTVR", "HABET", "HABENT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "V3S", "V3P"]),
    ("VAL",    "VERB", ["VALET", "VALENT", "VALEAT", "VALERE", "VALET", "VALENT", "VALEAT", "VALERE"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "SUBJ_S", "INF"]),
    ("DEB",    "VERB", ["DEBET", "DEBENT", "DEBEAT", "DEBERE", "DEBET", "DEBENT", "DEBEAT", "DEBERE"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "SUBJ_S", "INF"]),
    ("MOV",    "VERB", ["MOVET", "MOVENT", "MOVEAT", "MOVERE", "MOVETVR", "MOVENTVR", "MOVET", "MOVENT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "V3S", "V3P"]),
    ("SAN",    "VERB", ["SANAT", "SANANT", "SANET", "SANARE", "SANATVR", "SANANTVR", "SANAT", "SANANT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "V3S", "V3P"]),
    ("FAC",    "VERB", ["FACIT", "FACIVNT", "FACIAT", "FACERE", "FIT", "FIVNT", "FACIT", "FACIVNT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "V3S", "V3P"]),
    ("DAT",    "VERB", ["DAT", "DANT", "DET", "DARE", "DATVR", "DANTVR", "DAT", "DANT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "V3S", "V3P"]),
    ("POT",    "VERB", ["POTEST", "POSSVNT", "POSSIT", "POSSE", "POTEST", "POSSVNT", "POSSIT", "POSSE"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "SUBJ_S", "INF"]),
    ("COQ",    "VERB", ["COQVIT", "COQVVNT", "COQVAT", "COQVERE", "COQVITVR", "COQVVNTVR", "COQVE", "COQVAT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "SUBJ_S", "SUBJ_S"]),
    ("MISC",   "VERB", ["MISCET", "MISCENT", "MISCEAT", "MISCERE", "MISCETVR", "MISCENTVR", "MISCE", "MISCEAT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "V3S", "V3P", "SUBJ_S", "SUBJ_S"]),
    ("RECIP",  "VERB", ["RECIPIT", "RECIPIVNT", "RECIPIAT", "RECIPERE", "RECIPE", "RECIPIVNT", "RECIPE", "RECIPIAT"],
                       ["V3S", "V3P", "SUBJ_S", "INF", "SUBJ_S", "V3P", "SUBJ_S", "SUBJ_S"]),

    # --- 18 Натурфилософских и общих существительных (точные падежные парадигмы) ---
    ("NATVR",  "NOUN", ["NATVRA", "NATVRAE", "NATVRAE", "NATVRAM", "NATVRA", "NATVRAE", "NATVRAS", "NATVRIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("VIT",    "NOUN", ["VITA", "VITAE", "VITAE", "VITAM", "VITA", "VITAE", "VITAS", "VITIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("ANIM",   "NOUN", ["ANIMA", "ANIMAE", "ANIMAE", "ANIMAM", "ANIMA", "ANIMAE", "ANIMAS", "ANIMIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("TERR",   "NOUN", ["TERRA", "TERRAE", "TERRAE", "TERRAM", "TERRA", "TERRAE", "TERRAS", "TERRIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("AQV",    "NOUN", ["AQVA", "AQVAE", "AQVAE", "AQVAM", "AQVA", "AQVAE", "AQVAS", "AQVIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("CAUS",   "NOUN", ["CAUSA", "CAUSAE", "CAUSAE", "CAUSAM", "CAUSA", "CAUSAE", "CAUSAS", "CAUSIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("FORM",   "NOUN", ["FORMA", "FORMAE", "FORMAE", "FORMAM", "FORMA", "FORMAE", "FORMAS", "FORMIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("DE",     "NOUN", ["DEVS", "DEI", "DEO", "DEVM", "DEO", "DEI", "DEOS", "DEIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("MOD",    "NOUN", ["MODVS", "MODI", "MODO", "MODVM", "MODO", "MODI", "MODOS", "MODIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("LOC",    "NOUN", ["LOCVS", "LOCI", "LOCO", "LOCVM", "LOCO", "LOCA", "LOCA", "LOCIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("ORDIN",  "NOUN", ["ORDO", "ORDINIS", "ORDINI", "ORDINEM", "ORDINE", "ORDINES", "ORDINES", "ORDINIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("VIRTVT", "NOUN", ["VIRTVS", "VIRTVTIS", "VIRTVTI", "VIRTVTEM", "VIRTVTE", "VIRTVTES", "VIRTVTES", "VIRTVTIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("CORPOR", "NOUN", ["CORPVS", "CORPORIS", "CORPORI", "CORPVS", "CORPORE", "CORPORA", "CORPORA", "CORPORIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("ART",    "NOUN", ["ARS", "ARTIS", "ARTI", "ARTEM", "ARTE", "ARTES", "ARTES", "ARTIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("TEMPOR", "NOUN", ["TEMPVS", "TEMPORIS", "TEMPORI", "TEMPVS", "TEMPORE", "TEMPORA", "TEMPORA", "TEMPORIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("IGN",    "NOUN", ["IGNIS", "IGNIS", "IGNI", "IGNEM", "IGNE", "IGNES", "IGNES", "IGNIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("SOL",    "NOUN", ["SOL", "SOLIS", "SOLI", "SOLEM", "SOLE", "SOLES", "SOLES", "SOLIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("RES",    "NOUN", ["RES", "REI", "REI", "REM", "RE", "RES", "RES", "REBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),

    # --- 18 Ботанико-фармацевтических и качественных основ ---
    ("HERB",   "NOUN", ["HERBA", "HERBAE", "HERBAE", "HERBAM", "HERBA", "HERBAE", "HERBAS", "HERBIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("RADIC",  "NOUN", ["RADIX", "RADICIS", "RADICI", "RADICEM", "RADICE", "RADICES", "RADICES", "RADICIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("FOLI",   "NOUN", ["FOLIVM", "FOLII", "FOLIO", "FOLIVM", "FOLIO", "FOLIA", "FOLIA", "FOLIIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("FLOR",   "NOUN", ["FLOS", "FLORIS", "FLORI", "FLOREM", "FLORE", "FLORES", "FLORES", "FLORIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("SEMIN",  "NOUN", ["SEMEN", "SEMINIS", "SEMINI", "SEMEN", "SEMINE", "SEMINA", "SEMINA", "SEMINIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("SVCC",   "NOUN", ["SVCCVS", "SVCCI", "SVCCO", "SVCCVM", "SVCCO", "SVCCI", "SVCCOS", "SVCCIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("OLE",    "NOUN", ["OLEVM", "OLEI", "OLEO", "OLEVM", "OLEO", "OLEA", "OLEA", "OLEIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("VIN",    "NOUN", ["VINVM", "VINI", "VINO", "VINVM", "VINO", "VINA", "VINA", "VINIS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("MELL",   "NOUN", ["MEL", "MELLIS", "MELLI", "MEL", "MELLE", "MELLA", "MELLA", "MELLIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("SAL",    "NOUN", ["SAL", "SALIS", "SALI", "SALEM", "SALE", "SALES", "SALES", "SALIBVS"],
                       ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
    ("DOLOR",  "NOUN", ["DOLOR", "DOLORIS", "DOLORI", "DOLOREM", "DOLORE", "DOLORES", "DOLORES", "DOLORIBVS"],
                        ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
                        ("MORB",   "NOUN", ["MORBVS", "MORBI", "MORBO", "MORBVM", "MORBO", "MORBI", "MORBOS", "MORBIS"],
                        ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
                        ("FEBR",   "NOUN", ["FEBRIS", "FEBRIS", "FEBRI", "FEBRIM", "FEBRE", "FEBRES", "FEBRES", "FEBRIBVS"],
                        ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
                        ("CAPIT",  "NOUN", ["CAPVT", "CAPITIS", "CAPITI", "CAPVT", "CAPITE", "CAPITA", "CAPITA", "CAPITIBVS"],
                        ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
                        ("OCVL",   "NOUN", ["OCVLVS", "OCVLI", "OCVLO", "OCVLVM", "OCVLO", "OCVLI", "OCVLOS", "OCVLIS"],
                        ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
                        ("CALID",  "ADJ",  ["CALIDA", "CALIDAE", "CALIDO", "CALIDAM", "CALIDO", "CALIDAE", "CALIDAS", "CALIDIS"],
                        ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
                        ("FRIGID", "ADJ",  ["FRIGIDA", "FRIGIDAE", "FRIGIDO", "FRIGIDAM", "FRIGIDO", "FRIGIDAE", "FRIGIDAS", "FRIGIDIS"],
                        ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"]),
                        ("OMN",    "ADJ",  ["OMNIS", "OMNIS", "OMNI", "OMNEM", "OMNI", "OMNES", "OMNES", "OMNIBVS"],
                        ["NOM_S", "GEN_S", "DAT_S", "ACC_S", "ABL_S", "NOM_P", "ACC_P", "ABL_P"])
]

def decode_line_tokens(seq, grid, r3_shift, r1_mult):
    out = []
    for r1, r2, r3, r4 in seq:
        eff_r2 = (r2 + r3 * r3_shift) % 9
        eff_r4 = (r4 + r3) % 8
        stem, pos, forms, tags = grid[eff_r2 * 8 + eff_r4]
        eff_r1 = (r1 + r3 * r1_mult) % 8
        out.append((forms[eff_r1], pos, tags[eff_r1], stem))
    return out

def eval_morpho_syntax(grid, r3_shift, r1_mult, streams):
    score = 0.0
    pairs = 0
    for seq in streams:
        toks = decode_line_tokens(seq, grid, r3_shift, r1_mult)
        for i in range(len(toks) - 1):
            pairs += 1
            w1, p1, t1, _ = toks[i]
            w2, p2, t2, _ = toks[i+1]

            if w1 == w2:
                score -= 3.0
                continue

            # 1. Управление предлогов (PREP + NOUN/ADJ)
            if p1 == "PREP_ABL" and p2 in ("NOUN", "ADJ"):
                if t2 in ("ABL_S", "ABL_P"):
                    score += 3.2
                elif t2 in ("GEN_S", "DAT_S"):
                    score += 0.4
                else:
                    score -= 1.2
            elif p1 == "PREP_ACC" and p2 in ("NOUN", "ADJ"):
                if t2 in ("ACC_S", "ACC_P"):
                    score += 3.2
                else:
                    score -= 1.2

            # 2. Согласование прилагательного и существительного (ADJ <-> NOUN)
            elif (p1 == "ADJ" and p2 == "NOUN") or (p1 == "NOUN" and p2 == "ADJ"):
                if t1 == t2:
                    score += 3.4
                elif t1.split("_")[0] == t2.split("_")[0]:
                    score += 1.5
                else:
                    score -= 0.8

            # 3. Согласование подлежащего и глагола (NOUN + VERB)
            elif p1 == "NOUN" and p2 == "VERB":
                if t1 == "NOM_S" and t2 in ("V3S", "SUBJ_S"):
                    score += 2.6
                elif t1 == "NOM_P" and t2 == "V3P":
                    score += 2.6
                elif t1 in ("ACC_S", "ACC_P", "DAT_S") and t2 in ("V3S", "V3P", "SUBJ_S"):
                    score += 1.6
                else:
                    score += 0.4

            # 4. Глагол + дополнение (VERB + NOUN)
            elif p1 == "VERB" and p2 in ("NOUN", "ADJ"):
                if t2 in ("ACC_S", "ACC_P", "ABL_S", "ABL_P", "NOM_S", "NOM_P"):
                    score += 1.9
                else:
                    score += 0.8

            # 5. Существительное + существительное (включая Genitivus)
            elif p1 == "NOUN" and p2 == "NOUN":
                if t2 == "GEN_S":
                    score += 2.2
                else:
                    score += 1.0

            # 6. Союзы и наречия
            elif p1 == "CONJ" and p2 in ("NOUN", "VERB", "PREP_ABL", "PREP_ACC", "ADJ"):
                score += 1.4
            elif p1 in ("NOUN", "VERB", "ADJ") and p2 == "CONJ":
                score += 1.3
            elif p1 in ("PREP_ABL", "PREP_ACC") and p2 in ("PREP_ABL", "PREP_ACC", "VERB", "CONJ"):
                score -= 2.5
            elif p1 == "CONJ" and p2 == "CONJ":
                score -= 2.2

    return 0.0 if pairs == 0 else score / pairs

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
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    seq.append((w, tuple(int(x) for x in dec["code"].split("."))))
            if not seq:
                continue

            f_num = int(re.search(r"\d+", folio).group())
            if (folio == "f1r" or f_num >= 57) and len(seq) >= 5 and len(train_streams) < 130:
                train_streams.append([r for _, r in seq])
            if folio == "f1r" and len(f1r_lines) < 16:
                f1r_lines.append((locus, seq))
            if folio in ("f2r", "f2v", "f3r", "f3v") and len(bot_lines) < 16:
                bot_lines.append((folio, locus, seq))

    random.seed(1508)
    best = (-1e9, None, 0, 0)

    for restart in range(8):
        grid = list(LEXEMES_72)
        random.shuffle(grid)
        r3_sh = random.randint(0, 8)
        r1_m = random.randint(0, 7)
        sc = eval_morpho_syntax(grid, r3_sh, r1_m, train_streams)

        for step in range(1300):
            temp = max(0.004, 0.09 * (1.0 - step / 1300.0))
            roll = random.random()
            if roll < 0.07:
                old = r3_sh
                r3_sh = random.randint(0, 8)
                nsc = eval_morpho_syntax(grid, r3_sh, r1_m, train_streams)
                if nsc >= sc or random.random() < (nsc - sc) / temp: sc = nsc
                else: r3_sh = old
            elif roll < 0.14:
                old = r1_m
                r1_m = random.randint(0, 7)
                nsc = eval_morpho_syntax(grid, r3_sh, r1_m, train_streams)
                if nsc >= sc or random.random() < (nsc - sc) / temp: sc = nsc
                else: r1_m = old
            else:
                i, j = random.sample(range(72), 2)
                grid[i], grid[j] = grid[j], grid[i]
                nsc = eval_morpho_syntax(grid, r3_sh, r1_m, train_streams)
                if nsc >= sc or random.random() < (nsc - sc) / temp: sc = nsc
                else: grid[i], grid[j] = grid[j], grid[i]

        print(f"  Прогон {restart+1}/8 -> Морфосинтаксический индекс: {sc:.4f} (r3_shift=+{r3_sh}, r1_mult=+{r1_m})")
        if sc > best[0]:
            best = (sc, list(grid), r3_sh, r1_m)

    bsc, bgrid, bsh, br1m = best
    print(f"\n=== ОТКАЛИБРОВАННОЕ ПОЛЕ 9x8 С ПАДЕЖНЫМ СОГЛАСОВАНИЕМ (Индекс: {bsc:.4f}) ===")
    print(f"Параметры ротора: r3_shift=+{bsh}, r1_mult=+{br1m}\n")
    for r2 in range(9):
        row = " ".join(f"{bgrid[r2*8 + r4][0]:6s}" for r4 in range(8))
        print(f"  Розетка R2={r2}: {row}")

    print("\n=== 1. КОНТРОЛЬ: ВВЕДЕНИЕ f1r ===")
    for locus, seq in f1r_lines:
        toks = decode_line_tokens([r for _, r in seq], bgrid, bsh, br1m)
        print(f"  [{locus:6s}] {' '.join(w for w, _, _, _ in toks)}")

    print("\n=== 2. СЛЕПОЙ ТЕСТ БОТАНИКИ (f2r - f3v) ===")
    for folio, locus, seq in bot_lines:
        toks = decode_line_tokens([r for _, r in seq], bgrid, bsh, br1m)
        print(f"  {folio:4s} [{locus:6s}] {' '.join(w for w, _, _, _ in toks)}")

    Path("docs").mkdir(exist_ok=True)
    export_data = {
        "morpho_syntax_score": round(bsc, 4),
        "r3_shift": bsh,
        "r1_mult": br1m,
        "grid_72": [
            {
                "cell": idx, "r2": idx // 8, "r4": idx % 8,
                "stem": item[0], "pos": item[1], "forms": item[2], "tags": item[3]
            }
            for idx, item in enumerate(bgrid)
        ]
    }
    Path("docs/calibrated_grid_72.json").write_text(json.dumps(export_data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\nКалиброванная карта 9x8 сохранена в docs/calibrated_grid_72.json!")

if __name__ == "__main__":
    main()
