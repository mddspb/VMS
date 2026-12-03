import re
import sys
from itertools import permutations
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

ROMAN_SEQ = [
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX",
    "XXI", "XXII", "XXIII", "XXIV", "XXV", "XXVI", "XXVII", "XXVIII", "XXIX", "XXX"
]

LATIN_27 = [
    "A", "B", "C", "D", "E", "F", "G", "H", "I",
    "K", "L", "M", "N", "O", "P", "Q", "R", "S",
    "T", "V", "X", "Y", "Z", "&(et)", "9(con)", "4(rum)", "3(us)"
]

def load_zodiac_rings(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    rings = []  # список колец: (folio, ring_idx, [(locus, words, [teeth])])
    cur_folio = None
    cur_ring = []
    ring_idx = 0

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
            if not (70 <= f_num <= 73 and "Lz" in locus):
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            teeth = []
            for w in words:
                codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=False, is_line_end=True)
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    teeth.append(dec["node_id"] % 27)
            if not teeth:
                continue

            # Новый фолио или маркер начала кольца @Lz
            if folio != cur_folio or ("@Lz" in locus and cur_ring):
                if cur_ring:
                    rings.append((cur_folio, ring_idx, cur_ring))
                if folio != cur_folio:
                    cur_folio = folio
                    ring_idx = 1
                else:
                    ring_idx += 1
                cur_ring = []

            cur_ring.append((locus, words, teeth))

    if cur_ring:
        rings.append((cur_folio, ring_idx, cur_ring))

    return rings

def score_mapping(mapping: dict, rings: list):
    """
    Проверяет, насколько хорошо назначение {tooth: 'I'|'V'|'X'|'L'|'C'}
    воспроизводит римские числа в кольцах Зодиака (с учетом прямого/обратного обхода и циклического сдвига).
    """
    total_hits = 0
    total_items = 0
    best_ring_examples = []

    for folio, r_idx, items in rings:
        n = len(items)
        if n < 5:
            continue

        # Преобразуем каждую подпись нимфы в строку римских символов по текущему ключу
        decoded_labels = []
        for locus, words, teeth in items:
            chars = [mapping.get(t, "?") for t in teeth]
            decoded_labels.append("".join(chars))

        # Проверяем оба направления (по кругу и против) и все стартовые сдвиги
        best_for_ring = 0
        best_desc = ""
        for rev_name, seq in (("Прямо", decoded_labels), ("Обратно", list(reversed(decoded_labels)))):
            for shift in range(n):
                shifted = seq[shift:] + seq[:shift]
                # Сравниваем с 1..n (внутреннее кольцо) и с 16..(15+n) (внешнее кольцо)
                for offset in (0, 15):
                    hits = 0
                    for i in range(min(n, 30 - offset)):
                        target_rom = ROMAN_SEQ[offset + i]
                        cand = shifted[i]
                        # Точное совпадение или совпадение без учета разделителя '?'
                        cand_clean = cand.replace("?", "")
                        if cand_clean == target_rom and cand_clean != "":
                            hits += 1
                    if hits > best_for_ring:
                        best_for_ring = hits
                        best_desc = f"{folio}[кольцо {r_idx}, {rev_name}, сдвиг={shift}, старт={offset+1}]: {shifted[:8]}"

        total_hits += best_for_ring
        total_items += n
        if best_for_ring >= 3:
            best_ring_examples.append((best_for_ring, n, best_desc))

    best_ring_examples.sort(reverse=True)
    return total_hits, total_items, best_ring_examples

def main():
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    rings = load_zodiac_rings(Path(arg_path))

    print(f"=== 1. ВЫДЕЛЕНО КОЛЕЦ ЗОДИАКА ПО МАРКЕРУ @Lz: {len(rings)} ===")
    tooth_counts = Counter()
    repeat_teeth = set()
    for folio, r_idx, items in rings:
        flat = [t for _, _, ts in items for t in ts]
        tooth_counts.update(flat)
        for i in range(len(flat) - 1):
            if flat[i] == flat[i + 1]:
                repeat_teeth.add(flat[i])
        print(f"  {folio:6s} кольцо #{r_idx}: {len(items):2d} нимф | примеры: {[w for _, w, _ in items[:3]]}")

    # Топ-10 самых частых зубьев в подписях нимф
    top_teeth = [t for t, _ in tooth_counts.most_common(10)]
    print(f"\nТоп-10 зубьев в нимфах: {top_teeth}")
    print(f"Зубья, встречающиеся подряд (кандидаты на I / X / C): {sorted(repeat_teeth)}")

    print("\n=== 2. ПЕРЕБОР КЛЮЧЕЙ РИМСКИХ ЦИФР (I, V, X, L, C) ===")
    # I и X берем из повторяющихся частых зубьев; V, L, C — из топ-10
    repeatable_candidates = [t for t in top_teeth if t in repeat_teeth]
    if len(repeatable_candidates) < 2:
        repeatable_candidates = top_teeth[:5]

    best_score = -1
    best_results = []

    for t_I, t_X in permutations(repeatable_candidates, 2):
        rem = [t for t in top_teeth if t not in (t_I, t_X)]
        for t_V, t_L in permutations(rem[:5], 2):
            mapping = {t_I: "I", t_X: "X", t_V: "V", t_L: "L"}
            hits, total, examples = score_mapping(mapping, rings)
            if hits > best_score:
                best_score = hits
            best_results.append((hits, total, mapping, examples))

    best_results.sort(key=lambda x: x[0], reverse=True)

    for rank, (hits, total, mp, examples) in enumerate(best_results[:3], 1):
        inv_mp = {v: k for k, v in mp.items()}
        print(f"\n--- ТОП-{rank} КЛЮЧ (совпадений: {hits} из {total} нимф) ---")
        print(
            f"  I = ЗУБ {inv_mp['I']:02d} ({LATIN_27[inv_mp['I']]}) | "
            f"V = ЗУБ {inv_mp['V']:02d} ({LATIN_27[inv_mp['V']]}) | "
            f"X = ЗУБ {inv_mp['X']:02d} ({LATIN_27[inv_mp['X']]}) | "
            f"L = ЗУБ {inv_mp['L']:02d} ({LATIN_27[inv_mp['L']]})"
        )
        for h, n, desc in examples[:5]:
            print(f"    [{h:2d}/{n:2d}] {desc}")

if __name__ == "__main__":
    main()
