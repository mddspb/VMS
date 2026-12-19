import csv
import re
from collections import defaultdict
from pathlib import Path
from check_keybooks_with_codec import run_true_codec_stream
from match_canonical_keybook import normalize_latin_15c

def build_layouts(verses_by_chap: dict[int, list[list[str]]], all_words: list[str]) -> dict[str, dict[str, str]]:
    layouts = {}

    # Вариант А: Непрерывная матрица первых 1728 слов книги (8 страниц x 9 строк x 3 колонки x 8 слов)
    grid_a = {}
    idx = 0
    for r1 in range(1, 9):
        for r2 in range(1, 10):
            for r3 in range(1, 4):
                for r4 in range(1, 9):
                    if idx < len(all_words):
                        grid_a[f"{r1}.{r2}.{r3}.{r4}"] = all_words[idx]
                        idx += 1
    layouts["A_CONTINUOUS_1728"] = grid_a

    # Вариант Б: По главам с переносом длинных стихов (>8 слов) на следующие слоты строки
    grid_b = {}
    all_chaps = sorted(verses_by_chap.keys())
    # Распределяем главы по 8 секторам R1 (если глав 6, остаток заполняем продолжением длинных глав)
    chap_streams = []
    for c in all_chaps:
        flat_c = [w for v in verses_by_chap[c] for w in v]
        chap_streams.append(flat_c)
    while len(chap_streams) < 8:
        # Берём хвосты самых длинных глав (>216 слов) для R1=7 и R1=8
        longest_idx = max(range(len(chap_streams)), key=lambda i: len(chap_streams[i]))
        tail = chap_streams[longest_idx][216:]
        chap_streams[longest_idx] = chap_streams[longest_idx][:216]
        chap_streams.append(tail if tail else chap_streams[0])

    for r1 in range(1, 9):
        stream = chap_streams[r1 - 1]
        p = 0
        for r2 in range(1, 10):
            for r3 in range(1, 4):
                for r4 in range(1, 9):
                    if p < len(stream):
                        grid_b[f"{r1}.{r2}.{r3}.{r4}"] = stream[p]
                        p += 1
    layouts["B_CHAPTER_WRAP_1728"] = grid_b

    # Вариант В: Конкорданс уникальных словоформ в порядке появления в книге (1376+ слов)
    uniq_words = list(dict.fromkeys(all_words))
    grid_c = {}
    u_idx = 0
    for r1 in range(1, 9):
        for r2 in range(1, 10):
            for r3 in range(1, 4):
                for r4 in range(1, 9):
                    grid_c[f"{r1}.{r2}.{r3}.{r4}"] = uniq_words[u_idx % len(uniq_words)]
                    u_idx += 1
    layouts["C_UNIQUE_LEXICON"] = grid_c

    return layouts

def main():
    addr_cnt, addr_pos, out_nb, samples = run_true_codec_stream(Path("voynich_corpus.txt"))
    csv_path = Path("payload/VulgClementine.csv") if Path("payload/VulgClementine.csv").exists() else Path("payload/Vulgate.csv")

    books_verses = defaultdict(lambda: defaultdict(list))
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            b = row.get("Book") or row.get("book") or ""
            c = int(row.get("Chapter") or row.get("chapter") or 1)
            t = row.get("Text") or row.get("text") or ""
            if b and t:
                books_verses[b][c].append(normalize_latin_15c(t))

    for cname in ["Baruch", "Ecclesiastes", "Tobit", "Lamentations"]:
        bkey = next((b for b in books_verses if cname.lower() in b.lower()), None)
        if not bkey:
            continue
        all_words = [w for c in sorted(books_verses[bkey]) for v in books_verses[bkey][c] for w in v]
        real_bigrams = set(zip(all_words, all_words[1:]))
        layouts = build_layouts(books_verses[bkey], all_words)

        print(f"\n==================== {bkey} (слов: {len(all_words)}, уник: {len(set(all_words))}) ====================")
        for lname, grid in layouts.items():
            valid_bg = sum(cnt for a, nd in out_nb.items() for b, cnt in nd.items() if cnt >= 5 and a in grid and b in grid and (grid[a], grid[b]) in real_bigrams)
            tot_bg = sum(cnt for a, nd in out_nb.items() for b, cnt in nd.items() if cnt >= 5 and a in grid and b in grid)
            coh = (valid_bg / max(1, tot_bg)) * 100.0
            print(f"  [{lname:19s}] Заполнено: {len(grid):4d}/1728 | Биграммы: {coh:5.2f}%")
            if lname == "B_CHAPTER_WRAP_1728" or coh >= 12.0:
                print("    f1r.1: " + " ".join(grid.get(a, f"[{a}]") for _, a in samples["INTRO_F1R"][0][2]))
                print("    f1r.2: " + " ".join(grid.get(a, f"[{a}]") for _, a in samples["INTRO_F1R"][1][2]))
                if samples["ZODIAC_CIRCLE"]:
                    print("    @Cc  : " + " ".join(grid.get(a, f"[{a}]") for _, a in samples["ZODIAC_CIRCLE"][0][2][:12]))
                if samples["BATH_NYMPHS"]:
                    print("    @Ln  : " + ", ".join(f"{w}->{grid.get(a, '['+a+']')}" for _, _, seq in samples["BATH_NYMPHS"][:8] for w, a in seq))

if __name__ == "__main__":
    main()

