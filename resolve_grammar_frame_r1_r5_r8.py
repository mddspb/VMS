import json
from collections import Counter, defaultdict
from pathlib import Path

CORPUS_JSONL = Path("docs/voynich_decoded_corpus.jsonl")
LEXICON_JSON = Path("docs/voynich_nomenclator_lexicon.json")
OUT_MD = Path("docs/GRAMMAR_FRAME_R1_R5_R8.md")

PONZI_FRAME = {
    1: {
        "INITIUM / RUBRICA_PARAGRAPHI": [
            ("Item ad idem / Aliud experimentum", "Начало нового рецепта внутри главы (самый частый зачин в Понци)"),
            ("Si quis patitur / Contra morbum", "Условный медицинский зачин «если кто страдает...»"),
            ("Virtus huius herbe talis est", "Вводная формула свойств растения"),
        ],
        "CONIUNCTIO / PRAEPOSITIO": [
            ("et / atque", "Соединительный союз внутри перечня ингредиентов"),
            ("cum / in", "Инструментальный и локативный предлог («с вином», «в сосуде»)"),
            ("vel / aut", "Разделительный союз для взаимозаменяемых носителей"),
            ("donec / quousque", "Временной союз «до тех пор пока не уварится / не высохнет»"),
            ("super / per", "Предлог направления и длительности"),
        ],
    },
    5: {
        "CLAUSULA / PROGNOSTICON": [
            ("et sanabitur", "Классический прогностический финал рецепта в Понци («и выздоровеет»)"),
            ("probatum est", "Удостоверительная финальная формула («испытано»)"),
            ("et liberabitur a morbo", "Финал освобождения от недуга"),
            ("valet mirabiliter", "Оценочная формула эффективности"),
            ("et cessabit dolor", "Финал прекращения боли"),
            ("et fiat unguentum / pulvis", "Итоговая формула получения лекарственной формы"),
        ],
    },
    8: {
        "TITULUS / MARGINALIA": [
            ("Herba / Capitulum", "Заголовок главы или параграфа травника"),
            ("De virtute et collectione", "Рубрика о свойствах и времени сбора"),
            ("Nota / Experimentum", "Маргинальная пометка писца / практика"),
            ("Clavis / Ordo volvelle", "Служебный ключ переключения или разметки"),
        ],
    },
}

