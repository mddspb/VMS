import re
import sys
from collections import Counter
from pathlib import Path

def check_f76r_margin_correlation(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    blocks = []
    cur_label = None
    cur_words = []

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if folio != "f76r" or (trans and trans != "H"):
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if not words:
                continue

            if "L0" in locus:
                if cur_label is not None:
                    blocks.append((cur_label, cur_words))
                cur_label = words[0]
                cur_words = []
            elif cur_label is not None:
                cur_words.extend(words)

    if cur_label is not None:
        blocks.append((cur_label, cur_words))

    print("=== КОРРЕЛЯЦИЯ МАРГИНАЛЬНОГО КЛЮЧА (*L0) И СЛОВ АБЗАЦА НА ЛИСТЕ f76r ===")
    for idx, (lbl, wlist) in enumerate(blocks, 1):
        contains_lbl = sum(1 for w in wlist if lbl in w)
        starts_lbl = sum(1 for w in wlist if w.startswith(lbl))
        top3 = Counter(wlist).most_common(4)
        print(
            f"  Блок #{idx} [Метка на поле: '{lbl}'] | Слов: {len(wlist):2d} | "
            f"Начинаются с '{lbl}': {starts_lbl:2d} ({100*starts_lbl/max(1,len(wlist)):4.1f}%) | "
            f"Топ слова: {', '.join(f'{w}({c})' for w, c in top3)}"
        )

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    check_f76r_margin_correlation(Path(arg_path))

