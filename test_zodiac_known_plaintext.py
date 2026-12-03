import re
from collections import Counter, defaultdict
from pathlib import Path

# Привязка листов Зодиака (IVTFF) к знакам Зодиака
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

def analyze_zodiac_signatures():
    decoded_path = Path("decoded_manuscript.txt")
    if not decoded_path.exists():
        print("Не найден decoded_manuscript.txt")
        return

    line_re = re.compile(r"^\[(f\d+[rv]\d*)\.([^\]]+)\]\s+(.*)$")
    token_re = re.compile(r"([a-z]+)\((VALVA_\d{3})(?:\[M\d+\])?:[^)]+\)")

    zodiac_base_counts = defaultdict(Counter)
    zodiac_words = defaultdict(list)
    global_base_counts = Counter()

    with decoded_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_re.match(line.strip())
            if not m:
                continue
            folio, locus, content = m.groups()
            sign = FOLIO_TO_ZODIAC.get(folio)
            tokens = token_re.findall(content)
            for word, valva in tokens:
                b27 = int(valva.split("_")[1]) % 27
                global_base_counts[b27] += 1
                if sign:
                    zodiac_base_counts[sign][b27] += 1
                    zodiac_words[sign].append((word, f"BASE_{b27:02d}"))

    total_global = sum(global_base_counts.values())

    print("=== УНИКАЛЬНЫЕ СИГНАТУРЫ БАЗОВЫХ КЛАССОВ (BASE_00..26) ПО ЗНАКАМ ЗОДИАКА ===")
    print("Показаны классы, чья частота в данном знаке Зодиака в 1.8+ раза выше средней по рукописи:\n")

    for sign in ["PISCES", "ARIES", "TAURUS", "GEMINI", "CANCER", "LEO", "VIRGO", "LIBRA", "SCORPIO", "SAGITTARIUS"]:
        s_counts = zodiac_base_counts[sign]
        s_total = sum(s_counts.values())
        if s_total == 0:
            continue

        enriched = []
        for b27, cnt in s_counts.items():
            if cnt < 3:
                continue
            local_rate = cnt / s_total
            global_rate = global_base_counts[b27] / total_global
            lift = local_rate / global_rate if global_rate > 0 else 0
            if lift >= 1.7:
                enriched.append((lift, b27, cnt))

        enriched.sort(reverse=True)
        sig_str = ", ".join(f"BASE_{b:02d}(x{l:.1f}, {c}шт)" for l, b, c in enriched[:5])
        sample_w = " ".join(f"{w}[{b}]" for w, b in zodiac_words[sign][:6])
        print(f"  {sign:12s} (слов: {s_total:3d}) | Сигнатура: {sig_str if sig_str else 'нет выраженных пиков'}")
        print(f"               Пример цепочки: {sample_w}\n")

if __name__ == "__main__":
    analyze_zodiac_signatures()
