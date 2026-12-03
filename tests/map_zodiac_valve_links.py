import re
import sys
from collections import defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

ZODIAC_NAMES = {
    "f70v1": "Овен (Aries, 15°)",
    "f70v2": "Телец (Taurus, 30°)",
    "f71r":  "Близнецы (Gemini, 15°)",
    "f71v":  "Рак (Cancer, 15°)",
    "f72r1": "Лев (Leo, 15°)",
    "f72r2": "Дева (Virgo, 29°)",
    "f72r3": "Весы (Libra, 30°)",
    "f72v1": "Скорпион (Scorpius, 30°)",
    "f72v2": "Стрелец (Sagittarius, 30°)",
    "f72v3": "Козерог (Capricornus, 30°)",
    "f73r":  "Водолей (Aquarius, 30°)",
    "f73v":  "Рыбы (Pisces, 30°)",
}

def build_patch_panel(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    zodiac_entries = []
    basins_entries = []

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        folio_counters = defaultdict(int)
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
            if "L" not in locus:
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if not words:
                continue

            w0 = words[0]
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w0, is_new_entry=True, is_line_end=True)
                code = dec.get("code")
                node = f"VALVA_{dec['node_id']:03d}" if dec.get("node_id") is not None else "?"
            except ValueError:
                code = None
                node = "?"

            if 70 <= f_num <= 73:
                folio_counters[folio] += 1
                zodiac_entries.append((folio, folio_counters[folio], locus, " ".join(words), w0, code, node))
            elif 75 <= f_num <= 84 and "L0" not in locus:
                folio_counters[folio] += 1
                basins_entries.append((folio, folio_counters[folio], locus, " ".join(words), w0, code, node))

    b_by_word = defaultdict(list)
    b_by_code = defaultdict(list)
    for item in basins_entries:
        b_by_word[item[4]].append(item)
        if item[5]:
            b_by_code[item[5]].append(item)

    print("=== 1. КАРТА ПРЯМЫХ ПЕРЕМЫЧЕК (ТОЧНОЕ СОВПАДЕНИЕ СЛОВА: ЗОДИАК -> КЛАПАН БАССЕЙНА) ===")
    linked_positions = []
    folio_matrix = defaultdict(lambda: defaultdict(int))

    for z_folio, z_idx, z_loc, z_full, z_w0, z_code, z_node in zodiac_entries:
        if z_w0 in b_by_word:
            linked_positions.append(z_idx)
            targets = []
            for b_folio, b_idx, b_loc, b_full, _, _, _ in b_by_word[z_w0]:
                targets.append(f"{b_folio} (#{b_idx}, '{b_full}')")
                folio_matrix[z_folio][b_folio] += 1
            z_title = ZODIAC_NAMES.get(z_folio, z_folio)
            print(
                f"  {z_title:27s} | Поз.{z_idx:2d} ({z_full:14s}) [{z_code or '?':7s}] "
                f"===> {', '.join(targets)}"
            )

    print("\n=== 2. МАТРИЦА СВЯЗНОСТИ: КАКОЙ ЗНАК ЗОДИАКА УПРАВЛЯЕТ КАКИМ ЛИСТОМ БАССЕЙНОВ ===")
    all_b_folios = sorted({b_f for m in folio_matrix.values() for b_f in m})
    header = f"{'Знак Зодиака':27s} | " + " ".join(f"{bf:5s}" for bf in all_b_folios)
    print(header)
    print("-" * len(header))
    for z_f in sorted(ZODIAC_NAMES.keys()):
        row = [f"{folio_matrix[z_f][bf]:5d}" if folio_matrix[z_f][bf] else "    ." for bf in all_b_folios]
        print(f"{ZODIAC_NAMES[z_f]:27s} | " + " ".join(row))

    print("\n=== 3. ПОЗИЦИИ УПРАВЛЯЮЩИХ ГРАДУСОВ ВНУТРИ КРУГОВ ЗОДИАКА ===")
    print(f"Номера позиций в строках транскрипции: {sorted(linked_positions)}")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    build_patch_panel(Path(arg_path))
