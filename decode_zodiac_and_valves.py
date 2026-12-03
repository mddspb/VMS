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
                # Выделяем тип кольца/слоя из locus (например, @Lz, +Lz, Ln) для разделения концентрических кругов
                ring_tag_m = re.search(r"([@+=]?L[a-z]*)", locus)
                ring_tag = ring_tag_m.group(1) if ring_tag_m else locus
                for w in words:
                    zodiac_rings[folio].append((locus, ring_tag, w))
            elif 75 <= f_num <= 84:
                basins_valves[folio].append((locus, words))

    return zodiac_rings, basins_valves


def analyze_dials(zodiac_rings: dict, basins_valves: dict):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)

    # Сначала собираем узлы бассейнов (девушек у клапанов), чтобы пометить их в матрице зодиака
    basins_node_map = defaultdict(list)
    basins_tooth_map = defaultdict(list)

    for folio in sorted(basins_valves.keys()):
        for locus, words in basins_valves[folio]:
            w_main = words[0]
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                # is_new_entry=False исключает скрытый автосброс стопора от начальной виселицы
                dec = codec.decode_word(w_main, is_new_entry=False, is_line_end=True)
            except ValueError:
                continue
            if dec.get("code") and dec["node_id"] is not None:
                nid = dec["node_id"]
                tooth = nid % 27
                basins_node_map[nid].append((folio, locus, " ".join(words), dec["code"]))
                basins_tooth_map[tooth].append((folio, locus, " ".join(words), nid, dec["code"]))

    print("=== 1. ДЕЛЕНИЯ ПО КРУГАМ ЗОДИАКА (f67-f73) И РАЗБИВКА ПО КОЛЬЦАМ ===")
    zodiac_node_map = defaultdict(list)
    zodiac_tooth_map = defaultdict(list)
    folio_sequences = defaultdict(list)  # folio -> list of (idx, ring_tag, word, nid, tooth, code)

    for folio in sorted(zodiac_rings.keys()):
        items = zodiac_rings[folio]
        ring_counts = Counter(r_tag for _, r_tag, _ in items)
        rings_summary = ", ".join(f"{k}:{v}" for k, v in ring_counts.items())
        print(f"  {folio:6s}: {len(items):2d} делений [{rings_summary}]")

        for idx, (locus, r_tag, w) in enumerate(items, 1):
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(w, is_new_entry=False, is_line_end=True)
            except ValueError:
                continue
            if dec.get("code") and dec["node_id"] is not None:
                nid = dec["node_id"]
                tooth = nid % 27
                zodiac_node_map[nid].append((folio, idx, len(items), r_tag, w, dec["code"]))
                zodiac_tooth_map[tooth].append((folio, idx, len(items), r_tag, w, nid, dec["code"]))
                folio_sequences[folio].append((idx, locus, r_tag, w, nid, tooth, dec["code"]))

    # Выбираем опорный полный круг (~30 делений) для детальной развертки с шагом mod 27
    full_30 = [f for f, it in sorted(zodiac_rings.items()) if 28 <= len(it) <= 32]
    target_f = full_30[0] if full_30 else sorted(zodiac_rings.keys(), key=lambda k: len(zodiac_rings[k]), reverse=True)[0]

    print(f"\n=== 2. ДЕТАЛЬНАЯ ШКАЛА ШЕСТЕРЕНКИ (mod 27) ДЛЯ {target_f} ({len(zodiac_rings[target_f])} ДЕЛЕНИЙ) ===")
    prev_tooth = None
    for idx, locus, r_tag, w, nid, tooth, code in folio_sequences[target_f]:
        step_str = f"+{(tooth - prev_tooth) % 27:02d}" if prev_tooth is not None else " --"
        prev_tooth = tooth
        in_basin = "*" if nid in basins_node_map else ("~" if tooth in basins_tooth_map else " ")
        print(
            f"  #{idx:02d} [{r_tag:4s} | {locus:7s}] {w:12s} | код {code:8s} | "
            f"VALVA_{nid:03d} | ЗУБ {tooth:02d}/27 (шаг {step_str}) {in_basin}"
        )
    print("  (* = точное совпадение VALVA с бассейнами; ~ = совпадение по зубу mod 27)")

    print("\n=== 3. СВОДНАЯ МАТРИЦА ШЕСТЕРЕНКИ (ЗУБ 00..26) ПО ВСЕМ ЗНАКАМ ЗОДИАКА ===")
    # Берем знаки зодиака, где не менее 12 делений, чтобы не засорять таблицу обрывками
    major_folios = [f for f in sorted(folio_sequences.keys()) if len(folio_sequences[f]) >= 12]
    max_len = max((len(folio_sequences[f]) for f in major_folios), default=0)

    header = "Поз | " + " | ".join(f"{f:6s}" for f in major_folios)
    print(header)
    print("-" * len(header))

    for pos in range(max_len):
        row_cells = []
        for f in major_folios:
            seq = folio_sequences[f]
            if pos < len(seq):
                _, _, _, _, nid, tooth, _ = seq[pos]
                mark = "*" if nid in basins_node_map else " "
                row_cells.append(f" {tooth:02d}{mark}  ")
            else:
                row_cells.append("  .   ")
        print(f"#{pos + 1:02d} | " + " | ".join(row_cells))

    print("\n=== 4. ПРЯМОЕ СООТВЕТСТВИЕ: ДЕВУШКИ-КЛАПАНЫ (БАССЕЙНЫ) <-> ГРАДУСЫ ЗОДИАКА ===")
    shared_ids = sorted(set(zodiac_node_map.keys()) & set(basins_node_map.keys()))
    shared_teeth = sorted(set(zodiac_tooth_map.keys()) & set(basins_tooth_map.keys()))
    print(f"Точных общих узлов (VALVA 0..215): {len(shared_ids)}")
    print(f"Общих зубьев шестеренки (mod 27):  {len(shared_teeth)} из 27 -> {shared_teeth}\n")

    for nid in shared_ids:
        tooth = nid % 27
        b_list = basins_node_map[nid]
        z_list = zodiac_node_map[nid]
        b_str = "; ".join(f"{f}.{loc}: '{w}'" for f, loc, w, _ in b_list[:3])
        z_str = "; ".join(f"{f}[{rt}] #{pos}/{tot}: '{w}'" for f, pos, tot, rt, w, _, _ in z_list[:3])
        code_ex = b_list[0][3]
        print(f"  [VALVA_{nid:03d} | ЗУБ {tooth:02d}/27 | код {code_ex}]")
        print(f"     Бассейны ({len(b_list):2d}x): {b_str}")
        print(f"     Зодиак   ({len(z_list):2d}x): {z_str}")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    z_rings, b_valves = extract_all_dial_items(Path(arg_path))
    analyze_dials(z_rings, b_valves)
