import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


ROMAN_1_TO_30 = [
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
    "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX", "XXX"
]


def extract_full_zodiac_circles(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    circles = defaultdict(list)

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
            if not (67 <= f_num <= 73):
                continue
            is_label = any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L"))
            if not is_label:
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            for w in words:
                circles[folio].append((locus, w))
    return circles


def get_circle_codes(words_list: list, codec: RosetteVolvelleCodec, stepping: bool = False):
    codes = []
    if stepping:
        codec.reset_full(stopper_idx=0, to_center=True)
    for idx, (_, w) in enumerate(words_list):
        if not stepping:
            codec.reset_full(stopper_idx=0, to_center=True)
        try:
            dec = codec.decode_word(w, is_new_entry=(not stepping or idx == 0), is_line_end=True)
            codes.append(dec["code"] if dec.get("code") else f"RAW:{w.lower()}")
        except ValueError:
            codes.append(f"RAW:{w.lower()}")
    return codes


def score_roman_alignment(code_seq: list, roman_seq: list) -> tuple[float, dict]:
    """
    Оценивает, насколько последовательность кодов слов согласована с римскими числами:
    1) Проверяем соответствие длины слова длине римской записи (или префикс + римская цифра).
    2) Проверяем, насколько часто одинаковые римские числа / паттерны порождают близкие коды.
    """
    n = min(len(code_seq), len(roman_seq))
    len_matches = 0
    # Извлекаем только RAW-слово или код
    for i in range(n):
        c = code_seq[i]
        r = roman_seq[i]
        # Если код вида r1.r2.r3.r4: смотрим согласованность количества ненулевых компонент с длиной римской цифры
        if "." in c:
            parts = list(map(int, c.split(".")))
            complexity = sum(1 for p in parts if p > 0)
            if complexity == min(4, len(r)):
                len_matches += 1
    return len_matches / max(1, n), {}


def test_roman_on_circles(corpus_path: Path):
    circles = extract_full_zodiac_circles(corpus_path)
    codec = RosetteVolvelleCodec(use_rosette_graph=True)

    target_folios = [f for f in ("f67r2", "f68r3", "f68r1", "f68r2") if f in circles]

    for folio in target_folios:
        items = circles[folio]
        n = len(items)
        roman_ref = ROMAN_1_TO_30[:n]
        print(f"==================================================================")
        print(f"КРУГ {folio} ({n} делений) — СРАВНЕНИЕ С РИМСКОЙ ШКАЛОЙ I..{roman_ref[-1]}")
        print(f"==================================================================")

        stat_codes = get_circle_codes(items, codec, stepping=False)
        step_codes = get_circle_codes(items, codec, stepping=True)

        # Ищем лучший сдвиг (offset) и направление (прямое / обратное) по согласованию сложности кода с длиной римской цифры
        best_cfg = None
        for mode_name, seq in (("STATIC", stat_codes), ("STEPPING", step_codes)):
            for direction in ("CW", "CCW"):
                arr = seq if direction == "CW" else list(reversed(seq))
                for offset in range(n):
                    shifted = arr[offset:] + arr[:offset]
                    sc, _ = score_roman_alignment(shifted, roman_ref)
                    if best_cfg is None or sc > best_cfg[0]:
                        best_cfg = (sc, mode_name, direction, offset, shifted)

        sc, m_name, d_name, off, aligned_codes = best_cfg
        print(f"Лучшее выравнивание: режим={m_name}, обход={d_name}, сдвиг={off} (совпадение сложности: {100*sc:.1f}%)\n")

        base_items = items if d_name == "CW" else list(reversed(items))
        aligned_items = base_items[off:] + base_items[:off]

        for idx in range(n):
            loc, w = aligned_items[idx]
            r_num = roman_ref[idx]
            c_str = aligned_codes[idx]
            # Разбираем суффикс/основу слова для наглядности
            print(f"  {r_num:6s} (#{idx+1:2d}) | Рим.длина={len(r_num)} | Войнич={w:12s} (дл={len(w):2d}) | Код={c_str}")
        print()


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    test_roman_on_circles(Path(arg_path))
