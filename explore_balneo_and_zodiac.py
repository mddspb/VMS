import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ZODIAC_SIGNS = {
    "f70v2": "Aries (Овен — Голова/Лицо)",
    "f70v1": "Pisces (Рыбы — Стопы)",
    "f71r": "Taurus (Телец — Шея/Горло)",
    "f71v": "Gemini (Близнецы — Плечи/Руки)",
    "f72r1": "Cancer (Рак — Грудь/Лёгкие)",
    "f72r2": "Leo (Лев — Сердце/Спина)",
    "f72r3": "Virgo (Дева — Живот/Кишечник)",
    "f72v3": "Libra (Весы — Поясница/Почки)",
    "f72v2": "Scorpio (Скорпион — Пах/Мочевой пузырь)",
    "f72v1": "Sagittarius (Стрелец — Бёдра)",
    "f73r": "Capricorn (Козерог — Колени)",
    "f73v": "Aquarius (Водолей — Голени)",
}

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    jsonl_path = out_dir / "voynich_decoded_corpus.jsonl"

    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    balneo_preview = []
    zodiac_preview = []
    zodiac_by_sign = defaultdict(Counter)

    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            fol = rec["folio"]
            if fol == "f75r":
                balneo_preview.append(rec)
            if fol == "f70v2":
                zodiac_preview.append(rec)
            if fol in ZODIAC_SIGNS:
                for t in rec["tokens"]:
                    zodiac_by_sign[t["addr"]][fol] += 1

    # 1. Специфичные узлы Бальнеологии (f75r-f84v)
    balneo_specific = []
    for addr, e in lexicon.items():
        tot = e["total_occurrences"]
        b_cnt = e.get("section_distribution", {}).get("balneo", 0)
        if b_cnt >= 6 and (b_cnt / max(1, tot)) >= 0.35:
            balneo_specific.append((b_cnt / tot, b_cnt, tot, addr, e))

    balneo_specific.sort(key=lambda x: (-x[1], -x[0]))
    print("=== ТОП-25 УЗЛОВ НОМЕНКЛАТОРА, СПЕЦИФИЧНЫХ ДЛЯ БАЛЬНЕОЛОГИИ (f75r–f84v) ===")
    for ratio, b_cnt, tot, addr, e in balneo_specific[:25]:
        top_w = e["eva_forms"][0]["form"] if e["eva_forms"] else "?"
        print(f"  {addr:7s} ({top_w:8s}) | Бан:{b_cnt:2d}/{tot:3d} ({ratio*100:4.0f}%) | {e['gloss_tag']:18s} | {e['description'][:55]}")

    # 2. Специфичные узлы Зодиака / Гороскопа (f67r-f73v)
    zodiac_specific = []
    for addr, e in lexicon.items():
        tot = e["total_occurrences"]
        z_cnt = e.get("section_distribution", {}).get("zodiac", 0) or e.get("section_distribution", {}).get("astro_zodiac", 0)
        if z_cnt >= 5 and (z_cnt / max(1, tot)) >= 0.25:
            zodiac_specific.append((z_cnt / tot, z_cnt, tot, addr, e))

    zodiac_specific.sort(key=lambda x: (-x[1], -x[0]))
    print("\n=== ТОП-25 УЗЛОВ НОМЕНКЛАТОРА, СПЕЦИФИЧНЫХ ДЛЯ ЗОДИАКА И АСТРОНОМИИ (f67r–f73v) ===")
    for ratio, z_cnt, tot, addr, e in zodiac_specific[:25]:
        top_w = e["eva_forms"][0]["form"] if e["eva_forms"] else "?"
        signs = [f"{fol}({c})" for fol, c in zodiac_by_sign[addr].most_common(3)]
        sign_str = ", ".join(signs) if signs else "астро-диаграммы f67–f70"
        print(f"  {addr:7s} ({top_w:8s}) | Зод:{z_cnt:2d}/{tot:3d} ({ratio*100:4.0f}%) | {e['gloss_tag']:15s} | Знаки: {sign_str}")

    # 3. Первое контрольное чтение листа Бальнеологии [f75r] (первые 8 строк)
    print("\n================ КОНТРОЛЬНОЕ ЧТЕНИЕ БАЛЬНЕОЛОГИИ [f75r] (ПЕРВЫЕ 8 СТРОК) ================")
    for rec in balneo_preview[:8]:
        fl = " [НАЧАЛО АБЗАЦА]" if rec["is_paragraph_start"] else ""
        if rec["has_end_of_thought"]:
            fl += " [КОНЕЦ <$>]"
        print(f"\nСтрока {rec['locus']}{fl}:")
        print("  " + "  ->  ".join(f"{t['eva']} [{t['addr']} | {t['gloss']}]" for t in rec["tokens"]))

    # 4. Первое контрольное чтение Гороскопа [f70v2 — Овен / Aries] (первые 8 строк)
    print(f"\n================ КОНТРОЛЬНОЕ ЧТЕНИЕ ГОРОСКОПА [f70v2 — {ZODIAC_SIGNS['f70v2']}] ================")
    for rec in zodiac_preview[:8]:
        print(f"\nЛокус {rec['locus']}:")
        print("  " + "  ->  ".join(f"{t['eva']} [{t['addr']} | {t['gloss']}]" for t in rec["tokens"]))

if __name__ == "__main__":
    main()


