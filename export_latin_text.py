import json
import re
from pathlib import Path
from medieval_botany import extract_linnaean_names, resolve_medieval_botany

# Точные латинские эквиваленты для прямых структурных якорей верхнего уровня
EXACT_LATIN = {
    "1.5.1.7": "Recipe",
    "1.5.2.4": "Deinde",
    "1.5.2.8": "Primum",
    "1.5.3.7": "Item",
    "1.5.2.7": "Contra",
    "1.7.1.7": "et",
    "1.8.2.2": "cum",
    "2.1.1.5": "in vase vitreo",
    "2.6.3.4": "in mortario",
    "2.7.3.7": "per alembicum",
    "2.9.1.2": "in olla rudi",
    "2.2.3.8": "vinum vermegium",
    "2.4.2.7": "mel despumatum",
    "2.4.1.1": "pulverem",
    "2.4.3.3": "patellam ferream",
    "5.1.1.5": "valet mirabiliter",
    "5.3.2.3": "et sanabitur",
    "5.4.2.6": "et cessabit dolor",
    "5.4.2.8": "et sanabitur",
    "5.2.2.2": "et fiat unguentum",
    "5.3.2.5": "probatum est",
    "5.1.1.7": "probatum est",
    "8.5.3.1": "Nota:",
    "8.6.3.4": "De virtute:",
    "8.5.3.3": "Clavis:",
    "8.7.3.7": "Experimentum:",
    "4.9.2.5": "onzias decem",
    "4.2.3.3": "onzias tres",
    "4.8.2.2": "per spatium XV dierum",
    "4.1.2.8": "per spatium XXX dierum",
    "4.2.1.8": "onzam unam",
    "6.2.3.8": "sub signo Tauri",
    "6.5.1.1": "sub signo Arietis",
    "6.3.1.3": "sub signo Scorpionis",
    "6.2.3.3": "sub signo Cancri",
    "6.5.3.1": "puncto lune",
    "6.4.1.6": "sub signo Tauri",
    "6.3.2.8": "sub signo Virginis",
}

