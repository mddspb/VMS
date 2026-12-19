import csv
import re
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec
from match_canonical_keybook import normalize_latin_15c

def classify_book_words(words: list[str]) -> dict[str, list[str]]:
    """Делит уникальные словоформы книги на 4 объективные синтаксические роли по их позициям в тексте."""
    word_cnt = Counter(words)
    lines = [words[i:i+8] for i in range(0, len(words), 8)]
    pos_cnt = defaultdict(Counter)
    out_nb = defaultdict(Counter)
    in_nb = defaultdict(Counter)

    for line in lines:
        n = len(line)
        for i, w in enumerate(line):
            if i == 0:
                pos_cnt[w]["START"] += 1
            elif i == n - 1:
                pos_cnt[w]["END"] += 1
            if i < n - 1:
                nxt = line[i + 1]
                out_nb[w][nxt] += 1
                in_nb[nxt][w] += 1

    buckets = defaultdict(list)
    for w, tot in word_cnt.most_common():
        ps = pos_cnt[w]["START"] / tot
        pe = pos_cnt[w]["END"] / tot
        out_tot = sum(out_nb[w].values()) or 1
        in_tot = sum(in_nb[w].values()) or 1
        oe = -sum((c / out_tot) * math.log2(c / out_tot) for c in out_nb[w].values())
        ie = -sum((c / in_tot) * math.log2(c / in_tot) for c in in_nb[w].values())

        if tot >= 5 and ps >= 0.25 and pe < 0.10:
            buckets["INITIATOR"].append(w)
        elif tot >= 4 and pe >= 0.22 and ps < 0.12:
            buckets["TERMINATOR"].append(w)
        elif tot >= 8 and oe > 4.2 and ie > 4.2:
            buckets["CORE_FUNCTIONAL"].append(w)
        else:
            buckets["CONTENT_NOMINAL"].append(w)
    return buckets

def parse_voynich_corpus(corpus_path: Path):
    """Разбирает корпус на все строки, собирает частоты всех 1402 адресов и извлекает 3 тестовые зоны."""
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    addr_cnt = Counter()
    addr_pos = defaultdict(Counter)
    out_nb = defaultdict(Counter)
    in_nb = defaultdict(Counter)

    samples = {
        "INTRO_F1R": [],      # Вступление f1r.1..6
        "ZODIAC_CIRCLE": [],  # Круговые тексты Зодиака (@Cc на f70v-f73v)
        "BATH_NYMPHS": [],    # Подписи девушек в бассейнах (@Ln на f75r-f84v)
    }

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            m = line_pattern.match(raw_line.strip())
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            clean = re.sub(
                r"[.,]+", " ",
                re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw))
            )
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            seq = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    d = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if d.get("node_id") is not None:
                    addr = d["code"]
                    addr_cnt[addr] += 1
                    seq.append((w, addr))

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
                    out_nb[addr][nxt] += 1
                    in_nb[nxt][addr] += 1

            # Сохраняем тестовые выборки по 3 жанрам
            if folio == "f1r" and locus.startswith(("1,", "2,", "3,", "4,", "5,", "6,")):
                samples["INTRO_F1R"].append((folio, locus, seq))
            elif folio.startswith(("f70v", "f71", "f72", "f73")) and "Cc" in locus and len(samples["ZODIAC_CIRCLE"]) < 5:
                samples["ZODIAC_CIRCLE"].append((folio, locus, seq[:14]))
            elif folio.startswith(("f75", "f76", "f77", "f78", "f79", "f80", "f81", "f82", "f83", "f84")) and "Ln" in locus and len(samples["BATH_NYMPHS"]) < 16:
                samples["BATH_NYMPHS"].append((folio, locus, seq))

    # Классифицируем все 1402 адреса Войнича по тем же 4 ролям
    v_buckets = defaultdict(list)
    for addr, tot in addr_cnt.most_common():
        ps = addr_pos[addr]["START"] / tot
        pe = addr_pos[addr]["END"] / tot
        out_tot = sum(out_nb[addr].values()) or 1
        in_tot = sum(in_nb[addr].values()) or 1
        oe = -sum((c / out_tot) * math.log2(c / out_tot) for c in out_nb[addr].values())
        ie = -sum((c / in_tot) * math.log2(c / in_tot) for c in in_nb[addr].values())

        if tot >= 40 and ps >= 0.28 and pe < 0.08:
            v_buckets["INITIATOR"].append(addr)
        elif tot >= 40 and pe >= 0.22 and ps < 0.12:
            v_buckets["TERMINATOR"].append(addr)
        elif tot >= 80 and oe > 6.2 and ie > 6.2:
            v_buckets["CORE_FUNCTIONAL"].append(addr)
        else:
            v_buckets["CONTENT_NOMINAL"].append(addr)

    return v_buckets, addr_cnt, out_nb, samples

