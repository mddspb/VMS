import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

ROMAN_1_TO_15 = [
    "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
    "XI", "XII", "XIII", "XIV", "XV"
]
ROMAN_1_TO_10 = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]

def extract_all_labels(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    folios = defaultdict(list)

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
            if "L" not in locus:
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if words:
                folios[folio].append((locus, words))
    return folios

def label_to_tokens(words: list, codec: RosetteVolvelleCodec) -> list:
    """
    Возвращает последовательность узлов/компонентов кодека для ярлыка.
    Если в ярлыке есть одиночный символ (например, 'y' в 'okain y kal' или 's' на f75v),
    выделяем его отдельный токен.
    """
    toks = []
    for w in words:
        codec.reset_full(stopper_idx=0, to_center=True)
        try:
            dec = codec.decode_word(w, is_new_entry=True, is_line_end=True)
            if dec.get("code"):
                r1, r2, r3, r4 = map(int, dec["code"].split("."))
                if len(w) == 1:
                    toks.append(f"SINGLE_{w}")
                else:
                    toks.extend([f"R2_{r2}", f"R4_{r4}"])
                continue
        except ValueError:
            pass
        if len(w) == 1:
            toks.append(f"SINGLE_{w}")
        else:
            toks.extend([f"CH_{w[0]}", f"CH_{w[-1]}"])
    return toks

def test_cycle_scale(folios: dict, codec: RosetteVolvelleCodec, cycle: list, label: str):
    """
    Проверяет гипотезу: метки на каждом листе следуют циклу римских чисел (I..XV или I..X)
    с возможным сдвигом начала и направлением обхода (CW / CCW).
    """
    target_folios = {f: items for f, items in folios.items() if len(items) >= 8}

    def eval_fit(data_dict):
        votes = defaultdict(Counter)
        total = 0
        for f, items in sorted(data_dict.items()):
            # Выбираем лучший сдвиг и направление для данного листа
            best_f = None
            for rev in (False, True):
                seq = list(reversed(items)) if rev else items
                for off in range(len(cycle)):
                    # Считаем локальную согласованность
                    loc_votes = defaultdict(Counter)
                    for idx, (_, words) in enumerate(seq):
                        r_num = cycle[(idx + off) % len(cycle)]
                        toks = label_to_tokens(words, codec)
                        for t, ch in zip(toks[:len(r_num)], r_num[:len(toks)]):
                            loc_votes[t][ch] += 1
                    sc = sum(c.most_common(1)[0][1] for c in loc_votes.values())
                    if best_f is None or sc > best_f[0]:
                        best_f = (sc, rev, off)

            _, best_rev, best_off = best_f
            seq = list(reversed(items)) if best_rev else items
            for idx, (_, words) in enumerate(seq):
                r_num = cycle[(idx + best_off) % len(cycle)]
                toks = label_to_tokens(words, codec)
                for t, ch in zip(toks[:len(r_num)], r_num[:len(toks)]):
                    votes[t][ch] += 1
                    total += 1

        acc = sum(c.most_common(1)[0][1] for c in votes.values()) / max(1, total)
        mp = {t: (c.most_common(1)[0][0], c.most_common(1)[0][1], sum(c.values())) for t, c in votes.items()}
        return acc, mp

    real_acc, real_map = eval_fit(target_folios)

    rng = random.Random(42)
    rand_accs = []
    for _ in range(25):
        shuf = {f: rng.sample(items, len(items)) for f, items in target_folios.items()}
        ra, _ = eval_fit(shuf)
        rand_accs.append(ra)

    mean_r = sum(rand_accs) / len(rand_accs)
    std_r = (sum((x - mean_r) ** 2 for x in rand_accs) / len(rand_accs)) ** 0.5
    z = (real_acc - mean_r) / max(1e-6, std_r)

    print(f"=== ГИПОТЕЗА: {label} (шкала {' -> '.join(cycle[:5])} ... {cycle[-1]}) ===")
    print(f"  Согласованность: {100*real_acc:.2f}% | Контроль: {100*mean_r:.2f}% ± {100*std_r:.2f}% | Z-score = {z:+.2f}")
    print("  Отображение одиночных символов (SINGLE_x) и шин (R2 / R4):")
    for k in sorted(real_map.keys()):
        if k.startswith(("SINGLE_", "R2_", "R4_")):
            ch, hits, tot = real_map[k]
            print(f"    {k:10s} -> '{ch}' ({hits}/{tot} = {100*hits/max(1,tot):.0f}%)")
    print()

def main(corpus_path: Path):
    folios = extract_all_labels(corpus_path)
    codec = RosetteVolvelleCodec(use_rosette_graph=True)

    print("=== ОДИНОЧНЫЕ СИМВОЛЫ ВО ВСЕХ ЯРЛЫКАХ МАТЕРИНСКОГО КОРПУСА (f67-f84) ===")
    singles = Counter()
    single_contexts = defaultdict(list)
    for f, items in sorted(folios.items()):
        for loc, words in items:
            for w in words:
                if len(w) == 1:
                    singles[w] += 1
                    if len(single_contexts[w]) < 5:
                        single_contexts[w].append(f"{f}.{loc}:{' '.join(words)}")
    for ch, cnt in singles.most_common():
        print(f"  Символ '{ch}' ({cnt:2d}x) | Примеры: {', '.join(single_contexts[ch])}")
    print()

    test_cycle_scale(folios, codec, ROMAN_1_TO_15, "ДВА КОЛЬЦА ПО 15° (I..XV)")
    test_cycle_scale(folios, codec, ROMAN_1_TO_10, "ТРИ ДЕКАДЫ ПО 10° (I..X)")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    main(Path(arg_path))
