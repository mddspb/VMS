import re
import sys
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

def analyze_key_columns(corpus_path: Path):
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
                    margins.append((locus, " ".join(words)))
                elif "P" in locus:
                    text_lines.append((locus, words))

        print(f"=== ЛИСТ {target_folio}: СРАВНЕНИЕ МАРГИНАЛЬНОГО КЛЮЧА И СТРОКИ ТЕКСТА ===")
        print(f"Маргинальных меток: {len(margins)} | Строк текста (P): {len(text_lines)}")
        # На f49v 20 меток соответствуют первым 20 строкам текста; на f66r последние 31 метка — 31 строке текста
        aligned_margins = margins[-len(text_lines):] if len(margins) >= len(text_lines) else margins
        k = min(len(aligned_margins), len(text_lines))
        matches_in_line = 0
        for i in range(k):
            m_loc, m_key = aligned_margins[i]
            t_loc, t_words = text_lines[i]
            has_key = any(m_key in w for w in t_words)
            if has_key:
                matches_in_line += 1
            print(
                f"  #{i+1:2d} | Ключ: [{m_key:4s}] ({m_loc:7s}) | "
                f"{'ДА ' if has_key else 'нет'} | Строка ({t_loc:7s}): {' '.join(t_words[:6])}"
            )
        print(f"Итого строк, где маргинальный ключ входит в слова строки: {matches_in_line}/{k} ({100*matches_in_line/max(1,k):.1f}%)\n")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    analyze_key_columns(Path(arg_path))