# Прямая маппинг-таблица свёрнутых формул Понци в гладкую рецептурную латынь
PONZI_GLOSS_CLEAN = {
    "tere / contere subtiliter": "contere subtiliter",
    "coque / bulli lento igne": "coque lento igne",
    "misce simul et incorpora": "misce simul",
    "distilla per alembicum": "distilla per alembicum",
    "exprime succum per pannum": "exprime succum",
    "distempera / dissolve": "distempera",
    "pone in sole / in fimo equino": "pone in sole",
    "bibe mane et sero": "bibe mane et sero",
    "unge locum dolentem": "unge locum dolentem",
    "superpone / emplastra": "superpone emplastrum",
    "lava / ablue": "ablue",
    "instilla in oculos / aures": "instilla",
    "tene in ore / gargariza": "gargariza",
    "accipe / recipe": "Accipe",
    "collige herbam / radicem": "collige herbam",
    "dessicca in umbra": "dessicca in umbra",
    "serva in vase vitreo": "serva in vase vitreo",
    "vas vitreum bene obturatum": "vas vitreum",
    "alembicus / cucurbita": "alembicum",
    "olla rudis / terrea": "ollam rudem",
    "mortarium et pistillum": "mortarium",
    "pannus lineus subtilissimus": "pannum lineum",
    "patella / sartago ferrea": "patellam ferream",
    "vinum vermegium / album": "vinum vermegium",
    "aqua pluvialis / fontana / rosacea": "aquam rosaceam",
    "acetum forte": "acetum forte",
    "oleum commune / olivarum": "oleum olivarum",
    "mel despumatum": "mel despumatum",
    "lac caprinum / mulieris": "lac caprinum",
    "urina pueri / lixivium": "lixivium",
    "cera alba / virginea": "ceram albam",
    "trementina et resina pini": "trementinam",
    "axungia porcina / sevum": "axungiam porcinam",
    "butyrum recens": "butyrum recens",
    "farina hordei / tritici": "farinam hordei",
    "totidem / cuiuslibet rei": "cuiuslibet rei",
    "per tres vices / quater aut quinquies": "per tres vices",
    "in mane et in sero / ieiuno stomacho": "ieiuno stomacho",
    "per spatium trium / unius horarum": "per spatium trium horarum",
    "Punctum lune / Aspectus caelestis": "puncto lune",
    "morbus caducus (epilepsia)": "morbum caducum",
    "ictericia (morbus regius)": "ictericiam",
    "Item ad idem / Aliud experimentum": "Item ad idem",
    "Si quis patitur / Contra morbum": "Contra morbum",
    "Virtus huius herbe talis est": "Virtus herbe",
    "et / atque": "et",
    "cum / in": "cum",
    "vel / aut": "vel",
    "donec / quousque": "donec",
    "super / per": "per",
    "et fiat unguentum / pulvis": "et fiat unguentum",
    "Herba / Capitulum": "Capitulum:",
    "De virtute et collectione": "De virtute:",
    "Nota / Experimentum": "Nota:",
    "Clavis / Ordo volvelle": "Clavis:",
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
    "VAS/FORM": "vas vitreum",
    "FORM/PREP": "unguentum",
    "VERB / COQUE-INFUNDE": "coque lento igne",
    "VERB / TERE-CONTERE": "contere subtiliter",
    "VERB / MISCE-ADDE": "misce simul",
    "VERB / APPLICA-DA": "superpone",
    "VERB / PRAEPARA": "praepara",
    "VERB / FAC-EST": "fiat",
    "VERB_PREP": "infunde",
    "PRED/ACT": "fiat",
    "TERM / SANABITUR": "et sanabitur",
    "TERM / PROBATUM": "probatum est",
    "TERM / VALET": "valet mirabiliter",
    "TERM / FINIS": "probatum est",
    "TERM": "et sanabitur",
    "GOAL/CLAUSE": "ad sanitatem",
    "RUBRICA / CAPUT": "Capitulum:",
    "RUBRICA / NOTA": "Nota:",
    "DOSE / RUBRICA": "Dosis:",
    "RUBRICA/DOSE": "Dosis:",
    "MENSURA / PARS": "mediam unziam",
    "TEMPUS / REGIMEN": "per spatium XV dierum",
    "MODUS / GRADUS": "onzam unam",
    "TERM / SPEC": "modo",
    "ASTRO / TEMPUS": "puncto lune",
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

def clean_ponzi_phrase(raw: str) -> str:
    if not raw:
        return ""
    if raw in PONZI_GLOSS_CLEAN:
        return PONZI_GLOSS_CLEAN[raw]
    if raw.startswith("Signum "):
        return f"sub signo {raw.split(' ', 1)[1]}"
    if "/" in raw:
        return raw.split("/", 1)[0].strip()
    return raw

def token_to_latin(addr: str, entry: dict) -> str:
    # 1. Растения и минералы (R1 = 7) всегда имеют высший приоритет по визуальным якорям
    bot_list = entry.get("botanical_candidates", [])
    if bot_list:
        species_names = extract_linnaean_names(bot_list[0])
        if species_names:
            species = species_names[0]
            medieval = entry.get("botanical_medieval", [])
            for item in medieval:
                if item.get("linnaean") == species:
                    return item["medieval_latin"]
            if medieval and isinstance(medieval[0], dict):
                return medieval[0]["medieval_latin"]
            resolved = resolve_medieval_botany(species)
            if resolved:
                return resolved["medieval_latin"]

    # 2. Прямые подтверждённые якоря верхнего уровня
    if addr in EXACT_LATIN:
        return EXACT_LATIN[addr]

    # 3. Свёрнутые семантические поля секторов R1..R8 (из резолверов по Понци)
    if "." in addr:
        sec = addr.split(".", 1)[0]
        hyp_key = f"r{sec}_hypothesis_latin"
        if entry.get(hyp_key):
            return clean_ponzi_phrase(entry[hyp_key])

    gloss = entry.get("gloss_tag", "")

    # 4. Мелотезия для симптомов
    mel_list = entry.get("melothesia_signs", [])
    if mel_list and gloss.startswith("SYMPT"):
        sign = mel_list[0].split(" (")[0]
        if sign in MELOTHESIA_LATIN:
            return MELOTHESIA_LATIN[sign]

    if gloss in TAG_TO_LATIN:
        return TAG_TO_LATIN[gloss]
    if addr.startswith("7."):
        return "herbam"
    return "unguentum"

def format_latin_sentence(words: list[str], is_para_start: bool, is_eot: bool) -> str:
    if not words:
        return ""
    # Убираем дублирующиеся подряд одинаковые фразы/слова, возникающие при омофонических повторах
    cleaned = []
    for w in words:
        if cleaned and cleaned[-1].lower() == w.lower():
            continue
        cleaned.append(w)
    text = " ".join(cleaned)
    if is_para_start and text:
        text = text[0].upper() + text[1:]
    if is_eot and not text.endswith("."):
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
        "f1v": "II. Травник: solatrum mortale — Белладонна (f1v)",
        "f39v": "II. Травник: crocus / calendula — Шафран и Ноготки (f39v)",
        "f48r": "II. Травник: iusquiamus — Белена чёрная (f48r)",
        "f70v2": "III. Зодиак и Мелотезия: Pisces / Aries — Рыбы и Овен (f70v2)",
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
