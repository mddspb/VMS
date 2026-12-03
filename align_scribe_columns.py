import re
import sys
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

def test_exact_alignment(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    for target_folio in ("f49v", "f66r"):
        margins = []
        text_lines = []
        with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                m = line_pattern.match(line)
                if not m:
                    continue
                folio, locus, trans, raw = m.groups()
                if folio != target_folio or (trans and trans != "H"):
                    continue

                clean = re.sub(r"\{[^}]*\}", "", raw)
                clean = re.sub(r"<[^>]*>", "", clean)
                clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
                clean = re.sub(r"[.,]+", " ", clean)
                words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
                if not words:
                    continue

                if "L0" in locus:
                    # Берём только одиночные маргинальные символы (длиной 1-2 буквы)
                    if len(words) == 1 and len(words[0]) <= 2:
                        margins.append((locus, words[0]))
                elif "P" in locus:
                    text_lines.append((locus, words))

        print(f"=== ТОЧНОЕ ВЫРАВНИВАНИЕ КОЛОНКИ КЛЮЧЕЙ НА ЛИСТЕ {target_folio} ===")
        print(f"Одиночных ключей на поле: {len(margins)} | Строк текста: {len(text_lines)}")
        for shift in range(-2, 4):
            hits = 0
            first_word_hits = 0
            total = 0
            for idx, (m_loc, m_key) in enumerate(margins):
                t_idx = idx + shift
                if 0 <= t_idx < len(text_lines):
                    total += 1
                    t_words = text_lines[t_idx][1]
                    if any(m_key in w for w in t_words):
                        hits += 1
                    if m_key in t_words[0]:
                        first_word_hits += 1
            if total > 0:
                print(
                    f"  Сдвиг {shift:+2d} строк: вхождение в строку = {hits:2d}/{total} ({100*hits/total:4.1f}%) | "
                    f"в 1-е слово строки = {first_word_hits:2d}/{total} ({100*first_word_hits/total:4.1f}%)"
                )
        print()

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    test_exact_alignment(Path(arg_path))
