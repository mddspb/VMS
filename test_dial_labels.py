import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


def extract_labels_by_section(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    zodiac_folios = defaultdict(list)
    basins_folios = defaultdict(list)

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
                zodiac_folios[folio].append((locus, words))
            elif 75 <= f_num <= 84:
                basins_folios[folio].append((locus, words))

    return zodiac_folios, basins_folios


def analyze_dial_progression(zodiac_folios: dict, basins_folios: dict):
    # Создаём два экземпляра кодека:
    # 1) static_codec: каждый ярлык читается от фиксированного начального положения (сброс перед каждым ярлыком)
    # 2) step_codec: машина сдвигается на 1 шаг от ярлыка к ярлыку по кругу шкалы
    static_codec = RosetteVolvelleCodec(use_rosette_graph=True)
    step_codec = RosetteVolvelleCodec(use_rosette_graph=True)

    print("=== 1. СТРУКТУРА КРУГОВ ЗОДИАКА (f67-f73): КОЛИЧЕСТВО ПОДПИСЕЙ НА ЛИСТ ===")
    index_by_pos_15 = defaultdict(Counter)
    index_by_pos_30 = defaultdict(Counter)
    static_node_positions = defaultdict(list)

    for folio in sorted(zodiac_folios.keys()):
        entries = zodiac_folios[folio]
        print(f"  {folio:6s}: {len(entries):2d} подписей")
        step_codec.reset_full(stopper_idx=0, to_center=True)

        for pos_idx, (locus, words) in enumerate(entries):
            w0 = words[0]
            # Статический разбор (от начальной установки)
            static_codec.reset_full(stopper_idx=0, to_center=True)
            try:
                d_stat = static_codec.decode_word(w0, is_new_entry=True, is_line_end=True)
                d_step = step_codec.decode_word(w0, is_new_entry=(pos_idx == 0), is_line_end=True)
            except ValueError:
                continue

            if d_stat.get("code"):
                index_by_pos_15[pos_idx % 15][d_stat["code"]] += 1
                index_by_pos_30[pos_idx % 30][d_stat["code"]] += 1
                static_node_positions[d_stat["node_id"]].append((folio, pos_idx + 1, " ".join(words), d_stat["code"]))

    print("\n=== 2. ПРИМЕР ПОСЛЕДОВАТЕЛЬНОСТИ ЯРЛЫКОВ НА ОДНОМ ЗНАКЕ ЗОДИАКА (f72r3 — 30 делений) ===")
    target_f = "f72r3" if "f72r3" in zodiac_folios else sorted(zodiac_folios.keys(), key=lambda k: len(zodiac_folios[k]), reverse=True)[0]
    step_codec.reset_full(stopper_idx=0, to_center=True)
    for pos_idx, (locus, words) in enumerate(zodiac_folios[target_f], 1):
        w_str = " ".join(words)
        static_codec.reset_full(stopper_idx=0, to_center=True)
        try:
            d_stat = static_codec.decode_word(words[0], is_new_entry=True, is_line_end=True)
            d_step = step_codec.decode_word(words[0], is_new_entry=(pos_idx == 1), is_line_end=True)
            print(
                f"  Деление #{pos_idx:2d} ({locus:10s}) | Войнич: {w_str:16s} | "
                f"Стат.код: {d_stat['code']:8s} (VALVA_{d_stat['node_id']:03d}) | "
                f"Пошаг.код: VALVA_{d_step['node_id']:03d} [{d_step['stopper']}]"
            )
        except ValueError:
            print(f"  Деление #{pos_idx:2d} ({locus:10s}) | Войнич: {w_str:16s} | [не разобрано]")

    print("\n=== 3. ПРОВЕРКА ПОВТОРЯЕМОСТИ УЗЛОВ ПО НОМЕРУ ДЕЛЕНИЯ ШКАЛЫ (mod 15) ===")
    for slot in range(15):
        top3 = index_by_pos_15[slot].most_common(3)
        tot = sum(index_by_pos_15[slot].values())
        top_str = ", ".join(f"{c} ({cnt})" for c, cnt in top3)
        print(f"  Позиция шкалы #{slot + 1:2d} (всего={tot:2d}): {top_str}")

    print("\n=== 4. ПРИМЕРЫ ПОДПИСЕЙ ДЕВУШЕК-КЛАПАНОВ (БАССЕЙНЫ f75-f84, СТАТИЧЕСКИЙ КОД) ===")
    b_sample_folio = sorted(basins_folios.keys())[0]
    for pos_idx, (locus, words) in enumerate(basins_folios[b_sample_folio][:15], 1):
        static_codec.reset_full(stopper_idx=0, to_center=True)
        try:
            d_stat = static_codec.decode_word(words[0], is_new_entry=True, is_line_end=True)
            print(
                f"  Клапан #{pos_idx:2d} ({b_sample_folio}.{locus}) | Войнич: {' '.join(words):16s} | "
                f"Стат.код: {d_stat['code']:8s} (VALVA_{d_stat['node_id']:03d})"
            )
        except ValueError:
            pass


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    z_fol, b_fol = extract_labels_by_section(Path(arg_path))
    analyze_dial_progression(z_fol, b_fol)
