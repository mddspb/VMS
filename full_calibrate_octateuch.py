import csv
from collections import Counter, defaultdict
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
    oct_words_all = []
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
                    oct_words_all.extend(w_list)

    resolved_fwd = [next(k for k in bible if o.lower() in k.lower()) for o in OCTATEUCH]
    resolved_rev = list(reversed(resolved_fwd))

    oct_bigrams = set(zip(oct_words_all, oct_words_all[1:]))
    oct_trigrams = set(zip(oct_words_all, oct_words_all[1:], oct_words_all[2:]))

    # Собираем устойчивые биграммы и триграммы из потока рукописи (для быстрого точного скоринга)
    freq_edges = [(a, b, cnt) for a, nd in out_nb.items() for b, cnt in nd.items() if cnt >= 5]

    # Для проверки триграмм строим цепочки адресов из контрольных фрагментов и частых путей
    trigram_paths = Counter()
    for _, _, seq in samples["INTRO_F1R"] + samples["ZODIAC_CIRCLE"] + samples["BATH_NYMPHS"]:
        addrs = [a for _, a in seq]
        for i in range(len(addrs) - 2):
            trigram_paths[(addrs[i], addrs[i+1], addrs[i+2])] += 1

    # Предварительно кэшируем таблицу слов Octateuch[b][c][v][w] (8 x 9 x 3 x 8)
    def build_cube(book_order: list[str], tail_words: bool = False):
        cube = [[[[None]*8 for _ in range(3)] for _ in range(9)] for _ in range(8)]
        for bi, bname in enumerate(book_order):
            for ci in range(9):
                for vi in range(3):
                    w_list = bible[bname].get(ci + 1, {}).get(vi + 1, [])
                    if not w_list:
                        continue
                    sub = w_list[-8:] if tail_words else w_list[:8]
                    for wi in range(8):
                        cube[bi][ci][vi][wi] = sub[wi % len(sub)]
        return cube

    configs = [
        ("FWD_HEAD", build_cube(resolved_fwd, False)),
        ("REV_HEAD", build_cube(resolved_rev, False)),
        ("FWD_TAIL", build_cube(resolved_fwd, True)),
    ]

    axis_modes = [
        "1_BOOK_CH_VS_WORD",   # (R1=Book, R2=Chap, R3=Verse, R4=Word)
        "2_WORD_CH_VS_BOOK",   # (R1=Word, R2=Chap, R3=Verse, R4=Book)
    ]

    # Переводим частотные ребра в числовые кортежи (0-based) для сверхбыстрого перебора
    num_edges = []
    for a, b, cnt in freq_edges:
        ca = tuple(int(x) - 1 for x in a.split("."))
        cb = tuple(int(x) - 1 for x in b.split("."))
        num_edges.append((ca, cb, cnt))

    num_tri = []
    for (a, b, c), cnt in trigram_paths.items():
        ca = tuple(int(x) - 1 for x in a.split("."))
        cb = tuple(int(x) - 1 for x in b.split("."))
        cc = tuple(int(x) - 1 for x in c.split("."))
        num_tri.append((ca, cb, cc, cnt))

    best = []

    print("\n=== ПОЛНЫЙ ФАЗОВЫЙ ПЕРЕБОР ВОСЬМИКНИЖИЯ (8 x 9 x 3 x 8 = 1728 СДВИГОВ x 6 ОСЕЙ) ===")
    for cname, cube in configs:
        for amode in axis_modes:
            for sb in range(8):
                for sc in range(9):
                    for sv in range(3):
                        for sw in range(8):
                            def lookup(coord):
                                r1, r2, r3, r4 = coord
                                if amode == "1_BOOK_CH_VS_WORD":
                                    bi = (r1 + sb) % 8
                                    ci = (r2 + sc) % 9
                                    vi = (r3 + sv) % 3
                                    wi = (r4 + sw) % 8
                                else:
                                    wi = (r1 + sw) % 8
                                    ci = (r2 + sc) % 9
                                    vi = (r3 + sv) % 3
                                    bi = (r4 + sb) % 8
                                return cube[bi][ci][vi][wi]

                            v_bg = 0
                            t_bg = 0
                            for ca, cb, cnt in num_edges:
                                wa, wb = lookup(ca), lookup(cb)
                                if wa and wb:
                                    t_bg += cnt
                                    if (wa, wb) in oct_bigrams:
                                        v_bg += cnt
                            bg_pct = (v_bg / max(1, t_bg)) * 100.0

                            v_tri = 0
                            for ca, cb, cc, cnt in num_tri:
                                wa, wb, wc = lookup(ca), lookup(cb), lookup(cc)
                                if wa and wb and wc and (wa, wb, wc) in oct_trigrams:
                                    v_tri += cnt

                            # Комбинированный рейтинг: приоритет реальным триграммам + биграммная связность
                            score = v_tri * 5.0 + bg_pct
                            if score > 33.0 or v_tri >= 2:
                                best.append((score, v_tri, bg_pct, cname, amode, (sb, sc, sv, sw), cube))

    best.sort(key=lambda x: -x[0])

    print(f"Найдено перспективных фаз: {len(best)}. Топ-6 конфигураций:")
    for score, v_tri, bg_pct, cname, amode, shifts, cube in best[:6]:
        sb, sc, sv, sw = shifts
        print(f"\n[{cname} | {amode}] сдвиги (B={sb}, C={sc}, V={sv}, W={sw}) | Триграмм: {v_tri} | Биграммы: {bg_pct:.2f}%")

        def get_word(addr_str):
            r1, r2, r3, r4 = [int(x) - 1 for x in addr_str.split(".")]
            if amode == "1_BOOK_CH_VS_WORD":
                w = cube[(r1 + sb) % 8][(r2 + sc) % 9][(r3 + sv) % 3][(r4 + sw) % 8]
            else:
                w = cube[(r4 + sb) % 8][(r2 + sc) % 9][(r3 + sv) % 3][(r1 + sw) % 8]
            return w or f"[{addr_str}]"

        for _, loc, seq in samples["INTRO_F1R"][:5]:
            print(f"  f1r.{loc:6s}: " + " ".join(get_word(a) for _, a in seq))
        if samples["ZODIAC_CIRCLE"]:
            print("  @Cc (Зодиак): " + " ".join(get_word(a) for _, a in samples["ZODIAC_CIRCLE"][0][2][:12]))
        if samples["BATH_NYMPHS"]:
            print("  @Ln (Басс.) : " + ", ".join(f"{w}->{get_word(a)}" for _, _, seq in samples["BATH_NYMPHS"][:6] for w, a in seq))

if __name__ == "__main__":
    main()

