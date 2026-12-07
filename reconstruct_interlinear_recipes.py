import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    total_cnt = Counter()
    start_cnt = Counter()
    end_cnt = Counter()
    pharma_cnt = Counter()
    herbal_folios = defaultdict(Counter)
    recipe_cnt = Counter()
    left_nbr = defaultdict(Counter)
    right_nbr = defaultdict(Counter)
    addr_forms = defaultdict(Counter)

    recipes = []
    cur_rec = []
    cur_meta = None
    pending_margin_key = None
    last_folio = ""

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            folio, locus, transcriber, raw_text = m.groups()
            if transcriber and transcriber != "H":
                continue

            if folio != last_folio:
                pending_margin_key = None
                last_folio = folio

            is_paragraph_start = (",@P" in locus) or ("<%>" in raw_text)
            has_end_of_thought = ("<$>" in raw_text)

            clean_text = re.sub(
                r"[.,]+", " ",
                re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw_text))
            )
            words = re.findall(r"[a-zA-Z]+", clean_text)
            if not words:
                continue

            if "L0" in locus and len(words) == 1 and words[0].lower() in codec.CONTROL_SINGLES:
                pending_margin_key = words[0].lower()
                continue

            seq = []
            word_idx = 0
            last_idx = len(words) - 1
            for idx, tok in enumerate(words):
                is_new_entry = is_paragraph_start and (word_idx == 0)
                is_line_end = (idx == last_idx)
                use_margin = pending_margin_key if (word_idx == 0 and "P" in locus) else None
                g_st, _ = codec.detect_gallows_command(tok)
                is_long_gallows = (word_idx == 0) and (g_st is not None)
                try:
                    dec = codec.decode_word(
                        tok,
                        is_new_entry=is_new_entry,
                        is_long_gallows=is_long_gallows,
                        is_line_end=is_line_end,
                        margin_key=use_margin,
                    )
                    if use_margin:
                        pending_margin_key = None
                except ValueError:
                    parts = _split_compound_voynich_word(tok)
                    if len(parts) > 1:
                        for p_i, part in enumerate(parts):
                            try:
                                sub = codec.decode_word(
                                    part,
                                    is_new_entry=(is_new_entry and p_i == 0),
                                    is_long_gallows=(is_long_gallows and p_i == 0),
                                    is_line_end=(is_line_end and p_i == len(parts) - 1),
                                    margin_key=(use_margin if p_i == 0 else None),
                                )
                                if use_margin and p_i == 0:
                                    pending_margin_key = None
                                if not sub.get("is_control") and sub.get("code"):
                                    r1, r2, r3, r4 = [int(x) + 1 for x in sub["code"].split(".")]
                                    seq.append((part, f"{r1}.{r2}.{r3}.{r4}"))
                                    word_idx += 1
                            except ValueError:
                                pass
                    continue

                if dec.get("is_control"):
                    continue
                word_idx += 1
                r1, r2, r3, r4 = [int(x) + 1 for x in dec["code"].split(".")]
                seq.append((tok, f"{r1}.{r2}.{r3}.{r4}"))

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            for i, (w, a) in enumerate(seq):
                total_cnt[a] += 1
                addr_forms[a][w.lower()] += 1
                if i > 0:
                    left_nbr[a][seq[i - 1][1]] += 1
                if i + 1 < len(seq):
                    right_nbr[a][seq[i + 1][1]] += 1

            fnum_m = re.match(r"^f(\d+)", folio)
            fnum = int(fnum_m.group(1)) if fnum_m else 0

            if 1 <= fnum <= 57:
                for _, a in seq:
                    herbal_folios[a][folio] += 1
            elif 88 <= fnum <= 102 and ("L" in locus):
                for _, a in seq:
                    pharma_cnt[a] += 1

            if "P" in locus:
                if is_paragraph_start and cur_rec:
                    start_cnt[cur_rec[0][1]] += 1
                    end_cnt[cur_rec[-1][1]] += 1
                    if 103 <= int(re.match(r"^f(\d+)", cur_meta[0]).group(1)) <= 116:
                        recipes.append((cur_meta, cur_rec))
                        for _, a in cur_rec:
                            recipe_cnt[a] += 1
                    cur_rec = []
                if not cur_rec:
                    cur_meta = (folio, locus)
                cur_rec.extend(seq)

    # Известные на этом этапе узкие якоря
    known_glosses = {
        "1.5.1.7": "RECIPE/ACCIPE (Зачин 1)",
        "1.5.3.7": "RECIPE/ITEM (Зачин 2)",
        "1.5.2.7": "RECIPE/CONTRA (Зачин 3)",
        "1.5.2.4": "RECIPE/DEINDE (Зачин 4)",
        "1.5.2.8": "RECIPE/PRIMUM (Зачин 5)",
        "8.5.3.1": "RUBRICA/NOTA (Рубрика)",
        "1.8.2.2": "HOC/ISTUD (Указ.частица)",
        "1.7.1.7": "ET/AC (Союз-связка)",
        "2.1.1.5": "IN/CUM (Предлог-связка)",
        "2.7.3.7": "DE/EX (Предлог извлечения)",
        "2.9.1.2": "AD/PER (Предлог направления)",
        "2.6.3.4": "SUB/SUPER (Предлог локации)",
        "5.1.1.5": "CONTRA/AD (Целевой предлог)",
        "5.3.2.3": "CUM/IN (Инструм.предлог)",
        "5.4.2.6": "UT/QUOD (Союз следствия)",
        "5.4.2.8": "SANABITUR/VALET (Финал 1)",
        "5.2.2.2": "PROBATUM/FINIS (Финал 2)",
        "5.3.2.5": "CURAT/PROFICIT (Финал 3)",
        "7.5.3.4": "FOLIUM/HERBA CONSOLIDAE (Окопник/Бурачник, лист f39v -> f102v2.14)",
        "7.3.1.1": "RADIX CONSOLIDAE (Окопник/Бурачник, корень f39v)",
        "7.5.1.3": "HERBA[f45r] (Растение f45r)",
        "7.9.3.2": "HERBA[f51r] (Растение f51r)",
        "7.2.3.8": "HERBA[f55v-56v] (Растение f55v)",
        "7.3.3.6": "HERBA[f1v,f6v] (Паслён/Белладонна?)",
        "2.4.3.3": "VAS/OLEUM[f88r.5,f99v.9]",
        "2.4.1.1": "VAS/PULVIS[f99v.20,f102r2.22]",
        "2.2.3.8": "VAS/AQUA[f99r.4,f99v.26]",
    }

    def auto_gloss(a: str) -> str:
        if a in known_glosses:
            return known_glosses[a]
        r1 = a.split(".")[0]
        if start_cnt[a] >= 8:
            return "INIT(Зачин)"
        if end_cnt[a] >= 5:
            return "TERM(Финал)"
        if r1 == "3":
            return "VERB_PREP(Свари/Разотри)"
        if r1 == "2":
            if pharma_cnt[a] >= 1:
                return f"VAS/FORM(Банка x{pharma_cnt[a]})"
            return "PREP/LIQ(Форма/Связка)"
        if r1 == "7":
            if len(herbal_folios[a]) <= 3 and len(herbal_folios[a]) >= 1:
                fl = ",".join(herbal_folios[a].keys())
                return f"HERBA[{fl}]"
            return "SIMPLICIA(Сырьё/Трава)"
        if r1 == "6":
            return "QUAL/SYMPT(Свойство/Симптом)"
        if r1 == "5":
            return "GOAL/CLAUSE(Цель/Итог)"
        if r1 == "8":
            return "HEAD/DOSE(Рубрика/Доза)"
        return "ACT/PRED(Действие/Основа)"

    print("=== РЕКОНСТРУИРОВАННЫЙ ГРАММАТИКО-СЕМАНТИЧЕСКИЙ КЛЮЧ НОМЕНКЛАТОРА (ТОП-35 УЗЛОВ) ===")
    for a, cnt in total_cnt.most_common(35):
        w = addr_forms[a].most_common(1)[0][0]
        print(f"  {a:8s} ({w:8s}) | Всего:{cnt:4d} | Рец:{recipe_cnt[a]:3d} | Нач:{start_cnt[a]:2d} | Кон:{end_cnt[a]:2d} | Банк:{pharma_cnt[a]:2d} => {auto_gloss(a)}")

    print("\n=== ИНТЕРЛИНЕАРНЫЙ ПОДСТРОЧНИК ПЕРВЫХ 5 ЗВЁЗДНЫХ РЕЦЕПТОВ (f103r) ===")
    for (fol, loc), rseq in recipes[:5]:
        print(f"\n--- Рецепт [{fol}.{loc}] ({len(rseq)} слов) ---")
        for i in range(0, min(len(rseq), 24), 4):
            chunk = rseq[i:i+4]
            row_str = "  |  ".join(f"{w} [{a}] -> {auto_gloss(a)}" for w, a in chunk)
            print("  " + row_str)


if __name__ == "__main__":
    main()


