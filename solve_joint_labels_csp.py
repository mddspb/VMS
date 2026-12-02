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


def extract_all_panel_sequences(corpus_path: Path):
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
                # В Бассейнах каждая подпись девушки — это 1 или 2 слова (например, "dal shd" или "qokal")
                basins_seqs[folio].append("".join(words))

    return zodiac_seqs, basins_seqs


def word_to_4_tokens(word: str, codec: RosetteVolvelleCodec, is_first: bool, stepping: bool) -> list:
    if not stepping:
        codec.reset_full(stopper_idx=0, to_center=True)
    try:
        dec = codec.decode_word(word, is_new_entry=(not stepping or is_first), is_line_end=True)
        if dec.get("code"):
            r1, r2, r3, r4 = map(int, dec["code"].split("."))
            return [f"R1_{r1}", f"R2_{r2}", f"R3_{r3}", f"R4_{r4}"]
    except ValueError:
        pass
    padded = (word + "oooo")[:4]
    return [f"RAW_{i}_{ch}" for i, ch in enumerate(padded)]


def build_plaintext_candidates(n: int, prefix: str) -> list:
    """Формирует список из n строк вида 'VALV' + 'I..XXX', приведённых к длине 4 символа на ярлык."""
    out = []
    for i in range(n):
        full = (prefix + ROMAN_1_TO_30[i % 30] + "____")[:4]
        out.append(full)
    return out


def evaluate_joint_hypothesis(
    zodiac_seqs: dict,
    basins_seqs: dict,
    codec: RosetteVolvelleCodec,
    z_prefix: str,
    b_prefix: str,
    stepping: bool,
) -> tuple[float, dict, list]:
    """
    Совместная проверка:
      - Зодиак: z_prefix + I..N
      - Бассейны (девушки-клапаны): b_prefix + I..M
    Оценивает непротиворечивость единого алфавита кодека на всех листах обоих разделов.
    """
    votes = defaultdict(Counter)
    total_chars = 0
    sample_pairs = []

    # 1. Прогон всех полных кругов Зодиака (где >= 12 делений)
    for folio, words in sorted(zodiac_seqs.items()):
        if len(words) < 12:
            continue
        plain_list = build_plaintext_candidates(len(words), z_prefix)
        codec.reset_full(stopper_idx=0, to_center=True)
        for idx, (w, pt) in enumerate(zip(words, plain_list)):
            toks = word_to_4_tokens(w, codec, is_first=(idx == 0), stepping=stepping)
            for t, ch in zip(toks, pt):
                votes[t][ch] += 1
                total_chars += 1

    # 2. Прогон всех листов Бассейнов (где >= 5 девушек-клапанов)
    for folio, words in sorted(basins_seqs.items()):
        if len(words) < 5:
            continue
        plain_list = build_plaintext_candidates(len(words), b_prefix)
        codec.reset_full(stopper_idx=0, to_center=True)
        for idx, (w, pt) in enumerate(zip(words, plain_list)):
            toks = word_to_4_tokens(w, codec, is_first=(idx == 0), stepping=stepping)
            for t, ch in zip(toks, pt):
                votes[t][ch] += 1
                total_chars += 1
            if folio == "f75v" and idx < 10:
                sample_pairs.append((w, pt, toks))

    consistent = sum(cnt.most_common(1)[0][1] for cnt in votes.values())
    mapping = {t: cnt.most_common(1)[0][0] for t, cnt in votes.items()}
    return consistent / max(1, total_chars), mapping, sample_pairs


def run_joint_csp(corpus_path: Path):
    zodiac_seqs, basins_seqs = extract_all_panel_sequences(corpus_path)
    codec = RosetteVolvelleCodec(use_rosette_graph=True)

    print("=== ОБЗОР ЛИСТОВ С ДЕВУШКАМИ-КЛАПАНАМИ (БАССЕЙНЫ f75-f84) ===")
    for f, wlist in sorted(basins_seqs.items()):
        print(f"  {f:6s}: {len(wlist):2d} подписей -> {', '.join(wlist[:6])}...")
    print()

    # Перебираем реалистичные латинские префиксы пульта и клапанов
    z_prefixes = ["", "G", "GR", "ST", "S", "V"]
    b_prefixes = ["VALV", "VAL", "VL", "V", "VA", "C", ""]

    best_overall = None
    for stepping in (False, True):
        for zp in z_prefixes:
            for bp in b_prefixes:
                acc, mp, samples = evaluate_joint_hypothesis(
                    zodiac_seqs, basins_seqs, codec, zp, bp, stepping
                )
                if best_overall is None or acc > best_overall[0]:
                    best_overall = (acc, stepping, zp, bp, mp, samples)

    acc, stp, zp, bp, best_map, samples = best_overall

    # Контроль Монте-Карло (30 случайных перестановок ярлыков на каждом листе)
    rng = random.Random(42)
    rand_accs = []
    for _ in range(30):
        z_shuf = {f: random.sample(w, len(w)) for f, w in zodiac_seqs.items()}
        b_shuf = {f: random.sample(w, len(w)) for f, w in basins_seqs.items()}
        ra, _, _ = evaluate_joint_hypothesis(z_shuf, b_shuf, codec, zp, bp, stp)
        rand_accs.append(ra)

    mean_r = sum(rand_accs) / len(rand_accs)
    std_r = (sum((x - mean_r) ** 2 for x in rand_accs) / len(rand_accs)) ** 0.5
    z_score = (acc - mean_r) / max(1e-6, std_r)

    print("=== ЛУЧШАЯ СОВМЕСТНАЯ МОДЕЛЬ (ЗОДИАК + ДЕВУШКИ-КЛАПАНЫ) ===")
    print(f"  Режим машины: stepping={stp}")
    print(f"  Префикс Зодиака: '{zp}' + I..XXX | Префикс Клапанов: '{bp}' + I..XX")
    print(f"  Согласованность единого алфавита: {100*acc:.2f}% (контроль: {100*mean_r:.2f}% ± {100*std_r:.2f}% | Z-score = {z_score:+.2f})\n")

    print("  Восстановленный алфавит кодека (Узел -> Латинская буква):")
    for k in sorted(best_map.keys()):
        if not k.startswith("RAW_"):
            print(f"    {k:6s} -> '{best_map[k]}'")

    print("\n  Пример расшифровки первых 10 клапанов на листе f75v:")
    for w, target_pt, toks in samples:
        dec_str = "".join(best_map.get(t, "?") for t in toks)
        print(f"    Войнич: {w:12s} | Ожидалось: {target_pt:6s} | Декодировано кодеком: {dec_str}")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_joint_csp(Path(arg_path))
