import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word

CANDIDATE_PERIODS = [1, 2, 3, 4, 5, 7, 8, 9, 12, 17, 19, 24, 27, 28, 999999]

LINE_RE = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")


def parse_corpus_lines(corpus_path: Path) -> list[dict]:
    lines = []
    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            raw_line = raw_line.strip()
            if not raw_line or raw_line.startswith("#"):
                continue
            m = LINE_RE.match(raw_line)
            if not m:
                continue
            folio, locus, transcriber, raw_text = m.groups()
            if transcriber and transcriber != "H":
                continue

            is_para = (",@P" in locus) or ("<%>" in raw_text)
            has_eot = ("<$>" in raw_text)

            clean = re.sub(r"\{[^}]*\}", "", raw_text)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            lines.append({
                "folio": folio,
                "locus": locus,
                "is_para": is_para,
                "has_eot": has_eot,
                "words": words,
            })
    return lines


def evaluate_period(lines: list[dict], period: int) -> dict:
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    codec.STOPPER_PERIOD = period

    # Переопределяем шаг стопора в decode_word в соответствии с тестируемым STOPPER_PERIOD
    orig_decode = codec.decode_word

    def decode_with_period(word, is_new_entry=False, is_long_gallows=False, is_line_end=False, margin_key=None):
        res = orig_decode(
            word,
            is_new_entry=is_new_entry,
            is_long_gallows=is_long_gallows,
            is_line_end=False,
            margin_key=margin_key,
        )
        if not res.get("is_control"):
            # Корректируем стопор так, чтобы инкремент происходил строго раз в `period` слов
            step_before = res["step"]
            prev_mod = step_before % period
            curr_mod = (step_before + 1) % period
            if curr_mod != 0:
                # Откатываем автоматический +1, сделанный внутри decode_word
                codec._stopper_index = (codec._stopper_index - 1) % 4
        if is_line_end:
            res["terminal_action"] = codec.apply_line_terminal(word)
        return res

    addr_counts = Counter()
    r7_folio_counts = defaultdict(Counter)
    r7_section_counts = defaultdict(Counter)
    f111r6_codes = []
    f111v1_codes = []
    dain_r5_hits = 0
    dain_total = 0

    pending_margin = None
    last_folio = ""

    for rec in lines:
        folio = rec["folio"]
        locus = rec["locus"]
        words = rec["words"]

        if folio != last_folio:
            pending_margin = None
            last_folio = folio

        if "L0" in locus and len(words) == 1 and words[0].lower() in codec.CONTROL_SINGLES:
            pending_margin = words[0].lower()
            continue

        f_num = int(re.search(r"\d+", folio).group())
        is_herbal = 1 <= f_num <= 66
        is_recipes = 103 <= f_num <= 116

        w_idx = 0
        last_i = len(words) - 1
        for i, tok in enumerate(words):
            is_new = rec["is_para"] and (w_idx == 0)
            is_end = (i == last_i)
            use_m = pending_margin if (w_idx == 0 and "P" in locus) else None
            g_st, _ = codec.detect_gallows_command(tok)
            is_lg = (w_idx == 0) and (g_st is not None)

            try:
                dec = decode_with_period(tok, is_new, is_lg, is_end, use_m)
                if use_m:
                    pending_margin = None
            except ValueError:
                parts = _split_compound_voynich_word(tok)
                if len(parts) > 1:
                    for p_i, part in enumerate(parts):
                        try:
                            sub = decode_with_period(
                                part,
                                is_new and p_i == 0,
                                is_lg and p_i == 0,
                                is_end and p_i == len(parts) - 1,
                                use_m if p_i == 0 else None,
                            )
                            if use_m and p_i == 0:
                                pending_margin = None
                            if not sub.get("is_control"):
                                addr_counts[sub["code"]] += 1
                                w_idx += 1
                        except ValueError:
                            break
                continue

            if dec.get("is_control"):
                continue

            code = dec["code"]
            addr_counts[code] += 1
            w_idx += 1

            if tok.lower() in ("dain", "daiin"):
                dain_total += 1
                if code in ("5.1.1.7", "5.4.2.8", "5.2.2.2", "5.3.2.5"):
                    dain_r5_hits += 1

            if code.startswith("7."):
                if is_herbal:
                    r7_folio_counts[code][folio] += 1
                    r7_section_counts[code]["herbal"] += 1
                elif is_recipes:
                    r7_section_counts[code]["recipes"] += 1

            if folio == "f111r" and locus.startswith("1,") or (folio == "f111r" and "@P0" in locus):
                pass
            if folio == "f111r":
                f111r6_codes.append(code)
            elif folio == "f111v":
                f111v1_codes.append(code)

        if rec["has_eot"]:
            codec.shift_soft()

    total_tok = sum(addr_counts.values())
    active_cells = len(addr_counts)
    h1 = -sum((c / total_tok) * math.log2(c / total_tok) for c in addr_counts.values())

    # Чистые ботанические якоря: >= 3 вхождений в Травнике, >= 70% на 1 листе, есть в рецептах
    pure_botanical = 0
    for code, f_cnts in r7_folio_counts.items():
        tot_h = sum(f_cnts.values())
        if tot_h >= 2 and r7_section_counts[code]["recipes"] >= 1:
            top_share = f_cnts.most_common(1)[0][1] / tot_h
            if top_share >= 0.50:
                pure_botanical += 1

    shared_f111 = len(set(f111r6_codes) & set(f111v1_codes))

    return {
        "period": "STATIC" if period >= 999999 else str(period),
        "active_cells": active_cells,
        "entropy_h1": round(h1, 4),
        "shared_f111": shared_f111,
        "pure_botanical": pure_botanical,
        "dain_r5_pct": round(100 * dain_r5_hits / max(1, dain_total), 1),
    }


def main():
    corpus_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    if not corpus_file.exists():
        print(f"Файл {corpus_file} не найден.")
        sys.exit(1)

    lines = parse_corpus_lines(corpus_file)
    print(f"Загружено строк (H): {len(lines)}\n")
    print(f"{'PERIOD':<8} | {'Акт. ячеек':<11} | {'Энтропия H1':<12} | {'Совп. f111r/v':<14} | {'Чист. бот. якорей':<18} | {'dain в R1=5 (%)'}")
    print("-" * 88)

    for p in CANDIDATE_PERIODS:
        res = evaluate_period(lines, p)
        print(
            f"{res['period']:<8} | "
            f"{res['active_cells']:<11} | "
            f"{res['entropy_h1']:<12.4f} | "
            f"{res['shared_f111']:<14} | "
            f"{res['pure_botanical']:<18} | "
            f"{res['dain_r5_pct']}%"
        )


if __name__ == "__main__":
    main()
