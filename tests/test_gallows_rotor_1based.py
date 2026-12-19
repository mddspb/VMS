import csv
import inspect
import re
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec
from match_canonical_keybook import normalize_latin_15c

# Базовые виселицы (устанавливают 1-й вектор) и расширенные (устанавливают 1-й И 2-й векторы)
EXT_GALLOWS = {"cth": 1, "cph": 2, "ckh": 3, "cfh": 4}
BASE_GALLOWS = {"t": 1, "p": 2, "k": 3, "f": 4}

def detect_gallows_vectors(word: str):
    """Возвращает (vec1, vec2) или None:
    - базовые t/p/k/f -> (1..4, None) — меняется только 1-й вектор
    - расширенные cth/cph/ckh/cfh -> (1..4, 1..4) — меняются оба вектора
    """
    for prefix, idx in EXT_GALLOWS.items():
        if word.startswith(prefix):
            return idx, idx  # Меняются 1-й и 2-й векторы
    for prefix, idx in BASE_GALLOWS.items():
        if word.startswith(prefix):
            return idx, None  # Меняется только 1-й вектор
    return None

def apply_gallows_preset(codec: RosetteVolvelleCodec, vec1: int, vec2: int | None):
    """Устанавливает начальное положение ротора (1-й и при необходимости 2-й вектор)."""
    # Используем штатный метод reset_full / атрибуты кодека с 0-based внутренним смещением
    s1 = (vec1 - 1) % 8
    if hasattr(codec, "reset_full"):
        sig = inspect.signature(codec.reset_full)
        kwargs = {}
        if "stopper_idx" in sig.parameters:
            kwargs["stopper_idx"] = s1
        if "to_center" in sig.parameters:
            kwargs["to_center"] = True
        if vec2 is not None:
            for alt_param in ("second_vector", "vec2", "secondary_idx", "rosette_idx", "layer_idx", "offset"):
                if alt_param in sig.parameters:
                    kwargs[alt_param] = (vec2 - 1)
                    break
        codec.reset_full(**kwargs)

    # Если у кодека второй вектор хранится как атрибут (например, secondary_pos / outer_pos / layer), обновляем его
    if vec2 is not None:
        for attr in ("secondary_pos", "second_vector", "vec2", "outer_idx", "layer", "phase"):
            if hasattr(codec, attr):
                setattr(codec, attr, (vec2 - 1))
                break

def decode_corpus_gallows_vectors(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    print("Сигнатура RosetteVolvelleCodec.reset_full:", inspect.signature(codec.reset_full))
    print("Атрибуты экземпляра кодека:", [k for k in vars(codec).keys()])

    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")
    addr_cnt = Counter()
    addr_pos = defaultdict(Counter)
    bigrams = Counter()
    out_nb = defaultdict(Counter)
    in_nb = defaultdict(Counter)

    samples = {"INTRO_F1R": [], "ZODIAC_CIRCLE": [], "BATH_NYMPHS": []}
    preset_stats = Counter()

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            m = line_pattern.match(raw_line.strip())
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            has_para_start = "<%>" in raw or "@P0" in locus or "*P0" in locus
            has_para_end = "<$>" in raw

            clean = re.sub(
                r"[.,]+", " ",
                re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw))
            )
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            if any(tag in locus for tag in ("@L0", "*L0", "=L0")):
                continue

            seq = []
            for idx, w in enumerate(words):
                gv = detect_gallows_vectors(w)
                is_preset = False
                if gv is not None and (idx == 0 or has_para_start):
                    v1, v2 = gv
                    apply_gallows_preset(codec, v1, v2)
                    is_preset = True
                    preset_stats["EXT_2VEC" if v2 is not None else "BASE_1VEC"] += 1

                try:
                    d = codec.decode_word(
                        w,
                        is_new_entry=is_preset,
                        is_line_end=(idx == len(words) - 1 and has_para_end)
                    )
                except ValueError:
                    continue

                if d.get("node_id") is not None:
                    r1, r2, r3, r4 = d["coords"]
                    addr_1b = f"{r1+1}.{r2+1}.{r3+1}.{r4+1}"
                    addr_cnt[addr_1b] += 1
                    seq.append((w, addr_1b))

            if not seq:
                continue

            n = len(seq)
            for i, (w, addr) in enumerate(seq):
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
            elif folio.startswith(("f70v", "f71", "f72", "f73")) and "Cc" in locus and len(samples["ZODIAC_CIRCLE"]) < 5:
                samples["ZODIAC_CIRCLE"].append((folio, locus, seq[:14]))
            elif folio.startswith(("f75", "f76", "f77", "f78", "f79", "f80", "f81", "f82", "f83", "f84")) and "Ln" in locus and len(samples["BATH_NYMPHS"]) < 16:
                samples["BATH_NYMPHS"].append((folio, locus, seq))

    tot_tokens = sum(addr_cnt.values())
    h1 = -sum((c / tot_tokens) * math.log2(c / tot_tokens) for c in addr_cnt.values())

    asym_pairs = 0
    checked_pairs = 0
    for (a, b), c_ab in bigrams.items():
        if c_ab >= 5:
            checked_pairs += 1
            c_ba = bigrams.get((b, a), 0)
            if max(c_ab, c_ba) / max(1, min(c_ab, c_ba)) >= 3.0:
                asym_pairs += 1

    print("\n=== 1. МЕТРИКИ ГРАФА ПРИ УСТАНОВКЕ ВЕКТОРОВ ПО ВИСЕЛИЦАМ (1-BASED) ===")
    print(f"Установок по виселицам: базовых (1-й вектор) = {preset_stats['BASE_1VEC']}, расширенных (оба вектора) = {preset_stats['EXT_2VEC']}")
    print(f"Всего декодировано токенов: {tot_tokens} | Уникальных 1-based адресов: {len(addr_cnt)} из 1728")
    print(f"Энтропия H1 адресов: {h1:.4f} бит | Направленных биграмм (>=3:1): {asym_pairs}/{checked_pairs} ({asym_pairs / max(1, checked_pairs) * 100:.1f}%)")
    print("Топ-10 самых частых 1-based адресов:")
    for a, c in addr_cnt.most_common(10):
        print(f"  {a:8s}: {c:4d} раз (start={addr_pos[a]['START']/c:.2f}, end={addr_pos[a]['END']/c:.2f})")

    return addr_cnt, addr_pos, out_nb, samples

