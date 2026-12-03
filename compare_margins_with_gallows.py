import re
import sys
from pathlib import Path

GALLOWS_CHARS = set("tkpf")

def extract_gallows(words: list) -> list:
    res = []
    for w in words:
        for ch in w:
            if ch in GALLOWS_CHARS:
                res.append(ch)
    return res

def compare_gallows(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    for target_folio, best_shift in (("f49v", 3), ("f66r", 1)):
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

                if "L0" in locus and len(words) == 1 and len(words[0]) <= 2:
                    margins.append((locus, words[0]))
                elif "P" in locus:
                    text_lines.append((locus, words))

        print(f"=== СРАВНЕНИЕ МАРГИНАЛЬНОЙ КОЛОНКИ И 'ВИСЕЛИЦ' (t,k,p,f) НА {target_folio} (сдвиг +{best_shift}) ===")
        g_margins = [(i, k) for i, (_, k) in enumerate(margins) if k in GALLOWS_CHARS]
        print(f"Виселицы в маргинальной колонке ({len(g_margins)} шт.): {[(i+1, k) for i, k in g_margins]}\n")

        exact_g_hits = 0
        any_g_hits = 0
        for idx, (m_loc, m_key) in enumerate(margins):
            t_idx = idx + best_shift
            if not (0 <= t_idx < len(text_lines)):
                continue
            t_loc, t_words = text_lines[t_idx]
            line_gallows = extract_gallows(t_words)
            is_g_key = m_key in GALLOWS_CHARS
            if is_g_key:
                any_g_hits += 1
                if m_key in line_gallows:
                    exact_g_hits += 1
            mark = "<<< ВИСЕЛИЦА НА ПОЛЕ!" if is_g_key else ""
            print(
                f"  #{idx+1:2d} | Ключ: [{m_key:2s}] | Виселицы строки ({t_loc:7s}): "
                f"{'-'.join(line_gallows) if line_gallows else '(нет)':15s} | Слова: {' '.join(t_words[:5])} {mark}"
            )

        print(
            f"\nИтог по маргинальным виселицам на {target_folio}: "
            f"та же самая виселица встречается в строке в {exact_g_hits}/{any_g_hits} случаях!\n"
        )

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    compare_gallows(Path(arg_path))
