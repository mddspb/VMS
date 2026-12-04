import re
import sys
import math
from itertools import product
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

LATIN_24 = [
    "A", "B", "C", "D", "E", "F", "G", "H",
    "I", "K", "L", "M", "N", "O", "P", "Q",
    "R", "S", "T", "V", "X", "Y", "Z", "&"
]

LATIN_24_FREQ = {
    "E": 11.5, "I": 10.8, "A": 8.6, "T": 8.0, "S": 7.6, "N": 6.8,
    "O": 6.6,  "R": 6.4,  "V": 6.2, "L": 4.3, "C": 4.1, "M": 3.9,
    "D": 3.3,  "P": 2.9,  "G": 1.7, "B": 1.5, "Q": 1.4, "F": 1.1,
    "H": 0.9,  "X": 0.5,  "K": 0.2, "Y": 0.1, "Z": 0.1, "&": 1.5
}

LATIN_BIGRAMS = {
    "ET", "IN", "ER", "ES", "RE", "ON", "AT", "EN", "TI", "TE",
    "OR", "AL", "AR", "IS", "VS", "VM", "DE", "AD", "QV", "SE",
    "NT", "IT", "TA", "RA", "LA", "RO", "CO", "NE", "RI", "DI"
}

LATIN_WORDS_3 = {
    "EST", "NON", "PER", "CVM", "QVI", "QVE", "SED", "PRO", "SVB",
    "SINE", "ITEM", "VALE", "SOL", "LVNA", "ASTR", "HERB", "AQVA", "IGNI"
}

def cosine_sim(v1, v2):
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(b * b for b in v2))
    return dot / (n1 * n2) if n1 and n2 else 0.0

def run_4disk_gear_search(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    all_lines_regs = []
    reg_tuples_count = Counter()
    total_words = 0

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

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            line_regs = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    r_tup = tuple(int(x) for x in dec["code"].split("."))
                    reg_tuples_count[r_tup] += 1
                    total_words += 1
                    line_regs.append(r_tup)

            if len(line_regs) >= 4:
                all_lines_regs.append((folio, locus, line_regs))

    print(f"Уникальных состояний 4 дисков (r1,r2,r3,r4): {len(reg_tuples_count)} | Всего слов: {total_words}")

    # Перебираем передаточные шаги дисков (a, b, c, d) на 24-зубом ободе
    # Для скорости берем естественные делители/шаги 24: {1, 2, 3, 4, 5, 6, 8, 9, 11, 12, 13, 19, 23}
    step_choices = [1, 2, 3, 4, 5, 8, 9, 11, 13, 19, 23]
    base_freqs = [LATIN_24_FREQ[ch] for ch in LATIN_24]
    eval_lines = [lr for _, _, lr in all_lines_regs[:400]]

    best_hits = []
    # Сначала отбираем лучшие комбинации весов (a, b, c, d) по частотному спектру
    for a, b, c, d in product([1, 3, 5, 8, 11, 13, 19, 23], repeat=4):
        tooth_cnt = [0] * 24
        for (r1, r2, r3, r4), cnt in reg_tuples_count.items():
            idx = (a * r1 + b * r2 + c * r3 + d * r4) % 24
            tooth_cnt[idx] += cnt
        obs_vec = [x * 100.0 / total_words for x in tooth_cnt]

        # Проверяем 24 сдвига для лучшей пары весов
        for shift in range(24):
            shifted_freq = base_freqs[shift:] + base_freqs[:shift]
            f_sim = cosine_sim(obs_vec, shifted_freq)
            if f_sim > 0.86:
                best_hits.append((f_sim, a, b, c, d, shift))

    best_hits.sort(reverse=True)
    print(f"Найдено высокоточных зацеплений (сходство > 0.86): {len(best_hits)}")

    # Топ-50 по частотам прогоняем по латинским биграммам и словам
    scored = []
    for f_sim, a, b, c, d, shift in best_hits[:80]:
        lets = [LATIN_24[(i + shift) % 24] for i in range(24)]
        bg_hits, bg_tot, word_hits, triple_repeats = 0, 0, 0, 0
        for lr in eval_lines:
            s = "".join(lets[(a * r1 + b * r2 + c * r3 + d * r4) % 24] for r1, r2, r3, r4 in lr)
            for j in range(len(s) - 1):
                bg_tot += 1
                if s[j:j+2] in LATIN_BIGRAMS:
                    bg_hits += 1
            for j in range(len(s) - 2):
                if s[j] == s[j+1] == s[j+2]:
                    triple_repeats += 1
                if s[j:j+3] in LATIN_WORDS_3:
                    word_hits += 1
        bg_rate = (bg_hits * 100.0 / bg_tot) if bg_tot else 0.0
        # Штрафуем за неестественные тройные повторы одной буквы
        score = f_sim * 0.4 + (bg_rate / 30.0) * 0.4 + (word_hits / 50.0) * 0.2 - (triple_repeats / 200.0)
        scored.append((score, f_sim, bg_rate, word_hits, triple_repeats, a, b, c, d, shift, lets))

    scored.sort(reverse=True)
    print("\n=== ТОП-5 МЕХАНИЗМОВ 4 ДИСКОВ НА 24-ЗУБОЙ ШЕСТЕРНЕ ===")
    for rank, (sc, f_sim, bg_rate, wh, tr, a, b, c, d, shift, lets) in enumerate(scored[:5], 1):
        print(f"\nТОП-{rank} | Веса (r1,r2,r3,r4)=({a},{b},{c},{d}) | Сдвиг={shift:02d} | Частоты: {f_sim:.4f} | Биграммы: {bg_rate:.2f}% | Латин.слова: {wh} | Тройн.повторы: {tr}")
        for folio, locus, lr in all_lines_regs[:5]:
            s = "".join(lets[(a * r1 + b * r2 + c * r3 + d * r4) % 24] for r1, r2, r3, r4 in lr)
            print(f"    {folio:6s} [{locus:7s}]: {s}")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_4disk_gear_search(Path(arg_path))
