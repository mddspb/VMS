import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    # Собираем все этикетки f88r-f102v с сохранением порядка на листе и номера строки
    pharma_by_folio = defaultdict(list)
    recipe_streams = []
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

            fnum_m = re.match(r"^f(\d+)", folio)
            fnum = int(fnum_m.group(1)) if fnum_m else 0

            if 88 <= fnum <= 102 and ("L" in locus):
                pharma_by_folio[folio].append((locus, seq))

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

    def fmt(a: str) -> str:
        w = addr_forms[a].most_common(1)[0][0] if addr_forms[a] else "?"
        return f"{a}({w})"

    # 1. Анализируем структуру полок/рядов на листах с аптекарскими сосудами (f88r, f89r1, f99r, f99v, f100r, f102r2, f102v2)
    target_folios = ["f88r", "f89r1", "f99r", "f99v", "f100r", "f102r2", "f102v2"]
    print("=== 1. РЯДЫ ЭТИКЕТОК НА ЛИСТАХ С АПТЕКАРСКИМИ СОСУДАМИ И ЧАСТЯМИ РАСТЕНИЙ ===")
    jar_candidates = Counter()      # 1-я этикетка в ряду (обычно у большого сосуда)
    plant_part_candidates = Counter()  # последующие этикетки в ряду (корень/лист/цветок)

    for fol in target_folios:
        entries = pharma_by_folio.get(fol, [])
        if not entries:
            continue
        print(f"\n  [{fol}] ({len(entries)} этикеток):")
        row_idx = 0
        for loc, seq in entries:
            is_row_start = "@" in loc
            if is_row_start:
                row_idx += 1
                pos_in_row = 1
            else:
                pos_in_row += 1
            tag = "СОСУД(1-я)" if pos_in_row == 1 else f"ЧАСТЬ({pos_in_row}-я)"
            for _, a in seq:
                if pos_in_row == 1:
                    jar_candidates[a] += 1
                else:
                    plant_part_candidates[a] += 1
            print(f"    Ряд {row_idx} | {tag:11s} | {loc:8s} -> " + " ".join(f"{w}[{a}]" for w, a in seq))

    # 2. Проверяем, как адреса из полок f88r-f102v ведут себя в живых контекстах рецептов f103r-f116r
    pharma_all_addrs = set(jar_candidates.keys()) | set(plant_part_candidates.keys())
    print("\n=== 2. ПРИМЕРЫ ЖИВЫХ ФРАЗ В РЕЦЕПТАХ (f103r-f116r), ГДЕ ВСТРЕЧАЮТСЯ ЭТИ АДРЕСА ===")
    shown = 0
    for (fol, loc), rseq in recipe_streams:
        hits = [i for i, (_, a) in enumerate(rseq) if a in pharma_all_addrs]
        if len(hits) >= 4 and shown < 10:
            shown += 1
            rendered = []
            for w, a in rseq[:18]:
                if a in jar_candidates and a not in plant_part_candidates:
                    rendered.append(f"{w}[{a}:JAR?]")
                elif a in plant_part_candidates:
                    rendered.append(f"{w}[{a}:PART?]")
                else:
                    rendered.append(f"{w}[{a}]")
            print(f"\n  [{fol}.{loc}]:")
            print("    " + " ".join(rendered))


if __name__ == "__main__":
    main()

