import csv
import math
import re
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec
from match_canonical_keybook import normalize_latin_15c

VOWELS = set("AEIOUY")


def syllabify_latin_word(word: str) -> list[str]:
    """Разбивает латинское слово XV века на открытые/закрытые слоги (2-3 буквы)."""
    w = word.upper()
    if len(w) <= 3:
        return [w]
    syllables = []
    cur = ""
    skip_next = False
    for i, ch in enumerate(w):
        if skip_next:
            skip_next = False
            continue
        cur += ch
        if ch in VOWELS:
            if i + 2 < len(w) and w[i + 1] not in VOWELS and w[i + 2] in VOWELS:
                syllables.append(cur)
                cur = ""
            elif i + 2 < len(w) and w[i + 1] not in VOWELS and w[i + 2] not in VOWELS:
                cur += w[i + 1]
                skip_next = True
                syllables.append(cur)
                cur = ""
            elif i == len(w) - 1:
                syllables.append(cur)
                cur = ""
    if cur:
        if syllables:
            syllables[-1] += cur
        else:
            syllables.append(cur)

    res = []
    for s in syllables:
        while len(s) > 3:
            res.append(s[:2])
            s = s[2:]
        if s:
            res.append(s)
    return res


def build_latin_syllable_model(csv_path: Path, max_rows: int = 8000):
    syl_cnt = Counter()
    syl_bg = Counter()
    syl_start = Counter()
    syl_end = Counter()

    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for idx, row in enumerate(csv.DictReader(f)):
            if idx >= max_rows:
                break
            t = row.get("Text") or row.get("text") or ""
            words = normalize_latin_15c(t)
            verse_syls = []
            for w in words:
                verse_syls.extend(syllabify_latin_word(w))
            if not verse_syls:
                continue
            syl_start[verse_syls[0]] += 1
            syl_end[verse_syls[-1]] += 1
            for s in verse_syls:
                syl_cnt[s] += 1
            for a, b in zip(verse_syls, verse_syls[1:]):
                syl_bg[(a, b)] += 1

    tot = sum(syl_cnt.values())
    h1 = -sum((c / tot) * math.log2(c / tot) for c in syl_cnt.values())
    tot_bg = sum(syl_bg.values())
    h2 = -sum((c / tot_bg) * math.log2(c / tot_bg) for c in syl_bg.values()) - h1
    asym = sum(
        1 for (a, b), c in syl_bg.items()
        if c >= 10 and max(c, syl_bg.get((b, a), 0)) / max(1, min(c, syl_bg.get((b, a), 0))) >= 3.0
    )
    chk = sum(1 for c in syl_bg.values() if c >= 10)
    return syl_cnt, syl_bg, syl_start, syl_end, h1, h2, asym, chk


