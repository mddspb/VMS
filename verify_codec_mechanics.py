import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word

CANDIDATE_PERIODS = [1, 2, 3, 4, 5, 7, 8, 9, 12, 17, 19, 24, 27, 28, 999999]
LINE_RE = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")


def test_roundtrip(period: int, n_words: int = 20):
    print(f"\n=== 1. КРУГЛЫЙ ТЕСТ (2 отдельных объекта) ПРИ STOPPER_PERIOD = {period} ===")
    enc = RosetteVolvelleCodec(use_rosette_graph=True)
    dec = RosetteVolvelleCodec(use_rosette_graph=True)
    enc.STOPPER_PERIOD = period
    dec.STOPPER_PERIOD = period
    enc.reset_full(0)
    dec.reset_full(0)

    sequence = [(i * 19) % 216 for i in range(n_words)]
    r1_channel = 4  # 'd' / 'da' -> nomenclator R1 = 5

    matches_canon = 0
    matches_homo = 0
    for target_node in sequence:
        w_canon = enc.encode_node(target_node, prefix_mod=r1_channel, stateful=True, homophonic=False)
        out_canon = dec.decode_word(w_canon)
        if out_canon["node_id"] == target_node:
            matches_canon += 1

    enc.reset_full(0)
    dec.reset_full(0)
    for idx, target_node in enumerate(sequence):
        w_homo = enc.encode_node(target_node, prefix_mod=r1_channel, stateful=True, homophonic=True)
        out_homo = dec.decode_word(w_homo)
        ok = out_homo["node_id"] == target_node
        if ok:
            matches_homo += 1
        if idx < 5 or idx in (16, 17, 18):
            print(
                f"  Шаг {idx:2d}: target={target_node:3d} -> EVA='{w_homo:<10}' "
                f"-> decoded={out_homo['node_id']:3d} (stopper={out_homo['stopper']}) | {'OK' if ok else 'MISMATCH'}"
            )

    print(f"Итого совпадений (канонический режим):   {matches_canon}/{n_words} ({100 * matches_canon / n_words:.1f}%)")
    print(f"Итого совпадений (омофонический режим):  {matches_homo}/{n_words} ({100 * matches_homo / n_words:.1f}%)")


def test_repetition_streak(period: int):
    print(f"\n=== 2. ТЕСТ НА ПОВТОРЫ ('daiin' 3 раза подряд) ПРИ STOPPER_PERIOD = {period} ===")
    dec = RosetteVolvelleCodec(use_rosette_graph=True)
    dec.STOPPER_PERIOD = period
    dec.reset_full(0)
    for i in range(3):
        out = dec.decode_word("daiin", is_new_entry=False)
        nom_code = f"{out['prefix_mod'] + 1}.{out['code'].split('.', 1)[1]}"
        print(
            f"  Повтор {i+1}: word='daiin' -> node_id={out['node_id']:3d} | "
            f"nomenclator={nom_code} | stopper={out['stopper']}"
        )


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
            if words:
                lines.append({"folio": folio, "locus": locus, "is_para": is_para, "has_eot": has_eot, "words": words})
    return lines


def sweep_periods(corpus_path: Path):
    if not corpus_path.exists():
        return
    lines = parse_corpus_lines(corpus_path)
    print(f"\n=== 3. СВИП ПЕРИОДОВ ПО СЕКТОРАМ НОМЕНКЛАТОРА (R1 = 1..8) | Строк: {len(lines)} ===")
    print(f"{'PERIOD':<8} | {'Акт. ячеек':<11} | {'Энтропия H1':<12} | {'Совп. f111r/v':<14} | {'Бот. якоря R1=7':<16} | {'dain в R1=5 (%)'}")
    print("-" * 92)

    for period in CANDIDATE_PERIODS:
        codec = RosetteVolvelleCodec(use_rosette_graph=True)
        codec.STOPPER_PERIOD = period
        codec.reset_full(0)

        addr_counts = Counter()
        r7_folio_counts = defaultdict(Counter)
        r7_section_counts = defaultdict(Counter)
        f111r_codes, f111v_codes = [], []
        dain_r5_hits = 0
        dain_total = 0
        pending_margin = None
        last_folio = ""

        for rec in lines:
            folio, locus, words = rec["folio"], rec["locus"], rec["words"]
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
                is_end = i == last_i
                use_m = pending_margin if (w_idx == 0 and "P" in locus) else None
                g_st, _ = codec.detect_gallows_command(tok)
                is_lg = (w_idx == 0) and (g_st is not None)

                try:
                    dec = codec.decode_word(tok, is_new, is_lg, is_end, use_m)
                    if use_m:
                        pending_margin = None
                except ValueError:
                    parts = _split_compound_voynich_word(tok)
                    if len(parts) > 1:
                        for p_i, part in enumerate(parts):
                            try:
                                sub = codec.decode_word(
                                    part, is_new and p_i == 0, is_lg and p_i == 0,
                                    is_end and p_i == len(parts) - 1, use_m if p_i == 0 else None,
                                )
                                if use_m and p_i == 0:
                                    pending_margin = None
                                if not sub.get("is_control"):
                                    nom_r1 = sub["prefix_mod"] + 1
                                    nom_code = f"{nom_r1}.{sub['code'].split('.', 1)[1]}"
                                    addr_counts[nom_code] += 1
                                    w_idx += 1
                            except ValueError:
                                break
                    continue

                if dec.get("is_control"):
                    continue

                nom_r1 = dec["prefix_mod"] + 1
                nom_code = f"{nom_r1}.{dec['code'].split('.', 1)[1]}"
                addr_counts[nom_code] += 1
                w_idx += 1

                if tok.lower() in ("dain", "daiin"):
                    dain_total += 1
                    if nom_r1 == 5:
                        dain_r5_hits += 1

                if nom_r1 == 7:
                    if is_herbal:
                        r7_folio_counts[nom_code][folio] += 1
                        r7_section_counts[nom_code]["herbal"] += 1
                    elif is_recipes:
                        r7_section_counts[nom_code]["recipes"] += 1

                if folio == "f111r":
                    f111r_codes.append(nom_code)
                elif folio == "f111v":
                    f111v_codes.append(nom_code)

            if rec["has_eot"]:
                codec.shift_soft()

        total_tok = sum(addr_counts.values())
        h1 = -sum((c / total_tok) * math.log2(c / total_tok) for c in addr_counts.values())
        pure_bot = sum(
            1 for code, f_cnts in r7_folio_counts.items()
            if sum(f_cnts.values()) >= 2
            and r7_section_counts[code]["recipes"] >= 1
            and (f_cnts.most_common(1)[0][1] / sum(f_cnts.values())) >= 0.50
        )
        shared_f111 = len(set(f111r_codes) & set(f111v_codes))
        p_label = "STATIC" if period >= 999999 else str(period)
        print(
            f"{p_label:<8} | {len(addr_counts):<11} | {h1:<12.4f} | {shared_f111:<14} | "
            f"{pure_bot:<16} | {100 * dain_r5_hits / max(1, dain_total):.1f}%"
        )


if __name__ == "__main__":
    test_roundtrip(period=1)
    test_roundtrip(period=17)
    test_repetition_streak(period=1)
    test_repetition_streak(period=17)
    sweep_periods(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt"))
