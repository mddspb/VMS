import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    herbal_folio_addrs = defaultdict(Counter)   # folio -> Counter(addr) для f1r-f57v
    addr_herbal_folios = defaultdict(Counter)   # addr -> Counter(folio) в Травнике
    pharma_label_locs = defaultdict(list)       # addr -> list of f88r-f102v labels
    recipe_addr_cnt = Counter()                 # addr -> частота в рецептах f103r-f116r
    recipe_left_ctx = defaultdict(Counter)
    recipe_right_ctx = defaultdict(Counter)
    addr_forms = defaultdict(Counter)

    pending_margin_key = None
    last_folio = ""
    cur_rec = []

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

            # 1. Травник f1r - f57v
            if 1 <= fnum <= 57:
                for pos_i, (w, a) in enumerate(seq):
                    herbal_folio_addrs[folio][a] += 1
                    addr_herbal_folios[a][folio] += 1

            # 2. Аптекарские этикетки f88r - f102v
            elif 88 <= fnum <= 102 and ("L" in locus):
                for w, a in seq:
                    pharma_label_locs[a].append(f"{folio}.{locus}:{w}")

            # 3. Звёздные рецепты f103r - f116r
            elif 103 <= fnum <= 116 and "P" in locus:
                if is_paragraph_start and cur_rec:
                    addrs = [a for _, a in cur_rec]
                    for i, a in enumerate(addrs):
                        recipe_addr_cnt[a] += 1
                        if i > 0:
                            recipe_left_ctx[a][addrs[i - 1]] += 1
                        if i + 1 < len(addrs):
                            recipe_right_ctx[a][addrs[i + 1]] += 1
                    cur_rec = []
                cur_rec.extend(seq)

    if cur_rec:
        addrs = [a for _, a in cur_rec]
        for i, a in enumerate(addrs):
            recipe_addr_cnt[a] += 1
            if i > 0:
                recipe_left_ctx[a][addrs[i - 1]] += 1
            if i + 1 < len(addrs):
                recipe_right_ctx[a][addrs[i + 1]] += 1

    def fmt(a: str) -> str:
        w = addr_forms[a].most_common(1)[0][0] if addr_forms[a] else "?"
        return f"{a}({w})"

    # Ищем "Травник-специфичные" адреса: встречаются в 1-3 листах Травника, но при этом активно используются в рецептах (f103r-f116r)
    print("=== 1. ИМЕНА КОНКРЕТНЫХ РАСТЕНИЙ (УЗКИЕ ЛИСТЫ ТРАВНИКА f1r-f57v -> РЕЦЕПТЫ f103r-f116r) ===")
    plant_candidates = []
    for a, f_counts in addr_herbal_folios.items():
        n_folios = len(f_counts)
        tot_herbal = sum(f_counts.values())
        rec_c = recipe_addr_cnt[a]
        pharma_hits = pharma_label_locs.get(a, [])
        if 1 <= n_folios <= 4 and rec_c >= 6:
            plant_candidates.append((rec_c + len(pharma_hits) * 5, n_folios, tot_herbal, rec_c, a, f_counts, pharma_hits))

    plant_candidates.sort(reverse=True)
    for score, n_fol, tot_h, rec_c, a, f_counts, p_hits in plant_candidates[:20]:
        fol_str = ", ".join(f"{fl}({c}x)" for fl, c in f_counts.most_common(4))
        ph_str = f" | Банки: {', '.join(p_hits[:2])}" if p_hits else ""
        l_top = ", ".join(f"{fmt(x)}:{c}" for x, c in recipe_left_ctx[a].most_common(2))
        r_top = ", ".join(f"{fmt(x)}:{c}" for x, c in recipe_right_ctx[a].most_common(2))
        print(f"  {fmt(a):18s} | Травник: {fol_str:24s} | Рецепты: {rec_c:2d}x{ph_str}")
        print(f"      В рецептах: [{l_top}]  --->  {fmt(a)}  --->  [{r_top}]")

    # Ищем "Якорные тройки": адреса, которые есть ОДНОВРЕМЕННО на конкретном листе Травника, на этикетке банки (f88r-f102v) И в рецептах!
    print("\n=== 2. СКВОЗНЫЕ ЯКОРЯ (ТРАВНИК f1r-f57v  +  АПТЕКАРСКАЯ БАНКА f88r-f102v  +  РЕЦЕПТЫ f103r-f116r) ===")
    triple_anchors = []
    for a, p_hits in pharma_label_locs.items():
        if a in addr_herbal_folios and recipe_addr_cnt[a] >= 3 and len(addr_herbal_folios[a]) <= 8:
            triple_anchors.append((recipe_addr_cnt[a], len(addr_herbal_folios[a]), a, addr_herbal_folios[a], p_hits))

    triple_anchors.sort(reverse=True)
    for rec_c, n_fol, a, f_counts, p_hits in triple_anchors[:20]:
        fol_str = ", ".join(f"{fl}({c}x)" for fl, c in f_counts.most_common(4))
        print(f"  {fmt(a):18s} | Рецепты: {rec_c:3d}x | Этикетки: {', '.join(p_hits[:2]):28s} | Травник ({n_fol} л.): {fol_str}")


if __name__ == "__main__":
    main()

