import re
import sys
from collections import defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Средневековый 27-значный латинский ряд (23 буквы + 4 тироновских/лигатурных знака: et, con, rum, us)
LATIN_27 = [
    "A", "B", "C", "D", "E", "F", "G", "H", "I",
    "K", "L", "M", "N", "O", "P", "Q", "R", "S",
    "T", "V", "X", "Y", "Z", "&(et)", "9(con)", "4(rum)", "3(us)"
]

def extract_pure_zodiac_lz_and_basins(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    zodiac_lz = defaultdict(list)      # только чистые подписи нимф Lz на f70v-f73v
    basins_valves = defaultdict(list)  # подписи девушек-клапанов на f75r-f84v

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

            if 70 <= f_num <= 73 and "Lz" in locus:
                for w in words:
                    zodiac_lz[folio].append((locus, w))
            elif 75 <= f_num <= 84:
                if any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ".Lc", ",@L", ",+L", ",=L", ",*L")):
                    basins_valves[folio].append((locus, words))

    return zodiac_lz, basins_valves

def analyze_pure_lz_wheel(zodiac_lz: dict, basins_valves: dict):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)

    # 1. Индексируем клапаны бассейнов (f75r-f84v)
    basin_by_nid = defaultdict(list)
    basin_by_tooth = defaultdict(list)
    for folio in sorted(basins_valves.keys()):
        for locus, words in basins_valves[folio]:
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(words[0], is_new_entry=False, is_line_end=True)
            except ValueError:
                continue
            if dec.get("node_id") is not None:
                nid = dec["node_id"]
                basin_by_nid[nid].append(f"{folio}:{words[0]}")
                basin_by_tooth[nid % 27].append(words[0])

    print("=== 1. ЧИСТЫЕ ПОДПИСИ НИМФ (Lz) ПО ЗНАКАМ ЗОДИАКА (f70v-f73v) ===")
    sequences = {}
    for folio in sorted(zodiac_lz.keys()):
        seq = []
        for idx, (locus, w) in enumerate(zodiac_lz[folio], 1):
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w, is_new_entry=False, is_line_end=True)
            except ValueError:
                continue
            if dec.get("node_id") is not None:
                nid = dec["node_id"]
                seq.append((idx, locus, w, nid, nid % 27, dec["code"]))
        sequences[folio] = seq
        teeth_str = " ".join(f"{t:02d}{'*' if nid in basin_by_nid else ' '}" for _, _, _, nid, t, _ in seq)
        print(f"{folio:6s} ({len(seq):2d} нимф): {teeth_str}")

    # 2. Проверка шага при обходе: (A) подряд, (B) через 1 (чёт/нечёт кольца), (C) зигзаг
    print("\n=== 2. ПРОВЕРКА ШАГА ШЕСТЕРЁНКИ (mod 27) В КРУГЕ f72v1 / f70v2 ===")
    for target in ("f70v2", "f72v1", "f72v2", "f72v3", "f73r", "f73v"):
        seq = sequences.get(target, [])
        if not seq:
            continue
        teeth = [t for _, _, _, _, t, _ in seq]
        steps_1 = [(teeth[i+1] - teeth[i]) % 27 for i in range(len(teeth)-1)]
        steps_2 = [(teeth[i+2] - teeth[i]) % 27 for i in range(len(teeth)-2)]
        print(f"  {target}:")
        print(f"    Подряд (шаг 1):   {steps_1}")
        print(f"    Через 1 (шаг 2):  {steps_2}")

    # 3. Выводим подробную развёртку самого полного знака (f70v2 или f72v1) с проекцией на 27 латинских знаков
    ref_folio = "f72v1" if "f72v1" in sequences else sorted(sequences.keys())[0]
    print(f"\n=== 3. РАЗВЁРТКА {ref_folio} И НАЛОЖЕНИЕ 27-ЗНАЧНОГО ЛАТИНСКОГО РЯДА ===")
    for idx, locus, w, nid, tooth, code in sequences[ref_folio]:
        lat_char = LATIN_27[tooth]
        b_match = ", ".join(basin_by_nid[nid][:3]) if nid in basin_by_nid else "-"
        print(
            f"  Нимфа #{idx:02d} [{locus:8s}] | {w:12s} | {code:8s} | "
            f"VALVA_{nid:03d} | ЗУБ {tooth:02d} -> [{lat_char:6s}] | Бассейн: {b_match}"
        )

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    z_lz, b_valves = extract_pure_zodiac_lz_and_basins(Path(arg_path))
    analyze_pure_lz_wheel(z_lz, b_valves)
