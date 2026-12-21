import re
import html
from pathlib import Path

from analysis.reporting import DOCS_DIR, ROOT, publish_report, write_docs_report


TXT_PATH = DOCS_DIR / "alchemical_herbal_latin.txt"

SOURCE_URL = "https://medium.com/viridisgreen/a-transcription-and-translation-of-the-so-called-alchemical-herbal-dcb741200488"


def find_html() -> "Path | None":
    """Ищет HTML-исходник травника в корне репозитория (имя файла может отличаться)."""
    for name in ("A transcription and translation.html", "Alchemical_herbal.html"):
        p = ROOT / name
        if p.exists():
            return p
    for p in ROOT.glob("*.html"):
        if "alchemical" in p.name.lower() or "transcription" in p.name.lower():
            return p
    return None


def extract_latin_from_html(html_path: Path) -> str:
    """Достаёт латинский слой из HTML-страницы Марко Понци.

    Латинские рецепты и цитаты в исходном HTML обёрнуты в <em>…</em>,
    английский перевод — в обычных <p>. Берём только <em>, чтобы не
    считать слова английского перевода.
    """
    raw = html_path.read_text(encoding="utf-8", errors="ignore")
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    em_blocks = re.findall(r"(?is)<em[^>]*>(.*?)</em>", raw)
    latin = " ".join(em_blocks)
    latin = re.sub(r"(?s)<[^>]+>", " ", latin)
    return html.unescape(latin).strip()


# Паттерны по смыслам (регулярки по корням/формам XV века).
GROUPS = {
    "ГЛАГОЛЫ (R1=3)": {
        "accipe / accipiat — возьми": r"\baccip(iat|e|ere)\b",
        "pista / pistet / pistentur — истолки": r"\bpist(a|et|entur|etur|ata|ate)\b",
        "contere — разотри": r"\bconter(e|ere)\b",
        "tunde — истолки (грубо)": r"\btund(e|endo|untur)\b",
        "pulveriza / pulverem — в порошок": r"\bpulveriz\w*|\bpulverem\b|\bpulvere\b",
        "coque / cocta — вари": r"\bcoqu\w*|\bcoct\w*",
        "bullire / bulli — кипяти": r"\bbulli\w*|\bbull\b",
        "misce / mixtum — смешай": r"\bmisce\w*|\bmixt\w*|\bmist(um|a|e|us)\b",
        "incorporentur — до однородности": r"\bincorpor\w*",
        "tempera — разведи": r"\btemper(a|et)\b",
        "distilla — перегони": r"\bdistill\w*",
        "emplastra / emplastrum — пластырь": r"\bemplastr\w*",
        "pone / ponatur — положи": r"\bpone\b|\bpon(at|atur|antur)\b",
        "unge — намажь": r"\bunge\b|\bungat\b",
        "confricet — натри": r"\bconfric\w*",
        "calefac / calida — нагрей": r"\bcalefac\w*|\bcalid(a|um)\b",
        "bibe / bibat — пей": r"\bbibe\b|\bbibat\b",
        "comede / comedat — ешь": r"\bcomede\b|\bcomedat\b",
        "collige / colligitur — собери": r"\bcollig\w*",
        "lava / ablue — промой": r"\blava\b|\bablue\b",
        "instilla — закапай": r"\binstill\w*",
        "gargariza — полощи": r"\bgargariz\w*",
        "exprime — отожми": r"\bexprim\w*",
        "dissolve — раствори": r"\bdissolv\w*",
        "serva — храни": r"\bserv(a|etur)\b",
        "dessicca — высуши": r"\bdessicca\w*",
    },
    "МЕРЫ / ДОЗИРОВКИ (R1=4, R1=8)": {
        "uncia / onzia — унция": r"\bonzi\w*|\bunci\w*",
        "libra — фунт": r"\blibr(a|am)\b",
        "drachma": r"\bdrachma\w*",
        "scrupulus": r"\bscrupul\w*",
        "granum / grana": r"\bgran(a|um|i)\b",
        "cyatus — киаф": r"\bcyat\w*",
        "manipulus — горсть": r"\bmanipul\w*",
        "pugillus — щепотка": r"\bpugill\w*",
        "branchata — охапка": r"\bbranchat\w*",
        "octava — 1/8 унции": r"\boctav\w*",
        "quartum — 1/4 унции": r"\bquart\w*",
        "modicum — немного": r"\bmodic\w*",
        "dierum — (N) дней": r"\bdierum\b",
        "horarum — часов": r"\bhorar\w*",
    },
    "СИМПТОМЫ (R1=6)": {
        "dolor — боль (общий маркер)": r"\bdolor\w*",
        "dolorem capitis — головная боль": r"\bcapitis\b",
        "dolorem dentium — зубная боль": r"\bdent\w*",
        "dolorem ventris — боль в животе": r"\bventr\w*",
        "dolorem splenis — боль в селезёнке": r"\bsplen\w*",
        "dolorem renum — боль в почках": r"\brenum\b|\brenes\b",
        "dolorem stomachi — боль в желудке": r"\bstomach\w*",
        "dolorem cordis — боль в сердце": r"\bcordis\b",
        "febrem — лихорадка": r"\bfebr\w*",
        "ydropicus — водянка": r"\bydro\w*|\bhydrop\w*",
        "surdus — глухота": r"\bsurd\w*",
        "maculam oculorum — пятна на глазах": r"\bocul\w*",
        "morbum caducum — эпилепсия": r"\bcaduc\w*",
        "morsuram serpentis — укус змеи": r"\bserpent\w*|\bserpens\b",
        "tussim — кашель": r"\btuss\w*",
        "stricturam pectoris — стеснение в груди": r"\bpector\w*",
        "guttas frigidas — холодная подагра": r"\bgutt(a|am|as)\b",
        "malum lapidis — каменная болезнь": r"\blapid\w*",
        "fluxum corporis — расстройство (понос)": r"\bflux\w*",
        "vulnera / ferita — раны": r"\bvulner\w*|\bvulnus\b|\bferit\w*|\bplaga\w*",
        "fistula — свищ": r"\bfistul\w*",
        "apostemata — нарыв": r"\bapostem\w*|\bpustem\w*",
        "scabies / tegna — чесотка": r"\bscabi\w*|\btegn\w*|\btigne\w*",
        "matricis — матка": r"\bmatric\w*|\bmatron\w*",
        "vermes — глисты": r"\bverm\w*",
    },
}


