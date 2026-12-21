import re
import sys
import math
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec
from analysis.reporting import publish_report

def entropy(counter: Counter) -> float:
    tot = sum(counter.values())
    if tot == 0:
        return 0.0
    return -sum((c / tot) * math.log2(c / tot) for c in counter.values() if c > 0)

def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    raw_words_cnt = Counter()
    addr_1728_cnt = Counter()
    node_216_cnt = Counter()

    marginal_labels = []   # (@Lz, @Ln, @Lf)
    body_trigrams = defaultdict(list)  # (addr1, addr2, addr3) -> [(folio, locus, raw_words)]

    with c_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_pattern.match(line.strip())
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
                    addr = d["code"]        # r1.r2.r3.r4 (1728 адресов)
                    node = d["node_id"]     # VALVA_000..215 (216 узлов)
                    raw_words_cnt[w] += 1
                    addr_1728_cnt[addr] += 1
                    node_216_cnt[node] += 1
                    seq.append((w, addr, node))

            if not seq:
                continue

            # Одиночные подписи у нимф / звёзд / сосудов
            if any(tag in locus for tag in ("Lz", "Ln", "Lf")) and len(seq) <= 2:
                marginal_labels.append((folio, locus, seq))

            # Триграммы адресов в основном тексте
            if len(seq) >= 3:
                for i in range(len(seq) - 2):
                    tri = (seq[i][1], seq[i+1][1], seq[i+2][1])
                    raw_tri = f"{seq[i][0]} {seq[i+1][0]} {seq[i+2][0]}"
                    body_trigrams[tri].append((folio, locus, raw_tri))

    print("=== 1. ЭФФЕКТ СГЛАЖИВАНИЯ ВОЛЬВЕЛЛЫ (ЭНТРОПИЯ И ТОП-КОНЦЕНТРАЦИЯ) ===")
    print(f"Уникальных слов EVA: {len(raw_words_cnt)} | Энтропия H1: {entropy(raw_words_cnt):.4f} бит")
    print(f"Уникальных адресов (1728): {len(addr_1728_cnt)} | Энтропия H1: {entropy(addr_1728_cnt):.4f} бит")
    print(f"Уникальных узлов розеток (216): {len(node_216_cnt)} | Энтропия H1: {entropy(node_216_cnt):.4f} бит")

    top20_addrs = {a for a, _ in addr_1728_cnt.most_common(20)}
    print("\nТоп-15 самых частых адресов (кандидаты на служебные слова книги-ключа):")
    for a, c in addr_1728_cnt.most_common(15):
        print(f"  Адрес {a:8s}: {c:4d} раз")

    print("\n=== 2. АУДИТ ОДИНОЧНЫХ ПОДПИСЕЙ У НИМФ/ЗВЁЗД (@Lz, @Ln, @Lf) ===")
    label_addrs = Counter()
    overlap_with_top20 = 0
    for folio, locus, seq in marginal_labels:
        for w, a, n in seq:
            label_addrs[a] += 1
            if a in top20_addrs:
                overlap_with_top20 += 1
    tot_lbl_tokens = sum(label_addrs.values())
    print(f"Всего одиночных подписей: {len(marginal_labels)} ({tot_lbl_tokens} токенов, {len(label_addrs)} уник. адресов)")
    print(f"Попаданий в Топ-20 'служебных' адресов: {overlap_with_top20} ({overlap_with_top20 / max(1, tot_lbl_tokens) * 100:.1f}%)")
    print("Примеры повторяющихся адресов в подписях:")
    for a, c in label_addrs.most_common(10):
        examples = [f"{fol}:{loc}({s[0][0]})" for fol, loc, s in marginal_labels if s[0][1] == a][:4]
        print(f"  Адрес {a:8s} ({c} раз): {', '.join(examples)}")

    print("\n=== 3. ПОВТОРЯЮЩИЕСЯ ТРИГРАММЫ АДРЕСОВ В РАЗНЫХ МЕСТАХ РУКОПИСИ ===")
    repeated_tris = [(tri, occ) for tri, occ in body_trigrams.items() if len(occ) >= 3]
    repeated_tris.sort(key=lambda x: len(x[1]), reverse=True)
    print(f"Найдено триграмм адресов, встречающихся >=3 раз: {len(repeated_tris)}")
    for tri, occ in repeated_tris[:12]:
        distinct_raw = len({x[2] for x in occ})
        sample = "; ".join(f"{fol}[{loc}]='{rw}'" for fol, loc, rw in occ[:3])
        print(f"  {tri[0]} -> {tri[1]} -> {tri[2]} (всего {len(occ)}, уник. EVA: {distinct_raw}): {sample}")

    report = "\n".join(
        [
            "### Энтропия и инварианты кодека",
            "",
            "| Уровень | Уникальных единиц | Энтропия $H_1$ (бит) |",
            "| :--- | ---: | ---: |",
            f"| Слова EVA | {len(raw_words_cnt):,} | {entropy(raw_words_cnt):.4f} |",
            f"| Адреса (из 1 728) | {len(addr_1728_cnt):,} | {entropy(addr_1728_cnt):.4f} |",
            f"| Узлы розеток (из 216) | {len(node_216_cnt):,} | {entropy(node_216_cnt):.4f} |",
            "",
            "### Аудит подписей и повторяющихся последовательностей",
            "",
            "| Показатель | Значение |",
            "| :--- | ---: |",
            f"| Одиночных подписей (`@Lz`, `@Ln`, `@Lf`) | {len(marginal_labels):,} |",
            f"| Токенов в подписях | {tot_lbl_tokens:,} |",
            f"| Уникальных адресов в подписях | {len(label_addrs):,} |",
            f"| Пересечений с топ-20 частых адресов | {overlap_with_top20:,} ({overlap_with_top20 / max(1, tot_lbl_tokens) * 100:.1f}%) |",
            f"| Повторяющихся триграмм адресов (не менее 3 раз) | {len(repeated_tris):,} |",
        ]
    )
    publish_report("BOOK_INVARIANTS", report, "BOOK_CIPHER_INVARIANTS.md")


if __name__ == "__main__":
    main()
