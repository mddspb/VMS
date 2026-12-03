import json
import re
from collections import Counter
from pathlib import Path

def profile_valva_nodes():
    decoded_path = Path("decoded_manuscript.txt")
    if not decoded_path.exists():
        print("Файл decoded_manuscript.txt не найден. Сначала запустите RosetteVolvelleCodec.py.")
        return

    token_re = re.compile(r"([a-z]+)\((VALVA_\d{3})(?:\[M\d+\])?:[^)]+\)")

    node_total = Counter()
    node_line_start = Counter()
    node_line_end = Counter()
    node_words = {}
    node_transitions = Counter()

    with decoded_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("==="):
                continue
            matches = token_re.findall(line)
            if not matches:
                continue

            for i, (word, valva) in enumerate(matches):
                node_total[valva] += 1
                if i == 0:
                    node_line_start[valva] += 1
                if i == len(matches) - 1:
                    node_line_end[valva] += 1

                if valva not in node_words:
                    node_words[valva] = Counter()
                node_words[valva][word] += 1

                if i + 1 < len(matches):
                    next_valva = matches[i + 1][1]
                    node_transitions[(valva, next_valva)] += 1

    print(f"Всего активных узлов VALVA в корпусе: {len(node_total)} из 216")
    print(f"Всего декодированных вхождений узлов: {sum(node_total.values())}\n")

    print("=== ТОП-25 САМЫХ ЧАСТЫХ УЗЛОВ (КЛЮЧЕВЫЕ БИГРАММЫ ОТКРЫТОГО ТЕКСТА) ===")
    print(f"{'Узел':10s} | {'Всего':6s} | {'Нач.%':6s} | {'Кон.%':6s} | {'Топ-3 формы в рукописи'}")
    print("-" * 78)
    for valva, cnt in node_total.most_common(25):
        st_pct = 100.0 * node_line_start[valva] / cnt
        en_pct = 100.0 * node_line_end[valva] / cnt
        top_w = ", ".join(f"{w}({c})" for w, c in node_words[valva].most_common(3))
        print(f"  {valva:8s} | {cnt:6d} | {st_pct:5.1f}% | {en_pct:5.1f}% | {top_w}")

    print("\n=== ТОП-15 УЗЛОВ С МАКСИМАЛЬНОЙ ДОЛЕЙ В КОНЦЕ СТРОК (ФИНАЛЬНЫЕ БИГРАММЫ) ===")
    end_candidates = [
        (valva, cnt, 100.0 * node_line_end[valva] / cnt)
        for valva, cnt in node_total.items()
        if cnt >= 50
    ]
    for valva, cnt, en_pct in sorted(end_candidates, key=lambda x: x[2], reverse=True)[:15]:
        top_w = ", ".join(w for w, _ in node_words[valva].most_common(3))
        print(f"  {valva:8s} | {cnt:5d}x | Концов строки: {en_pct:5.1f}% | Слова: {top_w}")

    print("\n=== ТОП-15 САМЫХ ЧАСТЫХ ПАР УЗЛОВ ПОДРЯД (4-ГРАММЫ ОТКРЫТОГО ТЕКСТА) ===")
    for (v1, v2), cnt in node_transitions.most_common(15):
        w1 = node_words[v1].most_common(1)[0][0]
        w2 = node_words[v2].most_common(1)[0][0]
        print(f"  {v1} -> {v2} : {cnt:4d}x  (пример: '{w1} {w2}')")

    # Сохраняем профиль для следующего шага (частотного сопоставления с латинскими/итальянскими биграммами)
    out = {
        "nodes": {
            v: {
                "total": node_total[v],
                "start_pct": round(100.0 * node_line_start[v] / node_total[v], 2),
                "end_pct": round(100.0 * node_line_end[v] / node_total[v], 2),
                "top_words": dict(node_words[v].most_common(5)),
            }
            for v, _ in node_total.most_common()
        },
        "top_transitions": [
            {"from": v1, "to": v2, "count": cnt}
            for (v1, v2), cnt in node_transitions.most_common(100)
        ],
    }
    Path("docs/valva_bigram_profile.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )

if __name__ == "__main__":
    profile_valva_nodes()
