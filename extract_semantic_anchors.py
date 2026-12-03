import re
from collections import Counter, defaultdict
from pathlib import Path

def extract_clean_anchors():
    decoded_path = Path("decoded_manuscript.txt")
    if not decoded_path.exists():
        print("Не найден decoded_manuscript.txt")
        return

    line_re = re.compile(r"^\[(f\d+[rv]\d*)\.([^\]]+)\]\s+(.*)$")
    token_re = re.compile(r"([a-z]+)\((VALVA_\d{3})(?:\[M\d+\])?:[^)]+\)")

    # 1. Центральные медальоны Зодиака (f70v - f73v)
    print("=== 1. ЦЕНТРАЛЬНЫЕ МЕДАЛЬОНЫ И МАЛЫЕ МЕТКИ ЗОДИАКА (f70v-f73v) ===")
    with decoded_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_re.match(line.strip())
            if not m:
                continue
            folio, locus, content = m.groups()
            f_num = int(re.search(r"\d+", folio).group())
            if 70 <= f_num <= 73:
                tokens = token_re.findall(content)
                # Показываем короткие строки (центральные медальоны, названия месяцев/знаков, до 4 слов)
                if 1 <= len(tokens) <= 4:
                    seq = " ".join(f"{w}[B{int(v.split('_')[1])%27:02d}]" for w, v in tokens)
                    print(f"  {folio:6s} | {locus:10s} | {seq}")

    # 2. Самые частые устойчивые 2- и 3-узловые фразы (BASE_xx) по всей рукописи
    ngram2 = Counter()
    ngram3 = Counter()
    ngram_examples = defaultdict(Counter)

    with decoded_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_re.match(line.strip())
            if not m:
                continue
            _, _, content = m.groups()
            tokens = token_re.findall(content)
            b_seq = [int(v.split("_")[1]) % 27 for _, v in tokens]
            w_seq = [w for w, _ in tokens]

            for i in range(len(b_seq) - 1):
                pair = (b_seq[i], b_seq[i + 1])
                ngram2[pair] += 1
                ngram_examples[pair][f"{w_seq[i]} {w_seq[i+1]}"] += 1

            for i in range(len(b_seq) - 2):
                trip = (b_seq[i], b_seq[i + 1], b_seq[i + 2])
                ngram3[trip] += 1
                ngram_examples[trip][f"{w_seq[i]} {w_seq[i+1]} {w_seq[i+2]}"] += 1

    print("\n=== 2. ТОП-20 УСТОЙЧИВЫХ ПАР БАЗОВЫХ КЛАССОВ (4-ГРАММЫ ОТКРЫТОГО ТЕКСТА) ===")
    for pair, cnt in ngram2.most_common(20):
        ex = ngram_examples[pair].most_common(1)[0][0]
        print(f"  B{pair[0]:02d} -> B{pair[1]:02d} : {cnt:4d}x  (пример: '{ex}')")

    print("\n=== 3. ТОП-15 УСТОЙЧИВЫХ ТРОЕК БАЗОВЫХ КЛАССОВ (6-ГРАММЫ ОТКРЫТОГО ТЕКСТА) ===")
    for trip, cnt in ngram3.most_common(15):
        ex = ngram_examples[trip].most_common(1)[0][0]
        print(f"  B{trip[0]:02d} -> B{trip[1]:02d} -> B{trip[2]:02d} : {cnt:3d}x  (пример: '{ex}')")

if __name__ == "__main__":
    extract_clean_anchors()
