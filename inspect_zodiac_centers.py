import re
from pathlib import Path

def inspect_zodiac_centers():
    decoded_path = Path("decoded_manuscript.txt")
    if not decoded_path.exists():
        print("Не найден decoded_manuscript.txt")
        return

    line_re = re.compile(r"^\[(f\d+[rv]\d*)\.([^\]]+)\]\s+(.*)$")
    token_re = re.compile(r"([a-z]+)\((VALVA_\d{3})(?:\[M\d+\])?:[^)]+\)")

    print("=== ВСЕ НЕ-НИМФОВЫЕ ПОДПИСИ НА ЛИСТАХ ЗОДИАКА (f70v - f73v) ===")
    print("Ищем центральные медальоны (названия знаков и месяцев) и считаем число узлов:\n")

    with decoded_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_re.match(line.strip())
            if not m:
                continue
            folio, locus, content = m.groups()
            f_num = int(re.search(r"\d+", folio).group())
            if 70 <= f_num <= 73:
                # Исключаем 30 радиальных подписей нимф (.Lz), оставляем центральные круги (.Cc, .Lb, .Lt, .Ln, .Lp, .P)
                if "Lz" in locus:
                    continue
                tokens = token_re.findall(content)
                if not tokens:
                    continue
                seq = " ".join(f"{w}[B{int(v.split('_')[1])%27:02d}]" for w, v in tokens)
                print(f"  {folio:6s} | {locus:10s} | ({len(tokens):2d} узлов) | {seq}")

if __name__ == "__main__":
    inspect_zodiac_centers()

