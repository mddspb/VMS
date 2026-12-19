import csv
from collections import defaultdict
from pathlib import Path
from check_keybooks_with_codec import run_true_codec_stream
from match_canonical_keybook import normalize_latin_15c

OCTATEUCH = [
    "Genesis", "Exodus", "Leviticus", "Numbers",
    "Deuteronomy", "Joshua", "Judges", "Ruth"
]

def main():
    addr_cnt, addr_pos, out_nb, samples = run_true_codec_stream(Path("voynich_corpus.txt"))
    csv_path = Path("payload/VulgClementine.csv") if Path("payload/VulgClementine.csv").exists() else Path("payload/Vulgate.csv")

    bible = defaultdict(lambda: defaultdict(dict))
    all_oct_words = []
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            b = (row.get("Book") or row.get("book") or "").strip()
            c = int(row.get("Chapter") or row.get("chapter") or 1)
            v = int(row.get("Verse") or row.get("verse") or 1)
            t = row.get("Text") or row.get("text") or ""
            if b and t:
                w_list = normalize_latin_15c(t)
                bible[b][c][v] = w_list
                if any(o.lower() in b.lower() for o in OCTATEUCH):
                    all_oct_words.extend(w_list)

    resolved = [next(k for k in bible if o.lower() in k.lower()) for o in OCTATEUCH]
    oct_bigrams = set(zip(all_oct_words, all_oct_words[1:]))

    # Собираем все частые биграммы потока Войнича (n >= 5)
    freq_edges = [(a, b, cnt) for a, nd in out_nb.items() for b, cnt in nd.items() if cnt >= 5]

    best_results = []

    # Проверяем 4 структурных способа адресации Восьмикнижия + циклические сдвиги дисков
    modes = [
        "M1_BOOK_CHAP9_VERSE3_WORD8",   # [Книга 1..8].[Глава 1..9].[Стих 1..3].[Слово 1..8]
        "M2_WORD8_CHAP9_VERSE3_BOOK8",   # [Слово 1..8].[Глава 1..9].[Стих 1..3].[Книга 1..8] (зеркало дисков)
        "M3_BOOK_CHAP27_VERSE8_W1",      # [Книга 1..8].[Глава 1..27 (9x3)].[Стих 1..8 (1-е слово)]
        "M4_BOOK_CHAP9_VERSE24",         # [Книга 1..8].[Глава 1..9].[Стих 1..24 (3x8) (1-е слово)]
    ]

    for mode in modes:
        for shift_b in range(8):
            for shift_w in range(8):
                grid = {}
                for b_idx in range(8):
                    bname = resolved[(b_idx + shift_b) % 8]
                    r_book = b_idx + 1
                    if mode in ("M1_BOOK_CHAP9_VERSE3_WORD8", "M2_WORD8_CHAP9_VERSE3_BOOK8"):
                        for ch in range(1, 10):
                            for vs in range(1, 4):
                                words = bible[bname].get(ch, {}).get(vs, [])
                                for w_idx in range(min(8, len(words))):
                                    w = words[(w_idx + shift_w) % len(words)]
                                    r_word = w_idx + 1
                                    key = f"{r_book}.{ch}.{vs}.{r_word}" if mode.startswith("M1") else f"{r_word}.{ch}.{vs}.{r_book}"
                                    grid[key] = w
                    elif mode == "M3_BOOK_CHAP27_VERSE8_W1":
                        for ch0 in range(27):
                            ch = ch0 + 1
                            r2 = (ch0 // 3) + 1
                            r3 = (ch0 % 3) + 1
                            for vs_idx in range(8):
                                vs = ((vs_idx + shift_w) % 8) + 1
                                words = bible[bname].get(ch, {}).get(vs, [])
                                if words:
                                    grid[f"{r_book}.{r2}.{r3}.{vs_idx+1}"] = words[0]
                    elif mode == "M4_BOOK_CHAP9_VERSE24":
                        for ch in range(1, 10):
                            for vs0 in range(24):
                                vs = vs0 + 1
                                r3 = (vs0 // 8) + 1
                                r4 = ((vs0 + shift_w) % 8) + 1
                                words = bible[bname].get(ch, {}).get(vs, [])
                                if words:
                                    grid[f"{r_book}.{ch}.{r3}.{r4}"] = words[0]

                valid_bg = sum(cnt for a, b, cnt in freq_edges if a in grid and b in grid and (grid[a], grid[b]) in oct_bigrams)
                tot_bg = sum(cnt for a, b, cnt in freq_edges if a in grid and b in grid)
                coh = (valid_bg / max(1, tot_bg)) * 100.0
                best_results.append((coh, mode, shift_b, shift_w, grid))

    best_results.sort(key=lambda x: -x[0])

    print("=== ТОП-6 КОНФИГУРАЦИЙ ВОСЬМИКНИЖИЯ (OCTATEUCH) ПО ЛАТИНСКИМ БИГРАММАМ ===")
    for coh, mode, sb, sw, grid in best_results[:6]:
        print(f"\n[{mode}] shift_book={sb}, shift_word={sw} | Биграммы Восьмикнижия: {coh:.2f}%")
        for _, loc, seq in samples["INTRO_F1R"][:4]:
            print(f"  f1r.{loc:6s}: " + " ".join(grid.get(a, f"[{a}]") for _, a in seq))
        if samples["ZODIAC_CIRCLE"]:
            print("  @Cc (Зодиак): " + " ".join(grid.get(a, f"[{a}]") for _, a in samples["ZODIAC_CIRCLE"][0][2][:12]))

if __name__ == "__main__":
    main()

