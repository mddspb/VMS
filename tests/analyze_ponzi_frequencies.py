import re
import html
from pathlib import Path

# Извлечённый латинский текст травника хранится в репозитории (docs/),
# чтобы скрипт был воспроизводим без внешнего HTML-файла.
TXT_PATH = Path("docs/alchemical_herbal_latin.txt")

SOURCE_URL = "https://medium.com/viridisgreen/a-transcription-and-translation-of-the-so-called-alchemical-herbal-dcb741200488"


def find_html() -> "Path | None":
    """Ищет HTML-исходник травника в корне репозитория (имя файла может отличаться)."""
    for name in ("A transcription and translation.html", "Alchemical_herbal.html"):
        p = Path(name)
        if p.exists():
            return p
    for p in Path(".").glob("*.html"):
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
    html_path = find_html()
    # Если текста нет, но есть HTML-исходник — извлекаем один раз и кладём в репозиторий.
    if not TXT_PATH.exists() and html_path:
        latin = extract_latin_from_html(html_path)
        header = (
            "# Алхимический травник (Herbarium Alchemistarum) — латинский слой\n"
            "# Источник: Marco Ponzi, ViridisGreen\n"
            f"# {SOURCE_URL}\n"
            "# Извлечено из HTML-страницы (латинские рецепты в <em>…</em>).\n\n"
        )
        TXT_PATH.write_text(header + latin, encoding="utf-8")
        print(f"Извлечён и сохранён латинский текст: {TXT_PATH}")

    if not TXT_PATH.exists():
        raise SystemExit(
            f"Не найден ни {TXT_PATH}, ни HTML-исходник травника в корне репозитория. "
            "Скачайте HTML-страницу Алхимического травника или положите латинский текст."
        )

    latin = TXT_PATH.read_text(encoding="utf-8", errors="ignore")
    latin = re.sub(r"(?m)^#.*$", "", latin)  # убираем служебные строки-комментарии
    latin = latin.lower()

    print("=" * 78)
    print(f"Источник: {TXT_PATH.name}  (латинский слой, символов: {len(latin)})")
    print("=" * 78)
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


if __name__ == "__main__":
    main()
