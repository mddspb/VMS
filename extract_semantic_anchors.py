import json
import re
from collections import Counter, defaultdict
from pathlib import Path

FOLIO_TO_ZODIAC = {
    "f70v2": "PISCES",
    "f70v1": "ARIES",
    "f71r": "ARIES",
    "f71v": "TAURUS",
    "f72r1": "TAURUS",
    "f72r2": "GEMINI",
    "f72r3": "CANCER",
    "f72v3": "LEO",
    "f72v2": "VIRGO",
    "f72v1": "LIBRA",
    "f73r": "SCORPIO",
    "f73v": "SAGITTARIUS",
}

def extract_and_save_anchors():
    decoded_path = Path("decoded_manuscript.txt")
    if not decoded_path.exists():
        print("Не найден decoded_manuscript.txt")
        return

    line_re = re.compile(r"^\[(f\d+[rv]\d*)\.([^\]]+)\]\s+(.*)$")
    token_re = re.compile(r"([a-z]+)\((VALVA_\d{3})(?:\[M\d+\])?:[^)]+\)")

    global_base_counts = Counter()
    zodiac_medallions = defaultdict(list)
    zodiac_clean_counts = defaultdict(Counter)

    ngram2 = Counter()
    ngram3 = Counter()
    ngram_examples = defaultdict(Counter)

    with decoded_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_re.match(line.strip())
            if not m:
                continue
            folio, locus, content = m.groups()
            tokens = token_re.findall(content)
            if not tokens:
                continue

            b_seq = [int(v.split("_")[1]) % 27 for _, v in tokens]
            w_seq = [w for w, _ in tokens]

            for b in b_seq:
                global_base_counts[b] += 1

            # 1. Изолируем короткие метки Зодиака (1..4 слова — центральные медальоны и заголовки знаков)
            sign = FOLIO_TO_ZODIAC.get(folio)
            if sign and 1 <= len(tokens) <= 4:
                zodiac_medallions[sign].append({
                    "folio": folio,
                    "locus": locus,
                    "words": w_seq,
                    "base_seq": [f"B{b:02d}" for b in b_seq],
                })
                for b in b_seq:
                    zodiac_clean_counts[sign][b] += 1

            # 2. Устойчивые пары и тройки классов по всей рукописи
            for i in range(len(b_seq) - 1):
                pair = (b_seq[i], b_seq[i + 1])
                ngram2[pair] += 1
                ngram_examples[pair][f"{w_seq[i]} {w_seq[i+1]}"] += 1

            for i in range(len(b_seq) - 2):
                trip = (b_seq[i], b_seq[i + 1], b_seq[i + 2])
                ngram3[trip] += 1
                ngram_examples[trip][f"{w_seq[i]} {w_seq[i+1]} {w_seq[i+2]}"] += 1

    total_global = sum(global_base_counts.values())

    print("=== 1. ЧИСТЫЕ МЕДАЛЬОНЫ И КОРОТКИЕ МЕТКИ ЗОДИАКА (1-4 СЛОВА) ===")
    zodiac_summary = {}
    for sign in ["PISCES", "ARIES", "TAURUS", "GEMINI", "CANCER", "LEO", "VIRGO", "LIBRA", "SCORPIO", "SAGITTARIUS"]:
        entries = zodiac_medallions[sign]
        s_counts = zodiac_clean_counts[sign]
        s_total = sum(s_counts.values())
        if s_total == 0:
            continue

        enriched = []
        for b, cnt in s_counts.items():
            lift = (cnt / s_total) / (global_base_counts[b] / total_global)
            if lift >= 1.5:
                enriched.append((lift, b, cnt))
        enriched.sort(reverse=True)

        sig_str = ", ".join(f"B{b:02d}(x{l:.1f}, {c}шт)" for l, b, c in enriched[:5])
        print(f"\n  {sign:12s} (слов: {s_total:2d}) | Пики: {sig_str if sig_str else 'нет'}")
        for item in entries[:6]:
            paired = " ".join(f"{w}[{b}]" for w, b in zip(item["words"], item["base_seq"]))
            print(f"    [{item['folio']}.{item['locus']}] {paired}")

        zodiac_summary[sign] = {
            "total_words": s_total,
            "enriched_bases": [
                {"base": f"B{b:02d}", "lift": round(l, 2), "count": c}
                for l, b, c in enriched
            ],
            "medallions": entries,
        }

    print("\n=== 2. ТОП-20 УСТОЙЧИВЫХ ПАР БАЗОВЫХ КЛАССОВ ПО ВСЕЙ РУКОПИСИ ===")
    top_pairs = []
    for pair, cnt in ngram2.most_common(20):
        ex = ngram_examples[pair].most_common(1)[0][0]
        print(f"  B{pair[0]:02d} -> B{pair[1]:02d} : {cnt:4d}x  (пример: '{ex}')")
        top_pairs.append({"pair": [f"B{pair[0]:02d}", f"B{pair[1]:02d}"], "count": cnt, "example": ex})

    print("\n=== 3. ТОП-15 УСТОЙЧИВЫХ ТРОЕК БАЗОВЫХ КЛАССОВ ПО ВСЕЙ РУКОПИСИ ===")
    top_triples = []
    for trip, cnt in ngram3.most_common(15):
        ex = ngram_examples[trip].most_common(1)[0][0]
        print(f"  B{trip[0]:02d} -> B{trip[1]:02d} -> B{trip[2]:02d} : {cnt:3d}x  (пример: '{ex}')")
        top_triples.append({
            "triple": [f"B{trip[0]:02d}", f"B{trip[1]:02d}", f"B{trip[2]:02d}"],
            "count": cnt,
            "example": ex,
        })

    out_path = Path("docs/semantic_anchors_base27.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_data = {
        "zodiac_clean_medallions": zodiac_summary,
        "top_base_pairs": top_pairs,
        "top_base_triples": top_triples,
    }
    out_path.write_text(json.dumps(out_data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nСохранено в {out_path}")

if __name__ == "__main__":
    extract_and_save_anchors()
