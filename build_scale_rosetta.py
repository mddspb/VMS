import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def build_scale_table(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    # Собираем все ярлыки (и Зодиак f67-f73, и Бассейны f75-f84)
    labels = []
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
            if not (67 <= f_num <= 84):
                continue
            is_label = any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L"))
            if not is_label:
                continue

            sec = "ZODIAC" if 67 <= f_num <= 73 else "BASINS"
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            for w in words:
                labels.append((sec, folio, locus, w))

    # Группируем по 4-компонентному коду r1.r2.r3.r4 (статическое считывание с пульта)
    by_code = defaultdict(list)
    by_r2_r4 = defaultdict(Counter)

    for sec, folio, locus, w in labels:
        codec.reset_full(stopper_idx=0, to_center=True)
        try:
            dec = codec.decode_word(w, is_new_entry=True, is_line_end=True)
        except ValueError:
            continue
        if dec.get("code"):
            by_code[dec["code"]].append((sec, folio, locus, w))
            r1, r2, r3, r4 = map(int, dec["code"].split("."))
            by_r2_r4[r2][r4] += 1

    print("=== МАТРИЦА ШКАЛ ПУЛЬТА (ШИНА r2 [0..8] x СЕКТОР r4 [0..7]) ===")
    print("Шина | Морфема | Сектора r4: 0(r)  1(l)  2(in) 3(ain) 4(y)  5(dy) 6(ly) 7(ry)")
    print("-" * 78)
    for r2 in range(9):
        bus_name = codec.REV_R2[r2]
        row_vals = " ".join(f"{by_r2_r4[r2][r4]:5d}" for r4 in range(8))
        print(f"  {r2}  | {bus_name:7s} |         {row_vals}")

    print("\n=== ТОП-25 УСТОЙЧИВЫХ КОДОВ ЯРЛЫКОВ (ВСТРЕЧАЮТСЯ В ОБОИХ ПУЛЬТАХ) ===")
    for code, items in sorted(by_code.items(), key=lambda x: len(x[1]), reverse=True):
        secs = set(it[0] for it in items)
        if len(secs) < 2:
            continue
        z_words = [it[3] for it in items if it[0] == "ZODIAC"]
        b_words = [it[3] for it in items if it[0] == "BASINS"]
        print(
            f"  Код {code:8s} (всего={len(items):2d} | B:{len(b_words):2d}, Z:{len(z_words):2d}) -> "
            f"Бассейны: {', '.join(list(dict.fromkeys(b_words))[:4]):22s} | "
            f"Зодиак: {', '.join(list(dict.fromkeys(z_words))[:4])}"
        )


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    build_scale_table(Path(arg_path))
