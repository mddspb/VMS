import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def extract_all_dial_items(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    zodiac_rings = defaultdict(list)
    basins_valves = defaultdict(list)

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
            is_label = any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L"))
            if not is_label:
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            if 67 <= f_num <= 73:
                # В Зодиаке каждый токен в строке @Lz/+Lz — это отдельная подпись звезды/нимфы по кругу
                for w in words:
                    zodiac_rings[folio].append((locus, w))
            elif 75 <= f_num <= 84:
                basins_valves[folio].append((locus, words))

    return zodiac_rings, basins_valves


def analyze_dials(zodiac_rings: dict, basins_valves: dict):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)

    print("=== 1. ПОЛНОЕ ЧИСЛО ДЕЛЕНИЙ ПО КРУГАМ ЗОДИАКА (f67-f73) ===")
    zodiac_node_map = defaultdict(list)
    pos_in_30_codes = defaultdict(Counter)

    for folio in sorted(zodiac_rings.keys()):
        items = zodiac_rings[folio]
        print(f"  {folio:6s}: {len(items):2d} делений")
        for idx, (locus, w) in enumerate(items):
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w, is_new_entry=True, is_line_end=True)
            except ValueError:
                continue
            if dec.get("code"):
                zodiac_node_map[dec["node_id"]].append((folio, idx + 1, len(items), w, dec["code"]))
                if len(items) >= 24:
                    pos_in_30_codes[idx % 30][dec["code"]] += 1

    # Выводим полный круг одного знака Зодиака, где ровно ~30 делений (например, f72r3 или f71r)
    full_30 = [f for f, it in sorted(zodiac_rings.items()) if 28 <= len(it) <= 32]
    target_f = full_30[0] if full_30 else sorted(zodiac_rings.keys(), key=lambda k: len(zodiac_rings[k]), reverse=True)[0]

    print(f"\n=== 2. ПОЛНАЯ ШКАЛА ЗНАКА ЗОДИАКА {target_f} ({len(zodiac_rings[target_f])} ДЕЛЕНИЙ) ===")
    for idx, (locus, w) in enumerate(zodiac_rings[target_f], 1):
        codec.reset_full(stopper_idx=0, to_center=True)
        try:
            dec = codec.decode_word(w, is_new_entry=True, is_line_end=True)
            code_str = f"{dec['code']:8s} -> VALVA_{dec['node_id']:03d}"
        except ValueError:
            code_str = "[не разобрано]"
        print(f"  Градус #{idx:2d} ({locus:8s}) | {w:14s} | {code_str}")

    print("\n=== 3. ПРЯМОЕ СООТВЕТСТВИЕ: ДЕВУШКИ-КЛАПАНЫ (БАССЕЙНЫ) <-> ГРАДУСЫ ЗОДИАКА ===")
    basins_node_map = defaultdict(list)
    for folio in sorted(basins_valves.keys()):
        for locus, words in basins_valves[folio]:
            w_main = words[0]
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w_main, is_new_entry=True, is_line_end=True)
            except ValueError:
                continue
            if dec.get("code"):
                basins_node_map[dec["node_id"]].append((folio, locus, " ".join(words), dec["code"]))

    shared_ids = sorted(set(zodiac_node_map.keys()) & set(basins_node_map.keys()))
    print(f"Всего общих узлов при прямом статическом считывании: {len(shared_ids)}\n")

    for nid in shared_ids[:25]:
        b_list = basins_node_map[nid]
        z_list = zodiac_node_map[nid]
        b_str = "; ".join(f"{f}.{loc}: '{w}'" for f, loc, w, _ in b_list[:3])
        z_str = "; ".join(f"{f} #{pos}/{tot}: '{w}'" for f, pos, tot, w, _ in z_list[:3])
        code_ex = b_list[0][3]
        print(f"  [VALVA_{nid:03d} | код {code_ex}]")
        print(f"     Бассейны ({len(b_list):2d}x): {b_str}")
        print(f"     Зодиак   ({len(z_list):2d}x): {z_str}")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    z_rings, b_valves = extract_all_dial_items(Path(arg_path))
    analyze_dials(z_rings, b_valves)