def main():
    addr_cnt, addr_pos, out_nb, samples = decode_corpus_gallows_vectors(Path("voynich_corpus.txt"))

    csv_path = Path("payload/VulgClementine.csv")
    if not csv_path.exists():
        csv_path = Path("payload/Vulgate.csv")

    books_verses = defaultdict(list)
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            b = row.get("Book") or row.get("book") or ""
            c = int(row.get("Chapter") or row.get("chapter") or 1)
            v = int(row.get("Verse") or row.get("verse") or 1)
            t = row.get("Text") or row.get("text") or ""
            if b and t:
                books_verses[b].append((c, v, t))

    test_books = ["Ecclesiastes", "Baruch", "Tobit", "Judith", "Esther", "Song of Solomon"]
    print("\n=== 2. ПРОВЕРКА 1-BASED ПРОЕКЦИИ НА КНИГАХ-КАНДИДАТАХ ===")
    for cname in test_books:
        bkey = next((b for b in books_verses if cname.lower() in b.lower()), None)
        if not bkey:
            continue
        all_words = normalize_latin_15c(" ".join(t for _, _, t in books_verses[bkey]))
        real_bigrams = set(zip(all_words, all_words[1:]))

        chapters = defaultdict(list)
        for c, v, t in books_verses[bkey]:
            chapters[c].append(normalize_latin_15c(t))

        grid_1b = {}
        for r1 in range(1, 9):
            stanzas = chapters.get(r1, [])
            for idx, w_list in enumerate(stanzas[:27]):
                r2 = (idx // 3) + 1
                r3 = (idx % 3) + 1
                for r4, w in enumerate(w_list[:8], start=1):
                    grid_1b[f"{r1}.{r2}.{r3}.{r4}"] = w

        valid_bg = 0
        total_bg = 0
        for a, nxt_d in out_nb.items():
            for b, cnt in nxt_d.items():
                if cnt >= 5 and a in grid_1b and b in grid_1b:
                    total_bg += cnt
                    if (grid_1b[a], grid_1b[b]) in real_bigrams:
                        valid_bg += cnt
        coh = (valid_bg / max(1, total_bg)) * 100.0
        print(f"  {bkey:20s} | Ячеек: {len(grid_1b):4d}/1728 | Попадание в биграммы: {coh:5.2f}%")
        if cname in ("Ecclesiastes", "Song of Solomon"):
            print(f"    f1r.1 ({bkey}): " + " ".join(grid_1b.get(a, f"[{a}]") for _, a in samples["INTRO_F1R"][0][2]))

if __name__ == "__main__":
    main()
