import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


def classify_section(folio: str) -> str:
    m = re.search(r"\d+", folio)
    if not m:
        return "other"
    num = int(m.group())
    if 1 <= num <= 57:
        return "herbal"
    if 67 <= num <= 73:
        return "zodiac"
    if 75 <= num <= 84:
        return "basins"
    if 85 <= num <= 86:
        return "rosettes"
    if 103 <= num <= 116:
        return "recipes"
    return "other"


def detect_gallows(word: str) -> str:
    low = word.lower()
    for comp in ("ckh", "cth", "cph", "cfh"):
        if comp in low:
            return f"COMP_{comp}"
    for g in ("k", "t", "p", "f"):
        if low.startswith(g) or (len(low) > 2 and low[1] == g and low[0] in "oqdys"):
            return f"GALLOWS_{g}"
    return "NONE"


def detect_terminal_class(word: str) -> tuple:
    low = word.lower()
    if low.endswith(("m", "g")):
        return "HOLD_m_g", low[-1]
    if low.endswith("n"):
        return "HOLD_n", "in/n"
    if low.endswith("y"):
        return "STEP_y", "dy/y"
    if low.endswith(("r", "l", "s")):
        return "SHIFT_r_l_s", low[-1]
    return "OTHER", low[-2:] if len(low) >= 2 else low


def analyze_corpus(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    gallows_by_sec = defaultdict(Counter)
    line_end_classes = Counter()
    line_end_before_gallows = Counter()
    line_end_before_regular = Counter()
    total_lines = 0

    prev_end_class = None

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

            sec = classify_section(folio)
            is_para = (",@P" in locus) or ("<%>" in raw)

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            total_lines += 1
            first_g = detect_gallows(words[0])
            if is_para or first_g != "NONE":
                gallows_by_sec[sec][first_g] += 1

            # Смотрим, как предыдущая строка передала эстафету текущей
            if prev_end_class is not None:
                if first_g != "NONE":
                    line_end_before_gallows[prev_end_class] += 1
                else:
                    line_end_before_regular[prev_end_class] += 1

            end_cls, _ = detect_terminal_class(words[-1])
            line_end_classes[end_cls] += 1
            prev_end_class = end_cls

    print(f"Всего проанализировано строк (транскрибер H): {total_lines}\n")

    print("=== 1. РАСПРЕДЕЛЕНИЕ НАЧАЛЬНЫХ ВИСЕЛИЦ ПО СЕКЦИЯМ ===")
    for sec in ("herbal", "zodiac", "basins", "rosettes", "recipes"):
        cnt = gallows_by_sec[sec]
        tot = sum(cnt.values())
        if tot == 0:
            continue
        top_str = ", ".join(f"{k}: {v} ({100*v/tot:.1f}%)" for k, v in cnt.most_common())
        print(f"  [{sec:8s}] (всего={tot:3d}) -> {top_str}")

    print("\n=== 2. ФИНАЛЬНЫЕ ОГРАНИЧИТЕЛИ В КОНЦЕ СТРОК ===")
    for cls, v in line_end_classes.most_common():
        b_gal = line_end_before_gallows[cls]
        b_reg = line_end_before_regular[cls]
        print(f"  {cls:14s}: всего={v:4d} ({100*v/total_lines:4.1f}%) | перед новой виселицей={b_gal:3d} | перед продолжением={b_reg:4d}")


if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    analyze_corpus(Path(arg_path))
