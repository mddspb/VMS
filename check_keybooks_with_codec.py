import csv
import re
import math
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word
from match_canonical_keybook import normalize_latin_15c

def run_true_codec_stream(corpus_path: Path):
    """Прогоняет корпус строго по штатному алгоритму RosetteVolvelleCodec.py в 1-based координатах."""
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    addr_cnt = Counter()
    addr_pos = defaultdict(Counter)
    bigrams = Counter()
    out_nb = defaultdict(Counter)
    in_nb = defaultdict(Counter)
    samples = {"INTRO_F1R": [], "ZODIAC_CIRCLE": [], "BATH_NYMPHS": []}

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

            clean_text = re.sub(r"[.,]+", " ", re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw_text)))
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
                                    addr_cnt[a1b] += 1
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
                addr_cnt[a1b] += 1
                seq.append((tok, a1b))

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            n = len(seq)
            for i, (_, addr) in enumerate(seq):
                if i == 0:
                    addr_pos[addr]["START"] += 1
                elif i == n - 1:
                    addr_pos[addr]["END"] += 1
                if i < n - 1:
                    nxt = seq[i + 1][1]
                    bigrams[(addr, nxt)] += 1
                    out_nb[addr][nxt] += 1
                    in_nb[nxt][addr] += 1

            if folio == "f1r" and locus.startswith(("1,", "2,", "3,", "4,", "5,", "6,")):
                samples["INTRO_F1R"].append((folio, locus, seq))
            elif folio.startswith(("f70v", "f71", "f72", "f73")) and "Cc" in locus and len(samples["ZODIAC_CIRCLE"]) < 4:
                samples["ZODIAC_CIRCLE"].append((folio, locus, seq[:14]))
            elif folio.startswith(("f75", "f76", "f77", "f78", "f79", "f80", "f81", "f82", "f83", "f84")) and "Ln" in locus and len(samples["BATH_NYMPHS"]) < 12:
                samples["BATH_NYMPHS"].append((folio, locus, seq))

    tot = sum(addr_cnt.values())
    h1 = -sum((c / tot) * math.log2(c / tot) for c in addr_cnt.values())
    asym = sum(1 for (a, b), c in bigrams.items() if c >= 5 and max(c, bigrams.get((b, a), 0)) / max(1, min(c, bigrams.get((b, a), 0))) >= 3.0)
    chk = sum(1 for c in bigrams.values() if c >= 5)

    print(f"=== ИСТИННЫЙ ПОТОК RosetteVolvelleCodec (1-BASED) ===")
    print(f"Токенов: {tot} | Уникальных 1-based адресов: {len(addr_cnt)} | H1={h1:.4f} | Направленность биграмм: {asym}/{chk} ({asym/max(1,chk)*100:.1f}%)")
    return addr_cnt, addr_pos, out_nb, samples

def main():
    addr_cnt, addr_pos, out_nb, samples = run_true_codec_stream(Path("voynich_corpus.txt"))
    csv_path = Path("payload/VulgClementine.csv") if Path("payload/VulgClementine.csv").exists() else Path("payload/Vulgate.csv")

    books_verses = defaultdict(list)
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            b = row.get("Book") or row.get("book") or ""
            c = int(row.get("Chapter") or row.get("chapter") or 1)
            t = row.get("Text") or row.get("text") or ""
            if b and t:
                books_verses[b].append((c, t))

    for cname in ["Song of Solomon", "Ecclesiastes", "Baruch", "Tobit"]:
        bkey = next((b for b in books_verses if cname.lower() in b.lower()), None)
        if not bkey:
            continue
        all_words = normalize_latin_15c(" ".join(t for _, t in books_verses[bkey]))
        real_bigrams = set(zip(all_words, all_words[1:]))

        # 1. Прямая 1-based координатная сетка (Глава 1..8 -> R1=1..8)
        chapters = defaultdict(list)
        for c, t in books_verses[bkey]:
            chapters[c].append(normalize_latin_15c(t))

        grid_1b = {}
        for r1 in range(1, 9):
            stanzas = chapters.get(r1, [])
            for idx, w_list in enumerate(stanzas[:27]):
                r2 = (idx // 3) + 1
                r3 = (idx % 3) + 1
                for r4, w in enumerate(w_list[:8], start=1):
                    grid_1b[f"{r1}.{r2}.{r3}.{r4}"] = w

        valid_bg = sum(cnt for a, nd in out_nb.items() for b, cnt in nd.items() if cnt >= 5 and a in grid_1b and b in grid_1b and (grid_1b[a], grid_1b[b]) in real_bigrams)
        tot_bg = sum(cnt for a, nd in out_nb.items() for b, cnt in nd.items() if cnt >= 5 and a in grid_1b and b in grid_1b)

        print(f"\n--- {bkey} (1-based сетка: {len(grid_1b)} ячеек | Биграммы: {valid_bg/max(1,tot_bg)*100:.2f}%) ---")
        print("  f1r.1: " + " ".join(grid_1b.get(a, f"[{a}]") for _, a in samples["INTRO_F1R"][0][2]))
        if samples["ZODIAC_CIRCLE"]:
            print("  @Cc  : " + " ".join(grid_1b.get(a, f"[{a}]") for _, a in samples["ZODIAC_CIRCLE"][0][2][:10]))
        if samples["BATH_NYMPHS"]:
            print("  @Ln  : " + ", ".join(f"{w}->{grid_1b.get(a, '['+a+']')}" for _, _, seq in samples["BATH_NYMPHS"][:6] for w, a in seq))

if __name__ == "__main__":
    main()