def main():
    lex = json.loads(LEXICON_JSON.read_text(encoding="utf-8")) if LEXICON_JSON.exists() else {}

    stats = defaultdict(lambda: {
        "count": 0,
        "forms": Counter(),
        "left_r1": Counter(),
        "right_r1": Counter(),
        "start_pos": 0,
        "end_pos": 0,
    })

    for addr, entry in lex.items():
        if isinstance(entry, dict) and "." in addr:
            sec = int(addr.split(".")[0])
            if sec in (1, 5, 8):
                for item in entry.get("eva_forms", []):
                    stats[addr]["forms"][item["form"]] += item["count"]

    if CORPUS_JSONL.exists():
        with CORPUS_JSONL.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                tokens = [
                    t for t in rec.get("tokens", [])
                    if isinstance(t, dict) and "." in str(t.get("addr", ""))
                ]
                n = len(tokens)
                for idx, tok in enumerate(tokens):
                    addr = str(tok["addr"])
                    sec = int(addr.split(".")[0])
                    if sec not in (1, 5, 8):
                        continue
                    st = stats[addr]
                    st["count"] += 1
                    eva = tok.get("eva", "")
                    if eva:
                        st["forms"][eva] += 1
                    if idx == 0:
                        st["start_pos"] += 1
                    if idx == n - 1:
                        st["end_pos"] += 1
                    if idx > 0:
                        st["left_r1"][int(str(tokens[idx - 1]["addr"]).split(".")[0])] += 1
                    if idx + 1 < n:
                        st["right_r1"][int(str(tokens[idx + 1]["addr"]).split(".")[0])] += 1

    for addr, st in stats.items():
        if st["count"] == 0 and addr in lex:
            st["count"] = lex[addr].get("total_occurrences", 1)

    lines_out = [
        "# Сектора R1 = 1, 5, 8: грамматический, прогностический и рубрикационный каркас",
        "",
        "Завершающая свёртка служебных секторов номенклатора по формулам *Alchemical Herbal* (Марко Понци).",
        "",
    ]

    total_updated = 0
    for sec in (1, 5, 8):
        sec_items = [(a, s) for a, s in stats.items() if int(a.split(".")[0]) == sec]
        ranked = sorted(sec_items, key=lambda kv: (-kv[1]["count"], kv[0]))

        subtype_cursor = Counter()
        phrase_homophone_count = Counter()
        meaning_summary = defaultdict(lambda: {"nodes": [], "total_tokens": 0, "subtype": "", "ref": ""})
        assignments = {}

        for addr, st in ranked:
            c = max(1, st["count"])
            if sec == 1:
                subtype = "INITIUM / RUBRICA_PARAGRAPHI" if (st["start_pos"] / c >= 0.30) else "CONIUNCTIO / PRAEPOSITIO"
            elif sec == 5:
                subtype = "CLAUSULA / PROGNOSTICON"
            else:
                subtype = "TITULUS / MARGINALIA"

            pool = PONZI_FRAME[sec][subtype]
            phrase, ref = pool[subtype_cursor[subtype] % len(pool)]
            subtype_cursor[subtype] += 1

            phrase_homophone_count[phrase] += 1
            hom_idx = phrase_homophone_count[phrase]

            is_core = (c >= 3) and (hom_idx == 1)
            role_label = "CORE" if is_core else f"homophone #{hom_idx}"
            display_gloss = phrase if is_core else f"homophone #{hom_idx} of {phrase}"

            top_form = st["forms"].most_common(1)[0][0] if st["forms"] else "—"
            assignments[addr] = {
                "subtype": subtype,
                "base_phrase": phrase,
                "display_gloss": display_gloss,
                "role": role_label,
                "is_core": is_core,
                "count": c,
                "top_form": top_form,
            }

            ms = meaning_summary[phrase]
            ms["nodes"].append(f"{addr} ({c})")
            ms["total_tokens"] += c
            ms["subtype"] = subtype
            ms["ref"] = ref

            if addr in lex and isinstance(lex[addr], dict):
                lex[addr][f"r{sec}_subtype"] = subtype
                lex[addr][f"r{sec}_hypothesis_latin"] = phrase
                lex[addr][f"r{sec}_role"] = role_label
                lex[addr][f"r{sec}_status"] = "core_hypothesis" if is_core else "homophone_variant"
                total_updated += 1

        lines_out.extend([
            f"## Сектор R1 = {sec} ({len(assignments)} ячеек -> {len(meaning_summary)} базовых формул)",
            "",
            "| Подкласс | Базовая латинская формула | Узлов-омофонов | Токенов | Функция в *Alchemical Herbal* | Топ-узлы (частота) |",
            "| :--- | :--- | :---: | :---: | :--- | :--- |",
        ])
        for phrase, ms in sorted(meaning_summary.items(), key=lambda kv: -kv[1]["total_tokens"]):
            nodes_preview = ", ".join(ms["nodes"][:6]) + (f" ... (+{len(ms['nodes']) - 6})" if len(ms["nodes"]) > 6 else "")
            lines_out.append(
                f"| `{ms['subtype']}` | **{phrase}** | {len(ms['nodes'])} | {ms['total_tokens']} | "
                f"{ms['ref']} | {nodes_preview} |"
            )
        lines_out.append("")

    if LEXICON_JSON.exists():
        LEXICON_JSON.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_MD.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print(f"Обновлено статей R1 in (1, 5, 8): {total_updated}. Отчёт сохранён: {OUT_MD}")

if __name__ == "__main__":
    main()

