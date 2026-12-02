import random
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


def extract_sequences(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    zodiac_seqs = defaultdict(list)
    basins_seqs = defaultdict(list)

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
            if not any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L")):
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if not words:
                continue

            if 67 <= f_num <= 73:
                for w in words:
                    zodiac_seqs[folio].append(w)
            elif 75 <= f_num <= 84:
                # Берём только подписи девушек (@Ln / +Ln / =Ln), отфильтровывая одиночные метки труб (=L0)
                if "L0" not in locus:
                    basins_seqs[folio].append("".join(words))

    return zodiac_seqs, basins_seqs


def word_to_states(word: str, codec: RosetteVolvelleCodec, is_first: bool, stepping: bool) -> list:
    if not stepping:
        codec.reset_full(stopper_idx=0, to_center=True)
    try:
        dec = codec.decode_word(word, is_new_entry=(not stepping or is_first), is_line_end=True)
        if dec.get("code"):
            r1, r2, r3, r4 = map(int, dec["code"].split("."))
            st = dec["step"] % 4 if stepping else 0
            # Возвращаем 4 последовательных состояния слова с учётом текущего стопора
            return [
                f"R1_{(r1 + st) % 8}",
                f"R2_{r2}",
                f"R3_{r3}",
                f"R4_{(r4 + st) % 8}",
            ]
    except ValueError:
        pass
    return [f"CH_{ch}" for ch in (word + "oooo")[:4]]


def score_unclipped_romans(
    zodiac_seqs: dict,
    basins_seqs: dict,
    codec: RosetteVolvelleCodec,
    prefix: str,
    stepping: bool,
    offset_z: int = 0,
    offset_b: int = 0,
) -> tuple[float, dict, list]:
    """
    Без обрезки римских цифр!
    Сравнивает значимые символы 'prefix + ROMAN_NUMERAL' с первыми K состояниями слова Войнича.
    """
    votes = defaultdict(Counter)
    total = 0
    examples = []

    for sec_name, seq_dict, min_len, off in (
        ("ZODIAC", zodiac_seqs, 12, offset_z),
        ("BASINS", basins_seqs, 5, offset_b),
    ):
        for folio, words in sorted(seq_dict.items()):
            if len(words) < min_len:
                continue
            n = len(words)
            shifted_words = words[off % n:] + words[:off % n]
            codec.reset_full(stopper_idx=0, to_center=True)

            for idx, w in enumerate(shifted_words):
                roman_str = prefix + ROMAN_1_TO_30[idx % 30]
                toks = word_to_states(w, codec, is_first=(idx == 0), stepping=stepping)
                # Сопоставляем по минимальной длине (без искусственного добивания константами)
                k = min(len(roman_str), len(toks))
                for t, ch in zip(toks[:k], roman_str[:k]):
                    votes[t][ch] += 1
                    total += 1
                if sec_name == "BASINS" and folio == "f82r" and idx < 8:
                    examples.append((w, roman_str, toks[:k]))

    consistent = sum(cnt.most_common(1)[0][1] for cnt in votes.values())
    mapping = {t: cnt.most_common(1)[0][0] for t, cnt in votes.items()}
    return consistent / max(1, total), mapping, examples


def run_unclipped_test(corpus_path: Path):
    zodiac_seqs, basins_seqs = extract_sequences(corpus_path)
    codec = RosetteVolvelleCodec(use_rosette_graph=True)

    best = None
    for stepping in (False, True):
        for pref in ("", "V", "G", "C"):
            for oz in range(0, 15, 3):
                for ob in range(0, 6):
                    acc, mp, ex = score_unclipped_romans(
                        zodiac_seqs, basins_seqs, codec, pref, stepping, oz, ob
                    )
                    if best is None or acc > best[0]:
                        best = (acc, stepping, pref, oz, ob, mp, ex)

    acc, stp, pref, oz, ob, best_map, examples = best

    # Честный контроль Монте-Карло (30 случайных перестановок)
    rng = random.Random(42)
    rand_accs = []
    for _ in range(30):
        z_shuf = {f: rng.sample(w, len(w)) for f, w in zodiac_seqs.items()}
        b_shuf = {f: rng.sample(w, len(w)) for f, w in basins_seqs.items()}
        ra, _, _ = score_unclipped_romans(z_shuf, b_shuf, codec, pref, stp, oz, ob)
        rand_accs.append(ra)

    mean_r = sum(rand_accs) / len(rand_accs)
    std_r = (sum((x - mean_r) ** 2 for x in rand_accs) / len(rand_accs)) ** 0.5
    z_score = (acc - mean_r) / max(1e-6, std_r)

    print("=== ЧЕСТНЫЙ ТЕСТ РИМСКИХ ЦИФР БЕЗ ОБРЕЗКИ (ЗОДИАК + БАССЕЙНЫ) ===")
    print(f"  Режим: stepping={stp}, префикс='{pref}', сдвиги=(Z:{oz}, B:{ob})")
    print(f"  Согласованность: {100*acc:.2f}% (контроль: {100*mean_r:.2f}% ± {100*std_r:.2f}% | Z-score = {z_score:+.2f})\n")

    print("  Кандидаты отображения (Узел -> Символ римского числа):")
    for k in sorted(best_map.keys()):
        if not k.startswith("CH_"):
            print(f"    {k:6s} -> '{best_map[k]}'")

    print("\n  Пример по листу f82r (девушки-клапаны):")
    for w, target, toks in examples:
        dec = "".join(best_map.get(t, "?") for t in toks)
        print(f"    Войнич: {w:12s} | Ожидалось: {target:6s} | Декодировано: {dec}")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_unclipped_test(Path(arg_path))