def main():
    if TXT_PATH.exists():
        latin = TXT_PATH.read_text(encoding="utf-8", errors="ignore")
        source_name = TXT_PATH.name
    else:
        html_path = find_html()
        if not html_path:
            raise SystemExit(
                f"Не найден ни {TXT_PATH}, ни HTML-исходник травника в корне репозитория."
            )
        latin = extract_latin_from_html(html_path)
        source_name = html_path.name

    if not latin:
        raise SystemExit(f"Латинский слой пуст: {source_name}")

    latin = re.sub(r"(?m)^#.*$", "", latin)  # убираем служебные строки-комментарии
    latin = latin.lower()

    print("=" * 78)
    print(f"Источник: {source_name}  (латинский слой, символов: {len(latin)})")
    print("=" * 78)
    report_tables = []
    summary_rows = []
    for group, patterns in GROUPS.items():
        print(f"\n### {group}")
        print(f"{'Смысл':<38} | {'Вхождений':>8}")
        print("-" * 50)
        total = 0
        rows = []
        for meaning, pat in patterns.items():
            n = len(re.findall(pat, latin))
            total += n
            rows.append((n, meaning))
        for n, meaning in sorted(rows, key=lambda x: -x[0]):
            mark = "" if n else "  <— 0 (в травнике не встретилось)"
            print(f"{meaning:<38} | {n:>8} {mark}")
        print(f"{'ИТОГО':<38} | {total:>8}")

        found = [(n, meaning) for n, meaning in rows if n]
        top = ", ".join(f"{meaning} ({n})" for n, meaning in sorted(found, reverse=True)[:3])
        summary_rows.append(
            f"| {group} | {len(found)} / {len(rows)} | {total:,} | {top or '—'} |"
        )
        report_tables.extend(
            [
                f"### {group}",
                "",
                "| Смысл | Вхождений |",
                "| :--- | ---: |",
                *[
                    f"| {meaning} | {n:,} |"
                    for n, meaning in sorted(rows, key=lambda x: (-x[0], x[1]))
                ],
                "",
            ]
        )

    report = "\n".join(
        [
            "### Частоты терминов в латинском слое *Alchemical Herbal*",
            "",
            "| Группа | Шаблонов с совпадениями | Всего совпадений | Три наиболее частых шаблона |",
            "| :--- | ---: | ---: | :--- |",
            *summary_rows,
            "",
            "Полные частоты по всем шаблонам: [`docs/PONZI_FREQUENCIES.md`](docs/PONZI_FREQUENCIES.md).",
            f"Источник: [Marco Ponzi, *Alchemical Herbal*]({SOURCE_URL}); латинский слой анализируется в памяти.",
        ]
    )
    publish_report("PONZI_FREQUENCIES", report, "PONZI_FREQUENCIES_SUMMARY.md")
    write_docs_report(
        "PONZI_FREQUENCIES.md",
        "\n".join(
            [
                "# Частоты терминов в латинском слое *Alchemical Herbal*",
                "",
                *report_tables,
            ]
        ),
    )


if __name__ == "__main__":
    main()
