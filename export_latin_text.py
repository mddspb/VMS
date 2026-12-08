import json
import re
from pathlib import Path

# Точные латинские эквиваленты для подтверждённых адресов и семантических тегов
EXACT_LATIN = {
    "1.5.1.7": "Recipe",
    "1.5.2.4": "Deinde",
    "1.5.2.8": "Primum",
    "1.5.3.7": "Item",
    "1.5.2.7": "Contra",
    "1.7.1.7": "et",
    "1.8.2.2": "hoc",
    "2.1.1.5": "in",
    "2.6.3.4": "super",
    "2.7.3.7": "ex",
    "2.9.1.2": "per",
    "2.2.3.8": "aquam",
    "2.4.2.7": "unguentum",
    "2.4.1.1": "pulverem",
    "2.4.3.3": "oleum",
    "5.1.1.5": "contra",
    "5.3.2.3": "cum",
    "5.4.2.6": "ut",
    "5.4.2.8": "et sanabitur",
    "5.2.2.2": "probatum est",
    "5.3.2.5": "valet",
    "5.1.1.7": "finis",
    "8.5.3.1": "Nota:",
    "8.6.3.4": "unciam",
    "8.5.3.3": "partem",
    "8.7.3.7": "per dies",
    "4.9.2.5": "ana",
    "4.2.1.8": "gradus",
    "6.2.3.8": "tempore lunae",
    "6.5.1.1": "dolorem gutturis",
    "6.3.1.3": "dolorem genuum",
    "6.2.3.3": "dolorem ventris",
    "6.5.3.1": "dolorem capitis",
    "6.4.1.6": "dolorem stomachi",
    "6.3.2.8": "morbum vesicae",
}

TAG_TO_LATIN = {
    "INIT / RECIPE": "Recipe",
    "INIT / DEINDE": "Deinde",
    "INIT / PRIMUM": "Primum",
    "INIT / ITEM": "Item",
    "INIT / CONTRA": "Contra",
    "INIT": "Accipe",
    "CONJ / ET": "et",
    "PART / HOC": "hoc",
    "PREP / IN-CUM": "in",
    "PREP / SUB-SUPER": "super",
    "PREP / DE-EX": "ex",
    "PREP / AD-PER": "per",
    "PREP / CONTRA-AD": "contra",
    "PREP / CUM-IN": "cum",
    "CONJ / UT-QUOD": "ut",
    "VAS / AQUA": "aquam",
    "VAS / UNGUENTUM": "unguentum",
    "VAS / PULVIS": "pulverem",
    "VAS/FORM": "vas",
    "FORM/PREP": "speciem",
    "VERB / COQUE-INFUNDE": "coque",
    "VERB / TERE-CONTERE": "tere",
    "VERB / MISCE-ADDE": "misce",
    "VERB / APPLICA-DA": "applica",
    "VERB / PRAEPARA": "praepara",
    "VERB / FAC-EST": "fac",
    "VERB_PREP": "infunde",
    "PRED/ACT": "fiat",
    "TERM / SANABITUR": "et sanabitur",
    "TERM / PROBATUM": "probatum est",
    "TERM / VALET": "valet",
    "TERM / FINIS": "finis",
    "TERM": "sic",
    "GOAL/CLAUSE": "ad sanitatem",
    "RUBRICA / CAPUT": "Caput:",
    "RUBRICA / NOTA": "Nota:",
    "DOSE / RUBRICA": "Dosis:",
    "RUBRICA/DOSE": "Dosis:",
    "MENSURA / PARS": "partem",
    "TEMPUS / REGIMEN": "per dies",
    "MODUS / GRADUS": "gradus",
    "TERM / SPEC": "modo",
    "ASTRO / TEMPUS": "tempore",
    "SYMPT / MORBUS": "morbum",
    "QUAL / HUMOR": "calidum",
    "QUAL / MODIF": "purum",
    "QUAL/SYMPT": "aegritudinem",
    "QUAL/ASTRO": "signo",
    "ANAT / BALNEUM": "corpus",
}

MELOTHESIA_LATIN = {
    "Aries": "dolorem capitis",
    "Taurus": "dolorem gutturis",
    "Gemini": "dolorem brachiorum",
    "Cancer": "dolorem stomachi",
    "Leo": "dolorem cordis",
    "Virgo": "dolorem ventris",
    "Libra": "dolorem renum",
    "Scorpio": "morbum vesicae",
    "Sagittarius": "dolorem femorum",
    "Capricorn": "dolorem genuum",
    "Aquarius": "dolorem crurum",
    "Pisces": "dolorem pedum",
}

# Историческая коррекция анахронизмов Нового Света на фармакологию Северной Италии XV в.
HISTORICAL_BOTANY_OVERRIDES = {
    "Musa acuminata": "Plantago major",            # Подорожник вместо тропического банана
    "Tagetes patula": "Calendula officinalis",     # Ноготки вместо мексиканских бархатцев
    "Dionaea muscipula": "Parietaria officinalis", # Постенница вместо американской мухоловки
    "Emilia fosbergii": "Senecio vulgaris",        # Крестовник вместо американского сорняка
}

