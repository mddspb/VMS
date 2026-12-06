import csv
from collections import defaultdict
from pathlib import Path
from check_keybooks_with_codec import run_true_codec_stream
from match_canonical_keybook import normalize_latin_15c

BOOK_SETS = {
    "1_OCTATEUCH (Genesis..Ruth - 8 книг)": [
        "Genesis", "Exodus", "Leviticus", "Numbers",
        "Deuteronomy", "Joshua", "Judges", "Ruth"
    ],
    "2_SAPIENTIAL (Job..Lamentations - 8 книг)": [
        "Job", "Psalms", "Proverbs", "Ecclesiastes",
        "Song of Solomon", "Wisdom", "Sirach", "Lamentations"
    ],
    "3_TOP8_STRUCTURAL (Tobit..Hebrews - 8 книг)": [
        "Tobit", "Lamentations", "Ecclesiastes", "Song of Solomon",
        "Judith", "Esther", "Baruch", "Hebrews"
    ],
    "4_HISTORICAL_SHORT (Ruth..Esther - 8 книг)": [
        "Ruth", "Tobit", "Judith", "Esther",
        "Job", "Ecclesiastes", "Song of Solomon", "Baruch"
    ],
}

def main():
    addr_cnt, addr_pos, out_nb, samples = run_true_codec_stream(Path("voynich_corpus.txt"))
    csv_path = Path("payload/VulgClementine.csv") if Path("payload/VulgClementine.csv").exists() else Path("payload/Vulgate.csv")

    # Загружаем всю Вульгату в трёхсоставный индекс: [Book][Chapter][Verse] -> [words]
    bible = defaultdict(lambda: defaultdict(dict))
    all_vulgate_words = []
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            b = (row.get("Book") or row.get("book") or "").strip()
            c = int(row.get("Chapter") or row.get("chapter") or 1)
            v = int(row.get("Verse") or row.get("verse") or 1)
            t = row.get("Text") or row.get("text") or ""
            if b and t:
                w_list = normalize_latin_15c(t)
                bible[b][c][v] = w_list
                all_vulgate_words.extend(w_list)

    real_bigrams = set(zip(all_vulgate_words, all_vulgate_words[1:]))

    # Сопоставляем имена книг с точными ключами в CSV
    def resolve_book(name: str) -> str:
        for k in bible:
            if name.lower() == k.lower() or name.lower() in k.lower():
                return k
        return name

    print("\n=== ПРОВЕРКА 4-ДИСКОВОГО ИНДЕКСА [Книга 1..8].[Глава 1..9].[Стих 1..3].[Слово 1..8] ===")
    for set_name, book_list in BOOK_SETS.items():
        resolved = [resolve_book(b) for b in book_list]
        grid = {}
        for r1, bname in enumerate(resolved, start=1):
            for r2 in range(1, 10):       # Главы 1..9
                for r3 in range(1, 4):    # Стихи 1..3
                    words = bible[bname].get(r2, {}).get(r3, [])
                    for r4, w in enumerate(words[:8], start=1):
                        grid[f"{r1}.{r2}.{r3}.{r4}"] = w

        valid_bg = sum(
            cnt for a, nd in out_nb.items() for b, cnt in nd.items()
            if cnt >= 5 and a in grid and b in grid and (grid[a], grid[b]) in real_bigrams
        )
        tot_bg = sum(
            cnt for a, nd in out_nb.items() for b, cnt in nd.items()
            if cnt >= 5 and a in grid and b in grid
        )
        coh = (valid_bg / max(1, tot_bg)) * 100.0

        print(f"\n--- {set_name} | Заполнено: {len(grid)}/1728 | Биграммы Вульгаты: {coh:.2f}% ---")
        for loc, seq in samples["INTRO_F1R"][:4]:
            print(f"  f1r.{loc:6s}: " + " ".join(grid.get(a, f"[{a}]") for _, a in seq))
        if samples["ZODIAC_CIRCLE"]:
            print("  @Cc (Зодиак): " + " ".join(grid.get(a, f"[{a}]") for _, a in samples["ZODIAC_CIRCLE"][0][2][:12]))
        if samples["BATH_NYMPHS"]:
            print("  @Ln (Басс.) : " + ", ".join(f"{w}->{grid.get(a, '['+a+']')}" for _, _, seq in samples["BATH_NYMPHS"][:8] for w, a in seq))

if __name__ == "__main__":
    main()
