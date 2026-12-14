import json
from collections import Counter, defaultdict
from pathlib import Path

CORPUS_JSONL = Path("docs/voynich_decoded_corpus.jsonl")
LEXICON_JSON = Path("docs/voynich_nomenclator_lexicon.json")
OUT_MD = Path("docs/SECTOR_R2_VESSELS_SUBSTRATES.md")

# Реальный инвентарь посуды и носителей из 98 глав Alchemical Herbal (Marco Ponzi)
PONZI_VESSELS_SUBSTRATES = {
    "VEHICULUM / LIQUIDUM": [
        ("vinum vermegium / album", "Красное или белое вино — главный экстрагент и носитель в Понци"),
        ("aqua pluvialis / fontana / rosacea", "Дождевая, родниковая или розовая вода"),
        ("acetum forte", "Крепкий уксус для растираний и примочек"),
        ("oleum commune / olivarum", "Оливковое масло для мазей и бальзамов"),
        ("mel despumatum", "Очищенный мёд (электуарии и пластыри)"),
        ("lac caprinum / mulieris", "Козье или женское молоко (глазные и мягкие составы)"),
        ("urina pueri / lixivium", "Щёлок или моча для алхимических промывок"),
    ],
    "VEHICULUM / PINGUEDO_CERA": [
        ("cera alba / virginea", "Белый воск — основа мазей в Понци"),
        ("trementina et resina pini", "Терпентин и сосновая смола (мази на раны)"),
        ("axungia porcina / sevum", "Свиное сало или жир для мазей"),
        ("butyrum recens", "Свежее коровье масло"),
        ("farina hordei / tritici", "Ячменная или пшеничная мука для припарок (emplastra)"),
    ],
    "VAS / INSTRUMENTUM": [
        ("vas vitreum bene obturatum", "Стеклянный герметично закрытый сосуд"),
        ("alembicus / cucurbita", "Перегонный куб / аламбик для дистилляции"),
        ("olla rudis / terrea", "Неглазурованный глиняный горшок для варки"),
        ("mortarium et pistillum", "Ступка и пестик для измельчения"),
        ("pannus lineus subtilissimus", "Тонкая льняная ткань для процеживания"),
        ("patella / sartago ferrea", "Железная сковорода или чаша для выпаривания"),
    ],
}

