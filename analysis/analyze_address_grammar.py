import re
import sys
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec
from analysis.reporting import DOCS_DIR, publish_report

def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    addr_total = Counter()
    addr_pos = defaultdict(Counter)  # START, MID, END, SOLO_LABEL, BODY
    bigrams = Counter()
    out_neighbors = defaultdict(Counter)
    in_neighbors = defaultdict(Counter)
    zone_13_contexts = []

    with c_path.open("r", encoding="utf-8", errors="ignore") as f:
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
                    addr = ".".join(str(int(part) + 1) for part in d["code"].split("."))
                    seq.append((w, addr))

            if not seq:
                continue

            is_label = any(tag in locus for tag in ("Lz", "Ln", "Lf"))
            n = len(seq)

            for i, (w, addr) in enumerate(seq):
                addr_total[addr] += 1
                if is_label and n <= 2:
                    addr_pos[addr]["SOLO_LABEL"] += 1
                else:
                    addr_pos[addr]["BODY"] += 1
                    if i == 0:
                        addr_pos[addr]["START"] += 1
                    elif i == n - 1:
                        addr_pos[addr]["END"] += 1
                    else:
                        addr_pos[addr]["MID"] += 1

                if i < n - 1:
                    nxt = seq[i + 1][1]
                    bigrams[(addr, nxt)] += 1
                    out_neighbors[addr][nxt] += 1
                    in_neighbors[nxt][addr] += 1

                # Фиксируем появление зоны 1.3.x.y в основном тексте (не в подписях)
                if addr.startswith("1.3.") and not is_label and len(zone_13_contexts) < 15:
                    ctx = " ".join(f"{x[1]}({x[0]})" for x in seq[max(0, i-1):min(n, i+3)])
                    zone_13_contexts.append(f"{folio}[{locus}]: {ctx}")

    # Вычисляем структурные метрики и классифицируем роли без придумывания слов
    top100 = [a for a, _ in addr_total.most_common(100)]
    roles = defaultdict(list)
    graph_nodes = {}

    for addr in top100:
        tot = addr_total[addr]
        p_start = addr_pos[addr]["START"] / tot
        p_end = addr_pos[addr]["END"] / tot
        p_label = addr_pos[addr]["SOLO_LABEL"] / tot
        self_loop = out_neighbors[addr][addr] / tot

        # Взвешенная доля переходов к другим Top-100 узлам (оценка синтаксической "служебности")
        out_tot = sum(out_neighbors[addr].values()) or 1
        in_tot = sum(in_neighbors[addr].values()) or 1
        out_ent = -sum((c / out_tot) * math.log2(c / out_tot) for c in out_neighbors[addr].values())
        in_ent = -sum((c / in_tot) * math.log2(c / in_tot) for c in in_neighbors[addr].values())

        if p_label >= 0.25:
            role = "ONOMASTIC_OR_LIST (подписи/перечисления)"
        elif p_start >= 0.28 and p_end < 0.08:
            role = "INITIATOR_PREP_CONJ (открыватель фразы / предлог)"
        elif p_end >= 0.22 and p_start < 0.12:
            role = "TERMINATOR_VERB_END (замыкатель / глагол-финаль)"
        elif out_ent > 6.2 and in_ent > 6.2 and p_label < 0.05:
            role = "CORE_FUNCTIONAL (ядерное служебное / связка)"
        else:
            role = "CONTENT_NOMINAL (знаменательное / именное ядро)"

        roles[role].append((addr, tot, p_start, p_end, p_label, out_ent, in_ent, self_loop))
        graph_nodes[addr] = {
            "count": tot,
            "role": role.split()[0],
            "p_start": round(p_start, 3),
            "p_end": round(p_end, 3),
            "p_label": round(p_label, 3),
            "out_entropy": round(out_ent, 3),
            "in_entropy": round(in_ent, 3),
            "top_next": dict(out_neighbors[addr].most_common(5))
        }

    print("=== 1. СТРУКТУРНАЯ КЛАССИФИКАЦИЯ TOP-100 АДРЕСОВ (БЕЗ СПЕКУЛЯЦИЙ) ===")
    for role, items in roles.items():
        print(f"\n[{role}] — {len(items)} узлов:")
        for addr, tot, ps, pe, pl, oe, ie, sl in items[:8]:
            print(f"  {addr:8s} (n={tot:3d}) | start={ps:.2f}, end={pe:.2f}, lbl={pl:.2f} | H_out={oe:.2f}, H_in={ie:.2f}")

    # Проверка асимметрии переходов (доказательство реального синтаксиса против случайного генератора)
    asym_pairs = 0
    checked_pairs = 0
    for (a, b), c_ab in bigrams.items():
        if c_ab >= 5:
            checked_pairs += 1
            c_ba = bigrams.get((b, a), 0)
            if max(c_ab, c_ba) / max(1, min(c_ab, c_ba)) >= 3.0:
                asym_pairs += 1

    print("\n=== 2. МЕТРИКА РЕАЛЬНОСТИ СИНТАКСИЧЕСКОГО ГРАФА ===")
    print(f"Устойчивых биграмм адресов (n >= 5): {checked_pairs}")
    print(f"Из них строго направленных (асимметрия >= 3:1): {asym_pairs} ({asym_pairs / max(1, checked_pairs) * 100:.1f}%)")

    # Анализ зоны 1.3.x.y во всей рукописи
    z13_counts = Counter({a: c for a, c in addr_total.items() if a.startswith("1.3.")})
    z13_body = sum(addr_pos[a]["BODY"] for a in z13_counts)
    z13_lbl = sum(addr_pos[a]["SOLO_LABEL"] for a in z13_counts)
    print("\n=== 3. АУДИТ ЗОНЫ 1.3.x.y КНИГИ-КЛЮЧА ===")
    print(f"Уникальных адресов в зоне 1.3.*: {len(z13_counts)} | Всего вхождений: {sum(z13_counts.values())}")
    print(f"Распределение: в основном тексте (BODY) = {z13_body}, в подписях (SOLO_LABEL) = {z13_lbl}")
    print("Топ-10 адресов зоны 1.3.*:")
    for a, c in z13_counts.most_common(10):
        print(f"  {a:8s}: всего {c:3d} (BODY={addr_pos[a]['BODY']}, LABEL={addr_pos[a]['SOLO_LABEL']})")
    print("Примеры появления 1.3.* внутри строк основного текста:")
    for ctx in zone_13_contexts[:8]:
        print(f"  {ctx}")

    DOCS_DIR.mkdir(exist_ok=True)
    export = {
        "directed_asymmetry_ratio": round(asym_pairs / max(1, checked_pairs), 4),
        "total_directed_bigrams": checked_pairs,
        "nodes_top100": graph_nodes
    }
    (DOCS_DIR / "address_syntax_graph.json").write_text(
        json.dumps(export, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\nГраф синтаксических ролей сохранён в docs/address_syntax_graph.json!")

    role_rows = []
    for role, items in sorted(roles.items()):
        examples = ", ".join(item[0] for item in items[:3])
        role_rows.append(
            f"| {role.split(' (', 1)[0]} | {len(items)} | "
            f"{sum(item[1] for item in items):,} | {examples} |"
        )
    report = "\n".join(
        [
            "### Статистика синтаксических ролей адресов",
            "",
            "Адреса показаны в 1-индексации (`R1.R2.R3.R4`), как в номенклаторе проекта.",
            "",
            "| Роль | Узлов в Top-100 | Вхождений | Примеры адресов |",
            "| :--- | ---: | ---: | :--- |",
            *role_rows,
            "",
            "### Направленность биграмм и зона `1.3.*`",
            "",
            "| Показатель | Значение |",
            "| :--- | ---: |",
            f"| Устойчивых биграмм адресов (`n ≥ 5`) | {checked_pairs:,} |",
            f"| Строго направленных (`≥ 3:1`) | {asym_pairs:,} ({asym_pairs / max(1, checked_pairs) * 100:.1f}%) |",
            f"| Уникальных адресов в зоне `1.3.*` | {len(z13_counts):,} |",
            f"| Всего вхождений в зоне `1.3.*` | {sum(z13_counts.values()):,} |",
            f"| В основном тексте (`BODY`) | {z13_body:,} |",
            f"| В подписях (`SOLO_LABEL`) | {z13_lbl:,} |",
        ]
    )
    publish_report("ADDRESS_GRAMMAR", report, "ADDRESS_GRAMMAR_ANALYSIS.md")


if __name__ == "__main__":
    main()