def main():
    csv_path = Path("payload/VulgClementine.csv")
    if not csv_path.exists():
        csv_path = Path("payload/Vulgate.csv")

    books_verses = defaultdict(list)
    with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
        for row in csv.DictReader(f):
            b = row.get("Book") or row.get("book") or ""
            t = row.get("Text") or row.get("text") or ""
            if b and t:
                books_verses[b].append(t)

    v_buckets, addr_cnt, v_out_nb, samples = parse_voynich_corpus(Path("voynich_corpus.txt"))
    candidates = ["Tobit", "Lamentations", "Ecclesiastes", "Song of Solomon"]

    report = []
    for cname in candidates:
        bkey = next((b for b in books_verses if cname.lower() in b.lower()), None)
        if not bkey:
            continue
        words = normalize_latin_15c(" ".join(books_verses[bkey]))
        b_buckets = classify_book_words(words)

        # Множество реальных латинских биграмм книги (и окончаний/связок)
        real_bigrams = set(zip(words, words[1:]))

        # Строим таблицу соответствия: адрес Войнича -> слово книги внутри той же роли
        mapping = {}
        for role in ("INITIATOR", "TERMINATOR", "CORE_FUNCTIONAL", "CONTENT_NOMINAL"):
            v_list = v_buckets[role]
            b_list = b_buckets[role] or b_buckets["CONTENT_NOMINAL"]
            for i, addr in enumerate(v_list):
                mapping[addr] = b_list[i % len(b_list)]

        # Оценка когерентности: сколько из Топ-500 биграмм адресов Войнича дают реальные латинские биграммы книги
        valid_bg = 0
        total_bg = 0
        for a, nxt_dict in v_out_nb.items():
            for b, cnt in nxt_dict.items():
                if cnt >= 5 and a in mapping and b in mapping:
                    total_bg += cnt
                    if (mapping[a], mapping[b]) in real_bigrams:
                        valid_bg += cnt
        coherence = (valid_bg / max(1, total_bg)) * 100.0

        header = f"=================================================================\nКНИГА-КЛЮЧ: {bkey} | Прямое попадание в латинские биграммы книги: {coherence:.2f}%"
        report.append(header)

        report.append("\n[1. ВСТУПЛЕНИЕ f1r.1 - f1r.6]")
        for fol, loc, seq in samples["INTRO_F1R"]:
            dec = " ".join(mapping.get(a, "?") for _, a in seq)
            report.append(f"  {fol}.{loc:8s}: {dec}")

        report.append("\n[2. КРУГОВЫЕ ТЕКСТЫ ЗОДИАКА @Cc (f70v - f73v)]")
        for fol, loc, seq in samples["ZODIAC_CIRCLE"]:
            dec = " ".join(mapping.get(a, "?") for _, a in seq)
            report.append(f"  {fol}.{loc:8s}: {dec}")

        report.append("\n[3. ПОДПИСИ ДЕВУШЕК В БАССЕЙНАХ @Ln (f75r - f84v)]")
        nymph_items = []
        for fol, loc, seq in samples["BATH_NYMPHS"]:
            dec = " ".join(mapping.get(a, "?") for _, a in seq)
            raw_s = ".".join(w for w, _ in seq)
            nymph_items.append(f"{fol}.{loc}({raw_s})={dec}")
        report.append("  " + " | ".join(nymph_items[:8]))
        report.append("  " + " | ".join(nymph_items[8:16]) + "\n")

    out_str = "\n".join(report)
    Path("docs/keybook_4way_examination.txt").write_text(out_str, encoding="utf-8")
    print(out_str)

if __name__ == "__main__":
    main()