def main():
    lex = json.loads(LEXICON_JSON.read_text(encoding="utf-8")) if LEXICON_JSON.exists() else {}

    stats = defaultdict(lambda: {
        "count": 0,
        "forms": Counter(),
        "left_r1": Counter(),
        "right_r1": Counter(),
        "existing_gloss": "",
    })

    for addr, entry in lex.items():
        if addr.startswith("2.") and isinstance(entry, dict):
            st = stats[addr]
            st["existing_gloss"] = entry.get("gloss_tag", "")
            for item in entry.get("eva_forms", []):
                st["forms"][item["form"]] += item["count"]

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
                    if not addr.startswith("2."):
                        continue
                    st = stats[addr]
                    st["count"] += 1
                    eva = tok.get("eva", "")
                    if eva:
                        st["forms"][eva] += 1
                    if idx > 0:
                        l_sec = int(str(tokens[idx - 1]["addr"]).split(".")[0])
                        st["left_r1"][l_sec] += 1
                    if idx + 1 < n:
                        r_sec = int(str(tokens[idx + 1]["addr"]).split(".")[0])
                        st["right_r1"][r_sec] += 1

    for addr, st in stats.items():
        if st["count"] == 0 and addr in lex:
            st["count"] = lex[addr].get("total_occurrences", 1)

    ranked = sorted(stats.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
    subtype_cursor = Counter()
    phrase_homophone_count = Counter()
    meaning_summary = defaultdict(lambda: {"nodes": [], "total_tokens": 0, "subtype": "", "ref": ""})
    assignments = {}

    for addr, st in ranked:
        c = max(1, st["count"])

        # Позиционная классификация внутри R1 = 2:
        # 1. Перед/после глаголов варки/дистилляции (R1=3) с привязкой к мерам (R1=4) -> VAS / INSTRUMENTUM
        # 2. В паре с наружными патологиями (R1=6) -> VEHICULUM / PINGUEDO_CERA
        # 3. Основной жидкий экстрагент рядом с травами (R1=7) -> VEHICULUM / LIQUIDUM
        if st["left_r1"][4] > 0 or (st["left_r1"][3] > st["right_r1"][7] and st["right_r1"][5] > 0):
            subtype = "VAS / INSTRUMENTUM"
        elif st["right_r1"][6] > st["right_r1"][7] and st["right_r1"][6] > 0:
            subtype = "VEHICULUM / PINGUEDO_CERA"
        else:
            subtype = "VEHICULUM / LIQUIDUM"

        pool = PONZI_VESSELS_SUBSTRATES[subtype]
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
            "left_top": st["left_r1"].most_common(2),
            "right_top": st["right_r1"].most_common(2),
        }

        ms = meaning_summary[phrase]
        ms["nodes"].append(f"{addr} ({c})")
        ms["total_tokens"] += c
        ms["subtype"] = subtype
        ms["ref"] = ref

    updated = 0
    for addr, info in assignments.items():
        if addr in lex and isinstance(lex[addr], dict):
            lex[addr]["r2_subtype"] = info["subtype"]
            lex[addr]["r2_hypothesis_latin"] = info["base_phrase"]
            lex[addr]["r2_role"] = info["role"]
            lex[addr]["r2_status"] = "core_hypothesis" if info["is_core"] else "homophone_variant"
            updated += 1
    if LEXICON_JSON.exists():
        LEXICON_JSON.write_text(json.dumps(lex, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Обновлено статей R1=2 в словаре: {updated} (базовых смыслов: {len(meaning_summary)})")

    lines_out = [
        "# Сектор R1 = 2: семантическая свёртка (сосуды, аппаратура и субстраты)",
        "",
        f"Активных ячеек в секторе `R1 = 2`: **{len(assignments)}** (свёрнуты в **{len(meaning_summary)}** базовых смысловых типов посуды и носителей из *Alchemical Herbal* Марко Понци).",
        "",
        "## 1. Сводная таблица базовых смыслов сектора `R1 = 2`",
        "",
        "| Подкласс | Базовый сосуд / носитель | Узлов-омофонов | Токенов | Роль в рецептуре *Alchemical Herbal* | Узлы вольвеллы (частота) |",
        "| :--- | :--- | :---: | :---: | :--- | :--- |",
    ]

    for phrase, ms in sorted(meaning_summary.items(), key=lambda kv: -kv[1]["total_tokens"]):
        nodes_preview = ", ".join(ms["nodes"][:8]) + (f" ... (+{len(ms['nodes']) - 8})" if len(ms["nodes"]) > 8 else "")
        lines_out.append(
            f"| `{ms['subtype']}` | **{phrase}** | {len(ms['nodes'])} | {ms['total_tokens']} | "
            f"{ms['ref']} | {nodes_preview} |"
        )

    lines_out.extend([
        "",
        "## 2. Реестр ячеек сектора `R1 = 2`",
        "",
        "| Узел | Топ-форма | Частота | Статус | Подкласс | Латинское значение / омофон | Левые R1 | Правые R1 |",
        "| :--- | :--- | :---: | :---: | :--- | :--- | :--- | :--- |",
    ])

    for addr, info in assignments.items():
        l_str = ", ".join(f"R{k}:{v}" for k, v in info["left_top"]) or "—"
        r_str = ", ".join(f"R{k}:{v}" for k, v in info["right_top"]) or "—"
        lines_out.append(
            f"| `{addr}` | `{info['top_form']}` | {info['count']} | `{info['role']}` | "
            f"`{info['subtype']}` | *{info['display_gloss']}* | {l_str} | {r_str} |"
        )

    OUT_MD.write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print(f"Сохранена свёрнутая таблица сектора R1=2: {OUT_MD}")

if __name__ == "__main__":
    main()
