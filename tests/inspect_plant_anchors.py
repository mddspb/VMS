import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    target_folios = {"f39r", "f39v", "f45r", "f51r", "f55v", "f56v", "f26v", "f1v", "f6v"}
    target_anchors = {"7.5.3.4", "7.3.1.1", "7.5.1.3", "7.9.3.2", "7.2.3.8", "3.5.1.4", "7.3.3.6"}

    folio_lines = defaultdict(list)
    anchor_recipe_snippets = defaultdict(list)
    addr_forms = defaultdict(Counter)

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

            if folio in target_folios:
                folio_lines[folio].append((locus, seq))

            fnum_m = re.match(r"^f(\d+)", folio)
            fnum = int(fnum_m.group(1)) if fnum_m else 0
            if 103 <= fnum <= 116 and "P" in locus:
                if is_paragraph_start and cur_rec:
                    for i, (w, a) in enumerate(cur_rec):
                        if a in target_anchors and len(anchor_recipe_snippets[a]) < 4:
                            win = cur_rec[max(0, i - 3):min(len(cur_rec), i + 4)]
                            anchor_recipe_snippets[a].append((cur_rec_meta, win))
                    cur_rec = []
                if not cur_rec:
                    cur_rec_meta = f"{folio}.{locus}"
                cur_rec.extend(seq)

    print("=== 1. ЗАГОЛОВКИ И СТРОКИ С ЯКОРНЫМИ РАСТЕНИЯМИ НА ЛИСТАХ ТРАВНИКА ===")
    for fol in ["f39r", "f39v", "f45r", "f51r", "f55v", "f56v", "f26v", "f1v", "f6v"]:
        lines = folio_lines.get(fol, [])
        if not lines:
            continue
        print(f"\n  [{fol}] (1-я строка-заголовок + строки с якорем):")
        for idx_l, (loc, seq) in enumerate(lines):
            has_anc = any(a in target_anchors for _, a in seq)
            if idx_l == 0 or has_anc:
                tag = "ЗАГОЛОВОК" if idx_l == 0 else "СТРОКА   "
                s_fmt = " ".join(f"**{w}[{a}]**" if a in target_anchors else f"{w}[{a}]" for w, a in seq)
                print(f"    {tag} ({loc:6s}): {s_fmt}")

    print("\n=== 2. УПОТРЕБЛЕНИЕ ЭТИХ ЖЕ РАСТЕНИЙ В РЕЦЕПТАХ (ОКНО +-3 СЛОВА) ===")
    for anc in ["7.5.3.4", "7.3.1.1", "7.5.1.3", "7.9.3.2", "7.2.3.8", "3.5.1.4", "7.3.3.6"]:
        snips = anchor_recipe_snippets.get(anc, [])
        top_w = addr_forms[anc].most_common(1)[0][0] if addr_forms[anc] else "?"
        print(f"\n  Якорь {anc}({top_w}):")
        for meta, win in snips:
            s_fmt = " ".join(f"**{w}[{a}]**" if a == anc else f"{w}[{a}]" for w, a in win)
            print(f"    [{meta:10s}]: {s_fmt}")


if __name__ == "__main__":
    main()


