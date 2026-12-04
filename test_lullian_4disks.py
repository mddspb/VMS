import re
import sys
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# 4 кольца машины Луллия (0 = пустое/нейтральное окно пропуска!)
# R1 (8 позиций: 0=пропуск + 7 частых начальных букв/согласных)
RING_1 = ["", "C", "P", "T", "S", "D", "F", "M"]
# R2 (9 позиций: 0=пропуск + 8 гласных и сонорных корня)
RING_2 = ["", "A", "E", "I", "O", "V", "R", "L", "N"]
# R3 (3 позиции: 0=пропуск + 2 связки)
RING_3 = ["", "T", "S"]
# R4 (8 позиций: 0=пропуск + 7 латинских окончаний / флексий)
RING_4 = ["", "S", "M", "R", "T", "E", "I", "O"]

def decode_lullian_word(r_tup):
    r1, r2, r3, r4 = r_tup
    return f"{RING_1[r1]}{RING_2[r2]}{RING_3[r3]}{RING_4[r4]}"

def run_lullian_diagnostic(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    single_letter_states = Counter()
    single_letter_words = Counter()
    baths_chains = []
    zodiac_chains = []
    f1r_lines = []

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
            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            seq = []
            for idx, w in enumerate(words):
                # Для одиночных подписей клапанов и нимф сбрасываем перед словом
                if idx == 0 or (75 <= f_num <= 84 and "L" in locus) or (70 <= f_num <= 73 and "Lz" in locus):
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    r_tup = tuple(int(x) for x in dec["code"].split("."))
                    seq.append((w, r_tup, dec["node_id"]))
                    if len(w) == 1:
                        single_letter_states[(w, r_tup)] += 1
                        single_letter_words[w] += 1

            if not seq:
                continue

            if folio == "f1r" and len(f1r_lines) < 8:
                f1r_lines.append((locus, seq))
            elif 75 <= f_num <= 84 and "L" in locus:
                baths_chains.append((folio, locus, seq))
            elif 70 <= f_num <= 73 and "Lz" in locus:
                zodiac_chains.append((folio, locus, seq))

    print("=== 1. КАК ВЕДУТ СЕБЯ ОДНОБУКВЕННЫЕ СЛОВА НА 4 ДИСКАХ (r1, r2, r3, r4) ===")
    print(f"Всего однобуквенных токенов в корпусе: {sum(single_letter_words.values())}")
    for (w, r_tup), cnt in single_letter_states.most_common(15):
        lull = decode_lullian_word(r_tup) or "[ПУСТО/СБРОС]"
        print(f"  слово '{w}' ({cnt:3d}x) -> диски {r_tup} | чтение Луллия: {lull}")

    print("\n=== 2. ЦЕПОЧКИ ДЕВУШЕК-КЛАПАНОВ В БАССЕЙНАХ (f75r..f84v, метки L) ===")
    prev_r = None
    for folio, locus, seq in baths_chains[:18]:
        items_str = []
        for w, r_tup, nid in seq:
            diff = ""
            if prev_r is not None:
                changed = [f"r{i+1}:{prev_r[i]}->{r_tup[i]}" for i in range(4) if prev_r[i] != r_tup[i]]
                diff = f" [сдвиг: {', '.join(changed) if changed else 'НЕТ'}]"
            items_str.append(f"{w}={r_tup}({decode_lullian_word(r_tup)}){diff}")
            prev_r = r_tup
        print(f"  {folio:6s} [{locus:6s}]: " + " | ".join(items_str))

    print("\n=== 3. ПЕРВЫЕ СТРОКИ f1r В 4-ДИСКОВОЙ МАШИНЕ ЛУЛЛИЯ ===")
    for locus, seq in f1r_lines[:6]:
        raw_w = " ".join(w for w, _, _ in seq)
        regs_s = " ".join(f"{r[0]}.{r[1]}.{r[2]}.{r[3]}" for _, r, _ in seq)
        lat_s = " ".join(decode_lullian_word(r) or "." for _, r, _ in seq)
        print(f"  [{locus:6s}] {lat_s}")
        print(f"           диски: {regs_s}")
        print(f"           текст: {raw_w}\n")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    run_lullian_diagnostic(Path(arg_path))