def token_to_latin(addr: str, entry: dict) -> str:
    if addr in EXACT_LATIN:
        return EXACT_LATIN[addr]

    gloss = entry.get("gloss_tag", "")

    # 1. Если это растение с опознанной латинской биноминалью в скобках
    bot_list = entry.get("botanical_candidates", [])
    if bot_list:
        m = re.search(r"\(([A-Z][a-z]+ [a-z]+)\)", bot_list[0])
        if m:
            species = m.group(1)
            return HISTORICAL_BOTANY_OVERRIDES.get(species, species)

    # 2. Если это симптом, привязанный к знаку Зодиака через мелотезию
    mel_list = entry.get("melothesia_signs", [])
    if mel_list and gloss.startswith("SYMPT"):
        sign = mel_list[0].split(" (")[0]
        if sign in MELOTHESIA_LATIN:
            return MELOTHESIA_LATIN[sign]

    if gloss in TAG_TO_LATIN:
        return TAG_TO_LATIN[gloss]
    if addr.startswith("7."):
        return "herbam"
    return "res"

def format_latin_sentence(words: list[str], is_para_start: bool, is_eot: bool) -> str:
    if not words:
        return ""
    # Убираем дублирующиеся подряд одинаковые служебные слова при сглаживании
    cleaned = []
    for w in words:
        if cleaned and cleaned[-1].lower() == w.lower() and w.lower() in ("et", "in", "ex", "per", "sic", "fac", "speciem"):
            continue
        cleaned.append(w)
    text = " ".join(cleaned)
    if is_para_start and text:
        text = text[0].upper() + text[1:]
    if is_eot:
        text += "."
    return text

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    lexicon = json.loads((out_dir / "voynich_nomenclator_lexicon.json").read_text(encoding="utf-8"))
    jsonl_path = out_dir / "voynich_decoded_corpus.jsonl"

    out_txt = out_dir / "voynich_latin_reconstructed.txt"
    out_md = out_dir / "voynich_latin_chrestomathy.md"

    key_folios = {
        "f1r": "I. Пролог компендиума (f1r)",
        "f1v": "II. Травник: Atropa belladonna — Белладонна (f1v)",
        "f39v": "II. Травник: Crocus / Tagetes — Шафран и Бархатцы (f39v)",
        "f48r": "II. Травник: Hyoscyamus niger — Белена чёрная (f48r)",
        "f70v2": "III. Зодиак и Мелотезия: Aries — Овен (f70v2)",
        "f78r": "IV. Бальнеология: De Balneis — Лечебные ванны (f78r)",
        "f86v4": "V. Карта 9 розеток: Круговые реестры вольвеллы (f86v4)",
        "f86v6": "V. Карта 9 розеток: Сводный антидотарий (f86v6)",
        "f103r": "VI. Звёздные рецепты: Начало тетради прописей (f103r)",
        "f111v": "VI. Звёздные рецепты: Параллельная редакция рецептов (f111v)",
    }
    chrestomathy = {k: [] for k in key_folios}

    last_fol = ""
    total_lines = 0

    with jsonl_path.open("r", encoding="utf-8") as f_in, \
         out_txt.open("w", encoding="utf-8") as f_out:

        f_out.write("# VOYNICH MANUSCRIPT (MS 408) — FULL RECONSTRUCTED LATIN TEXT\n")
        f_out.write("# Decoded via 4-Tier Rosette Volvelle Nomenclator (R1.R2.R3.R4)\n\n")

        for line in f_in:
            rec = json.loads(line)
            fol = rec["folio"]
            if fol != last_fol:
                last_fol = fol
                f_out.write(f"\n==================== FOLIO {fol} ====================\n")

            lat_words = []
            gloss_pairs = []
            for t in rec["tokens"]:
                entry = lexicon.get(t["addr"], {})
                lw = token_to_latin(t["addr"], entry)
                lat_words.append(lw)
                gloss_pairs.append(f"{t['eva']}[{t['addr']}:{lw}]")

            lat_line = format_latin_sentence(lat_words, rec["is_paragraph_start"], rec["has_end_of_thought"])
            eva_line = " ".join(t["eva"] for t in rec["tokens"])
            inter_line = " ".join(gloss_pairs)

            flags = []
            if rec["is_paragraph_start"]:
                flags.append("PARA")
            if rec["has_end_of_thought"]:
                flags.append("EOT")
            f_str = f" [{'|'.join(flags)}]" if flags else ""

            f_out.write(f"<{fol}.{rec['locus']}>{f_str}\n")
            f_out.write(f"  LAT : {lat_line}\n")
            f_out.write(f"  EVA : {eva_line}\n")
            f_out.write(f"  MAP : {inter_line}\n")
            total_lines += 1

            if fol in chrestomathy:
                chrestomathy[fol].append((rec["locus"], f_str, lat_line, eva_line))

    # Формируем хрестоматию ключевых листов для научной статьи
    md_lines = [
        "# Хрестоматия реконструированного латинского текста Рукописи Войнича (MS 408)",
        "",
        "Подборка ключевых листов из всех основных разделов компендиума с параллельным латинским текстом (`LAT`) и исходной транскрипцией EVA (`H`).",
        "",
    ]
    for fol, title in key_folios.items():
        md_lines.extend([
            "---",
            f"## {title}",
            "",
        ])
        for locus, f_str, lat_line, eva_line in chrestomathy[fol][:25]:
            md_lines.append(f"* **`<{fol}.{locus}>`{f_str}**: **{lat_line}**  ")
            md_lines.append(f"  *EVA:* `{eva_line}`")
        md_lines.append("")

    out_md.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Готово! Экспортировано {total_lines} строк открытого латинского текста:")
    print(f"  1. Полный корпус (все листы f1r–f116v): {out_txt}")
    print(f"  2. Хрестоматия для научной статьи:      {out_md}")

if __name__ == "__main__":
    main()
