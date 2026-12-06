import csv
import re
import json
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec
from match_canonical_keybook import normalize_latin_15c, build_text_syntax_profile, score_similarity

def main():
    voynich_graph = json.loads(Path("docs/address_syntax_graph.json").read_text(encoding="utf-8"))
    csv_path = Path("payload/VulgClementine.csv")
    if not csv_path.exists():
        csv_path = Path("payload/Vulgate.csv")

    # 1. Сканируем ВСЕ 73 книги Вульгаты по отдельности
    books_verses = defaultdict(list)
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            b = row.get("Book") or row.get("book") or ""
            c = int(row.get("Chapter") or row.get("chapter") or 1)
            v = int(row.get("Verse") or row.get("verse") or 1)
            t = row.get("Text") or row.get("text") or ""
            if b and t:
                books_verses[b].append((c, v, t))

    print("=== 1. РЕЙТИНГ ВСЕХ КНИГ ВУЛЬГАТЫ (ТОП-10 ПО СТРУКТУРНОМУ СХОДСТВУ) ===")
    ranking = []
    for bname, verses in books_verses.items():
        words = normalize_latin_15c(" ".join(t for _, _, t in verses))
        prof = build_text_syntax_profile(words)
        if prof:
            ranking.append((score_similarity(voynich_graph, prof), bname, prof))
    ranking.sort(reverse=True, key=lambda x: x[0])

    for sim, bname, prof in ranking[:10]:
        print(f"  {bname:25s} | Сходство: {sim:5.2f}% | Слов: {prof['total_words']:5d} (уник. {prof['unique_words']:4d}) | H1={prof['entropy_h1']}")

    # 2. Прямая проекция 8 глав Песни Песней (Song of Solomon) на сетку (R1, R2, R3, R4)
    cant_key = next((b for b in books_verses if "song" in b.lower() or "cantic" in b.lower()), None)
    if not cant_key:
        print("Не найдена Песнь Песней в CSV.")
        return

    print(f"\n=== 2. ПРЯМАЯ КООРДИНАТНАЯ ПРОЕКЦИЯ '{cant_key}' (8 ГЛАВ -> R1=0..7) ===")
    grid = {}
    chapters = defaultdict(list)
    for c, v, t in books_verses[cant_key]:
        chapters[c].append((v, normalize_latin_15c(t)))

    for ch_idx in range(1, 9):
        r1 = ch_idx - 1
        stanzas = chapters.get(ch_idx, [])
        # Раскладываем стихи главы по R2 (0..8) и R3 (0..2), слова стиха по R4 (0..7)
        for idx, (v_num, w_list) in enumerate(stanzas[:27]):
            r2 = idx // 3
            r3 = idx % 3
            for r4, word in enumerate(w_list[:8]):
                grid[f"{r1}.{r2}.{r3}.{r4}"] = word

    print(f"Заполнено ячеек сетки из Песни Песней: {len(grid)} из 1728")
    print("\nСодержимое зоны 1.3.* (Глава 2, стихи 10-12) в Песни Песней:")
    for r3 in range(3):
        row_w = [grid.get(f"1.3.{r3}.{r4}", "-") for r4 in range(8)]
        print(f"  1.3.{r3}.0..7 -> {' '.join(row_w)}")

    # 3. Пробное декодирование f1r.1..5 (Вступление Войнича) по сетке Песни Песней
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f1r\.[1-5],@P0|f1r\.[2-5],\+P0)(?:;([^>]+))?>\s+(.*)$")
    print("\n=== 3. ПРОБНАЯ ПОДСТАНОВКА НА ВСТУПЛЕНИЕ ВОЙНИЧА (f1r.1 - f1r.5) ===")
    with Path("voynich_corpus.txt").open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            m = line_pattern.match(raw_line.strip())
            if not m:
                continue
            locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue
            clean = re.sub(r"[.,]+", " ", re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw)))
            words = re.findall(r"[a-zA-Z]+", clean)
            out_words = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                d = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                code = d["code"]
                out_words.append(f"{grid.get(code, '['+code+']')}")
            print(f"  [{locus}] {' '.join(out_words)}")

if __name__ == "__main__":
    main()
