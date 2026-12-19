import csv
import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word
from match_canonical_keybook import normalize_latin_15c

def main():
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    sequences = defaultdict(list)
    zone_24_labels = Counter()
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
                a1b = f"{r1}.{r2}.{r3}.{r4}"
                seq.append((tok, a1b))
                if a1b.startswith("2.4."):
                    zone_24_labels[a1b] += 1

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            # Собираем реальные последовательности подписей (с учётом запятой ,Ln / ,Lz / ,Lc / ,Lf)
            for tag in ("Lz", "Ln", "Lc", "Lf", "Ls"):
                if tag in locus:
                    sequences[(tag, folio)].append((locus, seq))

    print("=== 1. РЕАЛЬНЫЕ ПОСЛЕДОВАТЕЛЬНОСТИ ПОДПИСЕЙ В ВОЙНИЧЕ (ПО ТИПАМ ЛОКУСОВ) ===")
    for tag in ("Lz", "Ln", "Lc", "Lf"):
        folios_with_tag = [(fol, items) for (t, fol), items in sequences.items() if t == tag]
        print(f"\n--- Тип подписи [{tag}] (найдено на {len(folios_with_tag)} страницах) ---")
        for fol, items in folios_with_tag[:4]:
            chain = [f"{w}[{a}]" for _, s in items for w, a in s]
            print(f"  {fol:6s} ({len(chain):2d} элементов): {' -> '.join(chain[:12])}" + (" ..." if len(chain) > 12 else ""))

    # 2. Ищем в Вульгате стихи/кластеры с максимальной плотностью имён и перечислений (10..30 элементов)
    csv_path = Path("payload/VulgClementine.csv") if Path("payload/VulgClementine.csv").exists() else Path("payload/Vulgate.csv")
    print("\n=== 2. ПЛОТНЫЕ ПЕРЕЧИСЛЕНИЯ И СПИСКИ В КНИГАХ ВУЛЬГАТЫ (ТОП-12 ПОСЛЕДОВАТЕЛЬНОСТЕЙ) ===")
    candidates = []
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            b = row.get("Book") or row.get("book") or ""
            c = int(row.get("Chapter") or row.get("chapter") or 1)
            v = int(row.get("Verse") or row.get("verse") or 1)
            raw_t = row.get("Text") or row.get("text") or ""
            # Считаем плотность имён собственных (с заглавной буквы внутри стиха) или перечислительных запятых
            proper_nouns = re.findall(r"\b[A-Z][a-z]{2,}\b", raw_t)
            commas = raw_t.count(",") + raw_t.count(";")
            words = normalize_latin_15c(raw_t)
            if len(words) >= 10 and (len(proper_nouns) >= 7 or commas >= 5):
                score = len(proper_nouns) * 2 + commas
                candidates.append((score, b, c, v, len(words), len(proper_nouns), commas, " ".join(words[:14])))

    candidates.sort(reverse=True)
    for sc, b, c, v, nw, npn, ncm, preview in candidates[:15]:
        print(f"  {b:18s} {c:2d}:{v:<2d} | слов={nw:2d}, имён={npn:2d}, запятых={ncm:2d} | {preview}...")

if __name__ == "__main__":
    main()
