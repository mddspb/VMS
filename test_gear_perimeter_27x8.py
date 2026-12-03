import re
import sys
import math
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# Средневековый 27-значный латинский ряд (последовательно по периметру шестерни)
LATIN_27 = [
    "A", "B", "C", "D", "E", "F", "G", "H", "I",
    "K", "L", "M", "N", "O", "P", "Q", "R", "S",
    "T", "V", "X", "Y", "Z", "&", "9", "4", "3"
]

# Эталонные относительные частоты (в %) для 27 знаков средневековой латыни XV века
# (с учетом тироновских сокращений: & = et, 9 = con/cum, 4 = rum, 3 = us/est)
LATIN_27_FREQ = {
    "E": 11.2, "I": 10.5, "A": 8.4, "T": 7.8, "S": 7.4, "N": 6.6,
    "O": 6.4,  "R": 6.2,  "V": 6.0, "L": 4.2, "C": 4.0, "M": 3.8,
    "D": 3.2,  "P": 2.8,  "G": 1.6, "B": 1.5, "Q": 1.4, "F": 1.1,
    "H": 0.9,  "X": 0.5,  "K": 0.2, "Y": 0.1, "Z": 0.1,
    "&": 1.2,  "9": 1.0,  "4": 0.9,  "3": 1.0
}

def cosine_sim(vec1: list, vec2: list) -> float:
    dot = sum(a * b for a, b in zip(vec1, vec2))
    n1 = math.sqrt(sum(a * a for a in vec1))
    n2 = math.sqrt(sum(b * b for b in vec2))
    return dot / (n1 * n2) if n1 and n2 else 0.0

def run_full_gear_test(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    node_counts = Counter()       # 0..215
    tooth_counts = Counter()      # 0..26 (nid % 27)
    sector_tooth = defaultdict(Counter)  # sector (0..7) -> tooth (0..26)
    sample_sequences = []         # примеры последовательностей слов (нимфы и подписи)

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

            line_nids = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                nid = dec.get("node_id")
                if nid is not None:
                    total_words += 1
                    node_counts[nid] += 1
                    tooth = nid % 27
                    sector = nid // 27
                    tooth_counts[tooth] += 1
                    sector_tooth[sector][tooth] += 1
                    line_nids.append((w, nid, sector, tooth))

            # Сохраняем строки длиной 4..10 слов для проверки чтения
            if 4 <= len(line_nids) <= 10 and len(sample_sequences) < 15:
                sample_sequences.append((folio, locus, line_nids))

    print(f"=== 1. ОБЩАЯ СТАТИСТИКА 216 ПОЗИЦИЙ (27 x 8) ПО КОРПУСУ ({total_words} СЛОВ) ===")
    print(f"Активных узлов из 216: {len(node_counts)} | Активных зубьев из 27: {len(tooth_counts)}")

    # Выводим частотный профиль 27 зубьев по периметру
    obs_vec = [tooth_counts[t] * 100.0 / total_words for t in range(27)]
    print("\nЗУБ | Доля (%) | Кол-во | Сектора (0..7) распределение")
    print("-" * 75)
    for t in range(27):
        sec_str = " ".join(f"{sector_tooth[s][t]:4d}" for s in range(8))
        print(f" {t:02d} | {obs_vec[t]:7.2f}% | {tooth_counts[t]:6d} | {sec_str}")

    # 2. Проверяем фазовые сдвиги между 8 секторами (0..7)
    print("\n=== 2. ФАЗОВЫЕ СДВИГИ МЕЖДУ 8 СЕКТОРАМИ (0..7) ПО ПЕРИМЕТРУ mod 27 ===")
    sec0_vec = [sector_tooth[0][t] for t in range(27)]
    for s in range(8):
        s_vec = [sector_tooth[s][t] for t in range(27)]
        best_shift, best_sim = 0, -1.0
        for sh in range(27):
            shifted = s_vec[sh:] + s_vec[:sh]
            sim = cosine_sim(sec0_vec, shifted)
            if sim > best_sim:
                best_sim = sim
                best_shift = sh
        print(f"  Сектор {s} (узлы {s*27:3d}..{s*27+26:3d}): лучший сдвиг к Сектору 0 = +{best_shift:02d} (сходство = {best_sim:.3f})")

    # 3. Перебор всех 54 положений (27 сдвигов x 2 направления) 27-символьного латинского ряда
    print("\n=== 3. НАЛОЖЕНИЕ 27-БУКВЕННОГО ЛАТИНСКОГО ПЕРИМЕТРА (54 ПОЛОЖЕНИЯ ШЕСТЕРНИ) ===")
    target_base = [LATIN_27_FREQ[ch] for ch in LATIN_27]
    alignments = []

    for direction, seq_letters, seq_freq in (
        ("ПО ЧАСОВОЙ (+1)", LATIN_27, target_base),
        ("ПРОТИВ ЧАСОВОЙ (-1)", list(reversed(LATIN_27)), list(reversed(target_base)))
    ):
        for shift in range(27):
            shifted_freq = seq_freq[shift:] + seq_freq[:shift]
            shifted_lets = seq_letters[shift:] + seq_letters[:shift]
            sim = cosine_sim(obs_vec, shifted_freq)
            alignments.append((sim, direction, shift, shifted_lets))

    alignments.sort(reverse=True)
    for rank, (sim, direction, shift, lets) in enumerate(alignments[:5], 1):
        mapping_preview = " ".join(f"{t:02d}:{lets[t]}" for t in range(27))
        print(f"\nТОП-{rank} | Сходство с латынью: {sim:.4f} | {direction} | Сдвиг = {shift:02d} (Буква A = ЗУБ {lets.index('A'):02d})")
        print(f"  Периметр: {mapping_preview}")

    # 4. Пробное чтение строк для ТОП-1 положения шестерни
    best_lets = alignments[0][3]
    print("\n=== 4. ПРОБНОЕ ДЕКОДИРОВАНИЕ СТРОК ДЛЯ ТОП-1 ПОЛОЖЕНИЯ ШЕСТЕРНИ ===")
    for folio, locus, line_nids in sample_sequences[:10]:
        voy_str = " ".join(w for w, _, _, _ in line_nids)
        lat_str = "".join(best_lets[t] for _, _, _, t in line_nids)
        teeth_str = "-".join(f"{t:02d}" for _, _, _, t in line_nids)
        print(f"  {folio:6s} [{locus:8s}] -> {lat_str:12s} | зубья: {teeth_str:28s} | {voy_str}")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_full_gear_test(Path(arg_path))
