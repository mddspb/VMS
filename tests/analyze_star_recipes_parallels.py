import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    recipes = []
    cur_rec = []
    cur_meta = None
    pending_margin_key = None
    last_folio = ""
    addr_forms = defaultdict(Counter)

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            folio, locus, transcriber, raw_text = m.groups()
            if transcriber and transcriber != "H":
                continue

            if folio != last_folio:
                pending_margin_key = None
                last_folio = folio

            is_paragraph_start = (",@P" in locus) or ("<%>" in raw_text)
            has_end_of_thought = ("<$>" in raw_text)

            clean_text = re.sub(
                r"[.,]+", " ",
                re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw_text))
            )
            words = re.findall(r"[a-zA-Z]+", clean_text)
            if not words:
                continue

            if "L0" in locus and len(words) == 1 and words[0].lower() in codec.CONTROL_SINGLES:
                pending_margin_key = words[0].lower()
                continue

            seq = []
            word_idx = 0
            last_idx = len(words) - 1
            for idx, tok in enumerate(words):
                is_new_entry = is_paragraph_start and (word_idx == 0)
                is_line_end = (idx == last_idx)
                use_margin = pending_margin_key if (word_idx == 0 and "P" in locus) else None
                g_st, _ = codec.detect_gallows_command(tok)
                is_long_gallows = (word_idx == 0) and (g_st is not None)
                try:
                    dec = codec.decode_word(
                        tok,
                        is_new_entry=is_new_entry,
                        is_long_gallows=is_long_gallows,
                        is_line_end=is_line_end,
                        margin_key=use_margin,
                    )
                    if use_margin:
                        pending_margin_key = None
                except ValueError:
                    parts = _split_compound_voynich_word(tok)
                    if len(parts) > 1:
                        for p_i, part in enumerate(parts):
                            try:
                                sub = codec.decode_word(
                                    part,
                                    is_new_entry=(is_new_entry and p_i == 0),
                                    is_long_gallows=(is_long_gallows and p_i == 0),
                                    is_line_end=(is_line_end and p_i == len(parts) - 1),
                                    margin_key=(use_margin if p_i == 0 else None),
                                )
                                if use_margin and p_i == 0:
                                    pending_margin_key = None
                                if not sub.get("is_control") and sub.get("code"):
                                    r1, r2, r3, r4 = [int(x) + 1 for x in sub["code"].split(".")]
                                    a1b = f"{r1}.{r2}.{r3}.{r4}"
                                    seq.append((part, a1b))
                                    word_idx += 1
                            except ValueError:
                                pass
                    continue

                if dec.get("is_control"):
                    continue
                word_idx += 1
                r1, r2, r3, r4 = [int(x) + 1 for x in dec["code"].split(".")]
                a1b = f"{r1}.{r2}.{r3}.{r4}"
                seq.append((tok, a1b))

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            for w, a in seq:
                addr_forms[a][w.lower()] += 1

            # Выделяем исключительно тетрадь звёздных рецептов f103r - f116r
            fnum_m = re.match(r"^f(\d+)", folio)
            fnum = int(fnum_m.group(1)) if fnum_m else 0
            if 103 <= fnum <= 116 and "P" in locus:
                if is_paragraph_start and cur_rec:
                    recipes.append((cur_meta, cur_rec))
                    cur_rec = []
                if not cur_rec:
                    cur_meta = (folio, locus)
                cur_rec.extend(seq)
                if has_end_of_thought and cur_rec:
                    recipes.append((cur_meta, cur_rec))
                    cur_rec = []

    if cur_rec:
        recipes.append((cur_meta, cur_rec))

    def fmt(a: str) -> str:
        w = addr_forms[a].most_common(1)[0][0] if addr_forms[a] else "?"
        return f"{a}({w})"

    print(f"=== ТЕТРАДЬ ЗВЁЗДНЫХ РЕЦЕПТОВ (f103r - f116r): НАЙДЕНО {len(recipes)} РЕЦЕПТОВ ===")

    # 1. Ищем общие повторяющиеся фрагменты (4-граммы и 5-граммы) ИМЕННО внутри тетради рецептов
    ngrams_4 = Counter()
    ngrams_5 = Counter()
    start_bigrams = Counter()
    end_bigrams = Counter()

    for meta, rseq in recipes:
        addrs = [a for _, a in rseq]
        if len(addrs) >= 2:
            start_bigrams[(addrs[0], addrs[1])] += 1
            end_bigrams[(addrs[-2], addrs[-1])] += 1
        for i in range(len(addrs) - 3):
            ngrams_4[tuple(addrs[i:i+4])] += 1
        for i in range(len(addrs) - 4):
            ngrams_5[tuple(addrs[i:i+5])] += 1

    print("\n--- 1. УСТОЙЧИВЫЕ НАЧАЛЬНЫЕ БИГРАММЫ РЕЦЕПТОВ (Формулы типа 'Recipe X' / 'Contra Y') ---")
    for (a, b), c in start_bigrams.most_common(10):
        print(f"  [{c:2d}x] {fmt(a)} -> {fmt(b)}")

    print("\n--- 2. УСТОЙЧИВЫЕ ФИНАЛЬНЫЕ БИГРАММЫ РЕЦЕПТОВ (Формулы типа 'et sanabitur' / 'probatum est') ---")
    for (a, b), c in end_bigrams.most_common(10):
        print(f"  [{c:2d}x] {fmt(a)} -> {fmt(b)}")

    print("\n--- 3. ДЛИННЫЕ ПОВТОРЯЮЩИЕСЯ ЦЕПОЧКИ ВНУТРИ РЕЦЕПТОВ (4-граммы и 5-граммы) ---")
    for ng, c in ngrams_5.most_common(8):
        if c >= 2:
            print(f"  [5-грамма, {c}x] " + " -> ".join(fmt(x) for x in ng))
    for ng, c in ngrams_4.most_common(12):
        if c >= 2:
            print(f"  [4-грамма, {c}x] " + " -> ".join(fmt(x) for x in ng))

    # 2. Находим пары рецептов с максимальным числом общих адресов (параллельные рецепты!)
    print("\n--- 4. ПАРЫ ПАРАЛЛЕЛЬНЫХ РЕЦЕПТОВ (МАКСИМУМ ОБЩИХ АДРЕСОВ) ---")
    pairs = []
    for i in range(len(recipes)):
        s1 = set(a for _, a in recipes[i][1])
        if len(s1) < 8:
            continue
        for j in range(i + 1, len(recipes)):
            s2 = set(a for _, a in recipes[j][1])
            if len(s2) < 8:
                continue
            inter = s1 & s2
            jacc = len(inter) / len(s1 | s2)
            if len(inter) >= 6 and jacc >= 0.16:
                pairs.append((jacc, len(inter), i, j, sorted(inter)))

    pairs.sort(reverse=True)
    for jacc, n_com, i, j, inter in pairs[:6]:
        m1, r1 = recipes[i]
        m2, r2 = recipes[j]
        print(f"\n  Сходство {jacc*100:.1f}% ({n_com} общих узлов): {m1[0]}.{m1[1]} ({len(r1)} сл.) <-> {m2[0]}.{m2[1]} ({len(r2)} сл.)")
        print("    Общие адреса: " + ", ".join(fmt(x) for x in inter))
        print("    Рецепт 1: " + " ".join(f"[{a}]{w}" if a in inter else w for w, a in r1[:16]))
        print("    Рецепт 2: " + " ".join(f"[{a}]{w}" if a in inter else w for w, a in r2[:16]))


if __name__ == "__main__":
    main()

