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
            if "L0" in locus:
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
                basins_seqs[folio].append(words)

    return zodiac_seqs, basins_seqs


def encode_label_tokens(words: list, codec: RosetteVolvelleCodec, is_first: bool, stepping: bool) -> list:
    """
    Кодирует ярлык (1 или 2 слова):
    Если 2 слова — каждое слово даёт свою пару (R2, R4).
    Если 1 слово — даёт 4 состояния [R1, R2, R3, R4].
    """
    if not stepping:
        codec.reset_full(stopper_idx=0, to_center=True)
    toks = []
    for w_idx, w in enumerate(words):
        try:
            dec = codec.decode_word(
                w,
                is_new_entry=(not stepping or (is_first and w_idx == 0)),
                is_line_end=(w_idx == len(words) - 1),
            )
            if dec.get("code"):
                r1, r2, r3, r4 = map(int, dec["code"].split("."))
                st = dec["step"] % 4 if stepping else 0
                toks.extend([f"R1_{(r1 + st) % 8}", f"R2_{r2}", f"R3_{r3}", f"R4_{(r4 + st) % 8}"])
                continue
        except ValueError:
            pass
        toks.extend([f"CH_{ch}" for ch in w[:4]])
    return toks[:6]


def align_best_per_folio(
    zodiac_seqs: dict,
    basins_seqs: dict,
    codec: RosetteVolvelleCodec,
    mode: str,
    stepping: bool,
) -> tuple[float, dict, list]:
    """
    mode:
      - 'PURE_ROMAN': только чистые римские цифры I..XXX (без константного префикса)
      - 'SEP_VAL_ROMAN': 1-й слот = 'V' (Valva), начиная со 2-го слота = чистая римская цифра I..XXX
    """
    # Сначала собираем глобальные голоса при фиксированном нулевом сдвиге, затем оптимизируем сдвиг каждого листа
    folios_data = []
    for f, wlist in sorted(zodiac_seqs.items()):
        if len(wlist) >= 12:
            folios_data.append(("Z", f, [[w] for w in wlist]))
    for f, wlist in sorted(basins_seqs.items()):
        if len(wlist) >= 5:
            folios_data.append(("B", f, wlist))

    offsets = {f: 0 for _, f, _ in folios_data}

    # 3 итерации EM-выравнивания сдвигов каждого листа под единый алфавит машины
    for _ in range(3):
        votes = defaultdict(Counter)
        for sec, f, items in folios_data:
            n = len(items)
            off = offsets[f]
            shifted = items[off:] + items[:off]
            codec.reset_full(stopper_idx=0, to_center=True)
            for idx, words in enumerate(shifted):
                r_num = ROMAN_1_TO_30[idx % 30]
                target = r_num if mode == "PURE_ROMAN" else ("V" + r_num if sec == "B" else "G" + r_num)
                toks = encode_label_tokens(words, codec, is_first=(idx == 0), stepping=stepping)
                k = min(len(target), len(toks))
                for t, ch in zip(toks[:k], target[:k]):
                    votes[t][ch] += 1

        cur_map = {t: cnt.most_common(1)[0][0] for t, cnt in votes.items()}

        # Подбираем лучший циклический сдвиг для каждого листа отдельно
        for sec, f, items in folios_data:
            n = len(items)
            best_f = None
            for cand_off in range(n):
                shifted = items[cand_off:] + items[:cand_off]
                codec.reset_full(stopper_idx=0, to_center=True)
                hits, tot = 0, 0
                for idx, words in enumerate(shifted):
                    r_num = ROMAN_1_TO_30[idx % 30]
                    target = r_num if mode == "PURE_ROMAN" else ("V" + r_num if sec == "B" else "G" + r_num)
                    toks = encode_label_tokens(words, codec, is_first=(idx == 0), stepping=stepping)
                    k = min(len(target), len(toks))
                    for t, ch in zip(toks[:k], target[:k]):
                        if cur_map.get(t) == ch:
                            hits += 1
                        tot += 1
                sc = hits / max(1, tot)
                if best_f is None or sc > best_f[0]:
                    best_f = (sc, cand_off)
            offsets[f] = best_f[1]

    # Финальный подсчёт точности и примеров
    final_votes = defaultdict(Counter)
    total = 0
    demo_rows = []
    for sec, f, items in folios_data:
        off = offsets[f]
        shifted = items[off:] + items[:off]
        codec.reset_full(stopper_idx=0, to_center=True)
        for idx, words in enumerate(shifted):
            r_num = ROMAN_1_TO_30[idx % 30]
            target = r_num if mode == "PURE_ROMAN" else ("V" + r_num if sec == "B" else "G" + r_num)
            toks = encode_label_tokens(words, codec, is_first=(idx == 0), stepping=stepping)
            k = min(len(target), len(toks))
            for t, ch in zip(toks[:k], target[:k]):
                final_votes[t][ch] += 1
                total += 1
            if f in ("f82r", "f67r2") and idx < 8:
                demo_rows.append((f, " ".join(words), target, toks[:k]))

    final_map = {t: cnt.most_common(1)[0][0] for t, cnt in final_votes.items()}
    consistent = sum(cnt.most_common(1)[0][1] for cnt in final_votes.values())
    return consistent / max(1, total), final_map, demo_rows


def run_verification(corpus_path: Path):
    zodiac_seqs, basins_seqs = extract_sequences(corpus_path)
    codec = RosetteVolvelleCodec(use_rosette_graph=True)

    for mode in ("PURE_ROMAN", "SEP_VAL_ROMAN"):
        for stepping in (False, True):
            acc, mp, demos = align_best_per_folio(zodiac_seqs, basins_seqs, codec, mode, stepping)

            # Честный контроль Монте-Карло с тем же самым EM-выравниванием сдвигов!
            rng = random.Random(42)
            rand_accs = []
            for _ in range(20):
                z_shuf = {f: rng.sample(w, len(w)) for f, w in zodiac_seqs.items()}
                b_shuf = {f: rng.sample(w, len(w)) for f, w in basins_seqs.items()}
                ra, _, _ = align_best_per_folio(z_shuf, b_shuf, codec, mode, stepping)
                rand_accs.append(ra)

            mean_r = sum(rand_accs) / len(rand_accs)
            std_r = (sum((x - mean_r) ** 2 for x in rand_accs) / len(rand_accs)) ** 0.5
            z_sc = (acc - mean_r) / max(1e-6, std_r)

            print(f"=== РЕЖИМ: {mode} | stepping={stepping} ===")
            print(f"  Точность: {100*acc:.2f}% | Контроль (с тем же EM): {100*mean_r:.2f}% ± {100*std_r:.2f}% | Z-score = {z_sc:+.2f}")
            if z_sc > 1.5:
                for f, w_str, tgt, toks in demos:
                    dec = "".join(mp.get(t, "?") for t in toks)
                    print(f"    [{f}] {w_str:14s} -> Ожидалось: {tgt:6s} | Декод: {dec}")
            print()


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_verification(Path(arg_path))
