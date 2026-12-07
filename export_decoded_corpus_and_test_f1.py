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

    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    out_txt = out_dir / "voynich_decoded_corpus.txt"
    out_jsonl = out_dir / "voynich_decoded_corpus.jsonl"

    pending_margin_key = None
    last_folio = ""
    total_lines = 0
    total_tokens = 0

    blind_test_folios = {"f1r", "f1v"}
    blind_test_output = {"f1r": [], "f1v": []}

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f_in, \
         out_txt.open("w", encoding="utf-8") as f_txt, \
         out_jsonl.open("w", encoding="utf-8") as f_jsonl:

        f_txt.write("# VOYNICH MANUSCRIPT — FULL DECODED NOMENCLATOR CORPUS (EVA H -> R1.R2.R3.R4)\n\n")

        for raw_line in f_in:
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
                f_txt.write(f"\n==================== FOLIO {folio} ====================\n")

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
                                    addr = f"{r1}.{r2}.{r3}.{r4}"
                                    gloss = lexicon.get(addr, {}).get("gloss_tag", "?")
                                    seq.append({"eva": part, "addr": addr, "gloss": gloss})
                                    word_idx += 1
                            except ValueError:
                                pass
                    continue

                if dec.get("is_control"):
                    continue
                word_idx += 1
                r1, r2, r3, r4 = [int(x) + 1 for x in dec["code"].split(".")]
                addr = f"{r1}.{r2}.{r3}.{r4}"
                gloss = lexicon.get(addr, {}).get("gloss_tag", "?")
                seq.append({"eva": tok, "addr": addr, "gloss": gloss})

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            total_lines += 1
            total_tokens += len(seq)

            # Записываем в JSONL
            rec_obj = {
                "folio": folio,
                "locus": locus,
                "is_paragraph_start": is_paragraph_start,
                "has_end_of_thought": has_end_of_thought,
                "tokens": seq,
            }
            f_jsonl.write(json.dumps(rec_obj, ensure_ascii=False) + "\n")

            # Записываем в TXT
            flags = []
            if is_paragraph_start:
                flags.append("PARA_START")
            if has_end_of_thought:
                flags.append("EOT<$>")
            flag_str = f" [{'|'.join(flags)}]" if flags else ""
            eva_line = " ".join(t["eva"] for t in seq)
            code_line = " ".join(f"{t['eva']}[{t['addr']}:{t['gloss']}]" for t in seq)
            f_txt.write(f"<{folio}.{locus}>{flag_str}\n  EVA : {eva_line}\n  CODE: {code_line}\n")

            if folio in blind_test_folios:
                blind_test_output[folio].append((locus, is_paragraph_start, has_end_of_thought, seq))

    print(f"Выгрузка всего корпуса завершена:")
    print(f"  - {out_txt} ({total_lines} строк, {total_tokens} декодированных токенов)")
    print(f"  - {out_jsonl}")

    # Выводим слепой тест первого разворота (f1r и f1v)
    for fol in ["f1r", "f1v"]:
        print(f"\n================ СЛЕПОЙ ТЕСТ: ЛИСТ [{fol}] ================")
        for locus, is_p, is_eot, seq in blind_test_output[fol]:
            fl = []
            if is_p:
                fl.append("НАЧАЛО АБЗАЦА")
            if is_eot:
                fl.append("КОНЕЦ МЫСЛИ <$>")
            f_s = f" [{' | '.join(fl)}]" if fl else ""
            print(f"\nСтрока {locus}{f_s}:")
            print("  " + "  |  ".join(f"{t['eva']} [{t['addr']}] ({t['gloss']})" for t in seq))


if __name__ == "__main__":
    main()
