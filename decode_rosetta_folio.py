import json
import re
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def main():
    lex_path = Path("docs/voynich_nomenclator_lexicon.json")
    if not lex_path.exists():
        lex_path = Path("voynich_nomenclator_lexicon.json")
    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    target_folio = "f39v"
    decoded_lines = []
    pending_margin_key = None
    last_folio = ""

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

            if folio == target_folio and seq:
                decoded_lines.append((locus, is_paragraph_start, has_end_of_thought, seq))

    print(f"=== ПОЛНЫЙ ПОСТРОЧНЫЙ РАЗБОР РОЗЕТТСКОГО ЛИСТА [{target_folio}] ===")
    for locus, is_p_start, is_eot, seq in decoded_lines:
        flags = []
        if is_p_start:
            flags.append("НАЧАЛО АБЗАЦА")
        if is_eot:
            flags.append("КОНЕЦ МЫСЛИ <$>")
        flag_str = f" [{' | '.join(flags)}]" if flags else ""
        print(f"\n--- Строка {locus}{flag_str} ---")
        for tok, addr in seq:
            entry = lexicon.get(addr, {})
            tag = entry.get("gloss_tag", "?")
            desc = entry.get("description", "нет в словаре")
            rec_cnt = entry.get("section_distribution", {}).get("recipes", 0)
            p_lbl = f" | Банки: {', '.join(entry.get('pharma_labels', [])[:2])}" if entry.get("pharma_labels") else ""
            print(f"  {tok:12s} -> [{addr:7s}] | {tag:22s} | Рец:{rec_cnt:3d}x | {desc}{p_lbl}")


if __name__ == "__main__":
    main()
