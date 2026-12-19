import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    pharma_labels = []   # Этикетки сосудов/корней f88r-f102v (@Lf, @Ls, @Ln, @L0)
    zodiac_labels = []   # Этикетки Зодиака f70v2-f73v
    recipe_streams = []  # Потоки адресов рецептов f103r-f116r

    addr_forms = defaultdict(Counter)
    addr_in_recipes = Counter()
    left_context = defaultdict(Counter)
    right_context = defaultdict(Counter)

    pending_margin_key = None
    last_folio = ""
    cur_rec = []
    cur_rec_meta = None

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
                                    seq.append((part, f"{r1}.{r2}.{r3}.{r4}"))
                                    word_idx += 1
                            except ValueError:
                                pass
                    continue

                if dec.get("is_control"):
                    continue
                word_idx += 1
                r1, r2, r3, r4 = [int(x) + 1 for x in dec["code"].split(".")]
                seq.append((tok, f"{r1}.{r2}.{r3}.{r4}"))

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            for w, a in seq:
                addr_forms[a][w.lower()] += 1

            fnum_m = re.match(r"^f(\d+)", folio)
            fnum = int(fnum_m.group(1)) if fnum_m else 0

            # 1. Аптекарские этикетки сосудов и корней (f88r - f102v)
            if 88 <= fnum <= 102 and ("L" in locus) and len(seq) <= 3:
                pharma_labels.append((folio, locus, seq))

            # 2. Короткие центральные/подписные этикетки Зодиака (f70v - f73v)
            if 70 <= fnum <= 73 and ("L" in locus or "C" in locus) and len(seq) <= 3:
                zodiac_labels.append((folio, locus, seq))

            # 3. Рецепты f103r - f116r
            if 103 <= fnum <= 116 and "P" in locus:
                if is_paragraph_start and cur_rec:
                    recipe_streams.append((cur_rec_meta, cur_rec))
                    cur_rec = []
                if not cur_rec:
                    cur_rec_meta = (folio, locus)
                cur_rec.extend(seq)
                if has_end_of_thought and cur_rec:
                    recipe_streams.append((cur_rec_meta, cur_rec))
                    cur_rec = []

    if cur_rec:
        recipe_streams.append((cur_rec_meta, cur_rec))

    # Индексируем употребление адресов в рецептах f103r - f116r
    for meta, rseq in recipe_streams:
        addrs = [a for _, a in rseq]
        for i, a in enumerate(addrs):
            addr_in_recipes[a] += 1
            if i > 0:
                left_context[a][addrs[i - 1]] += 1
            if i + 1 < len(addrs):
                right_context[a][addrs[i + 1]] += 1

    def fmt(a: str) -> str:
        w = addr_forms[a].most_common(1)[0][0] if addr_forms[a] else "?"
        return f"{a}({w})"

    print(f"=== 1. СВЯЗЬ АПТЕКАРСКИХ ЭТИКЕТОК (f88r-f102v, всего {len(pharma_labels)}) С РЕЦЕПТАМИ (f103r-f116r) ===")
    label_addr_hits = Counter()
    label_examples = defaultdict(list)
    for fol, loc, seq in pharma_labels:
        for w, a in seq:
            label_addr_hits[a] += 1
            label_examples[a].append(f"{fol}.{loc}:{w}")

    # Сортируем адреса этикеток по частоте их использования в самих рецептах f103r-f116r
    ranked_pharma = sorted(label_addr_hits.keys(), key=lambda a: -addr_in_recipes[a])
    for a in ranked_pharma[:18]:
        rec_cnt = addr_in_recipes[a]
        lbl_cnt = label_addr_hits[a]
        ex = ", ".join(label_examples[a][:3])
        l_top = ", ".join(f"{fmt(x)}:{c}" for x, c in left_context[a].most_common(3))
        r_top = ", ".join(f"{fmt(x)}:{c}" for x, c in right_context[a].most_common(3))
        print(f"  Адрес {fmt(a):18s} | Этикеток: {lbl_cnt:2d} ({ex}) | В рецептах: {rec_cnt:3d}x")
        print(f"      Слева в рецептах : {l_top}")
        print(f"      Справа в рецептах: {r_top}")

    print(f"\n=== 2. ОПОРНЫЕ ЭТИКЕТКИ ЗОДИАКА (f70v-f73v, всего {len(zodiac_labels)}) ===")
    by_folio = defaultdict(list)
    for fol, loc, seq in zodiac_labels:
        if len(by_folio[fol]) < 4:
            by_folio[fol].append(f"{loc}:{' '.join(f'{w}[{a}]' for w, a in seq)}")
    for fol in sorted(by_folio.keys()):
        print(f"  {fol:6s} -> " + " | ".join(by_folio[fol]))


if __name__ == "__main__":
    main()