def main():
    csv_path = (
        Path("payload/VulgClementine.csv")
        if Path("payload/VulgClementine.csv").exists()
        else Path("payload/Vulgate.csv")
    )
    syl_cnt, syl_bg, syl_start, syl_end, lat_h1, lat_h2, lat_asym, lat_chk = build_latin_syllable_model(csv_path)

    print("=== 1. ЭТАЛОННАЯ ФОНОТАКТИКА СЛОГОВ ЛАТЫНИ XV ВЕКА ===")
    print(
        f"Уникальных слогов: {len(syl_cnt)} | Энтропия H1={lat_h1:.4f} бит | "
        f"Условная H2={lat_h2:.4f} бит | Направленность: {lat_asym}/{lat_chk} ({lat_asym / max(1, lat_chk) * 100:.1f}%)"
    )
    print("Топ-15 слогов латыни:", ", ".join(f"{s}({c})" for s, c in syl_cnt.most_common(15)))

    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    levels = {
        "L1_FULL_1728 (R1.R2.R3.R4)": {"cnt": Counter(), "bg": Counter(), "start": Counter(), "end": Counter()},
        "L2_NODE_216 (node_id 0..215)": {"cnt": Counter(), "bg": Counter(), "start": Counter(), "end": Counter()},
        "L3_SLOT_72 (R2xR4 9x8)": {"cnt": Counter(), "bg": Counter(), "start": Counter(), "end": Counter()},
        "L4_ALPHA_24 (R3xR4 3x8)": {"cnt": Counter(), "bg": Counter(), "start": Counter(), "end": Counter()},
    }

    samples = {"F1R": [], "LN": [], "LZ": []}
    pending_margin_key = None
    last_folio = ""

    with Path("voynich_corpus.txt").open("r", encoding="utf-8", errors="ignore") as f:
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
                    continue
                if dec.get("is_control"):
                    continue
                word_idx += 1
                r1, r2, r3, r4 = [int(x) + 1 for x in dec["code"].split(".")]
                nid = dec["node_id"]
                seq.append({
                    "w": tok,
                    "L1": f"{r1}.{r2}.{r3}.{r4}",
                    "L2": nid,
                    "L3": (r2 - 1) * 8 + (r4 - 1),
                    "L4": (r3 - 1) * 8 + (r4 - 1),
                })

            if has_end_of_thought:
                codec.shift_soft()
            if not seq:
                continue

            for lname, lkey in [
                ("L1_FULL_1728 (R1.R2.R3.R4)", "L1"),
                ("L2_NODE_216 (node_id 0..215)", "L2"),
                ("L3_SLOT_72 (R2xR4 9x8)", "L3"),
                ("L4_ALPHA_24 (R3xR4 3x8)", "L4"),
            ]:
                vals = [item[lkey] for item in seq]
                levels[lname]["start"][vals[0]] += 1
                levels[lname]["end"][vals[-1]] += 1
                for v in vals:
                    levels[lname]["cnt"][v] += 1
                for a, b in zip(vals, vals[1:]):
                    levels[lname]["bg"][(a, b)] += 1

            if folio == "f1r" and locus.startswith(("1,", "2,", "3,", "4,", "5,", "6,")):
                samples["F1R"].append((locus, seq))
            elif "Ln" in locus and len(samples["LN"]) < 10:
                samples["LN"].append((folio, locus, seq))
            elif "Lz" in locus and len(samples["LZ"]) < 10:
                samples["LZ"].append((folio, locus, seq))

    print("\n=== 2. СРАВНЕНИЕ ЭНТРОПИИ И ФОНОТАКТИКИ ПО УРОВНЯМ СВЕРТКИ ВОЛЬВЕЛЛЫ ===")
    for lname, d in levels.items():
        tot = sum(d["cnt"].values())
        h1 = -sum((c / tot) * math.log2(c / tot) for c in d["cnt"].values())
        tot_bg = sum(d["bg"].values())
        h2 = -sum((c / tot_bg) * math.log2(c / tot_bg) for c in d["bg"].values()) - h1
        asym = sum(
            1 for (a, b), c in d["bg"].items()
            if c >= 5 and max(c, d["bg"].get((b, a), 0)) / max(1, min(c, d["bg"].get((b, a), 0))) >= 3.0
        )
        chk = sum(1 for c in d["bg"].values() if c >= 5)
        print(
            f"  {lname:29s} | Уник={len(d['cnt']):4d} | H1={h1:.4f} (эталон {lat_h1:.4f}) | "
            f"H2={h2:.4f} (эталон {lat_h2:.4f}) | Асимметрия={asym}/{chk} ({asym / max(1, chk) * 100:.1f}%)"
        )

    top_syls = [s for s, _ in syl_cnt.most_common(216)]
    top_nodes = [n for n, _ in levels["L2_NODE_216 (node_id 0..215)"]["cnt"].most_common(216)]
    node_to_syl = {n: top_syls[i] for i, n in enumerate(top_nodes)}

    latin_vocab = set()
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            t = row.get("Text") or row.get("text") or ""
            for w in normalize_latin_15c(t):
                if len(w) >= 3:
                    latin_vocab.add(w)

    print("\n=== 3. ПРОЕКЦИЯ 216 УЗЛОВ ВОЛЬВЕЛЛЫ НА ТОП-216 СЛОГОВ ЛАТЫНИ (f1r.1 - f1r.6) ===")
    for loc, seq in samples["F1R"]:
        syls = [node_to_syl.get(x["L2"], "?") for x in seq]
        joined = "".join(syls)
        hits = [w for w in latin_vocab if len(w) >= 4 and w in joined]
        hits.sort(key=len, reverse=True)
        print(f"  f1r.{loc:6s}: {'-'.join(syls):38s} -> {joined:24s} | слова>=4б: {', '.join(hits[:5])}")

    print("\n=== 4. ПРОЕКЦИЯ НА ПОДПИСИ КУПАЛЬЩИЦ (Ln) И ЗОДИАКА (Lz) ===")
    for fol, loc, seq in samples["LN"][:8]:
        syls = "".join(node_to_syl.get(x["L2"], "?") for x in seq)
        w_raw = " ".join(x["w"] for x in seq)
        print(f"  [Ln] {fol}.{loc:6s} ({w_raw:12s}) -> {syls}")
    for fol, loc, seq in samples["LZ"][:8]:
        syls = "".join(node_to_syl.get(x["L2"], "?") for x in seq)
        w_raw = " ".join(x["w"] for x in seq)
        print(f"  [Lz] {fol}.{loc:6s} ({w_raw:12s}) -> {syls}")
        
if __name__ == "__main__":
    main()