import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec, _split_compound_voynich_word


def extract_section(header_line: str) -> str:
    m = re.search(r"\$I=([A-Z])", header_line)
    return m.group(1) if m else "U"


def main():
    corpus_path = Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    current_section = "T"
    pending_margin_key = None
    last_folio = ""

    # Храним структурированные строки и абзацы
    paragraphs = []
    cur_para = []
    cur_para_meta = None

    all_tokens = []
    bigram_cnt = Counter()
    trigram_cnt = Counter()
    fourgram_cnt = Counter()

    # Контексты (левый сосед, правый сосед) для парадигматической кластеризации
    context_slots = defaultdict(Counter)
    addr_forms = defaultdict(Counter)
    addr_sec = defaultdict(Counter)
    para_start_pos = {0: Counter(), 1: Counter(), 2: Counter()}
    para_end_pos = Counter()

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("<f") and "<!" in line and "$I=" in line:
                current_section = extract_section(line)
                continue
            if line.startswith("#"):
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
                                    a1b = f"{r1}.{r2}.{r3}.{r4}"
                                    seq.append((part, a1b))
                                    word_idx += 1
                            except ValueError:
                                pass
                    continue

                if dec.get("is_control"):
                    continue
                word_idx += 1
                r1, r2, r3, r4 = [int(x) + 1 for x in dec["code"].split(".")]
                a1b = f"{r1}.{r2}.{r3}.{r4}"
                seq.append((tok, a1b))

            if has_end_of_thought:
                codec.shift_soft()

            if not seq:
                continue

            for w, a in seq:
                addr_forms[a][w.lower()] += 1
                addr_sec[a][current_section] += 1

            # Собираем абзацы в текстовых/рецептурных зонах (,P)
            if "P" in locus:
                if is_paragraph_start and cur_para:
                    paragraphs.append((cur_para_meta, cur_para))
                    cur_para = []
                if not cur_para:
                    cur_para_meta = (current_section, folio, locus)
                cur_para.extend(seq)
                if has_end_of_thought and cur_para:
                    paragraphs.append((cur_para_meta, cur_para))
                    cur_para = []

    if cur_para:
        paragraphs.append((cur_para_meta, cur_para))

    # Анализируем внутренний синтаксис абзацев
    recipe_paras = [p for p in paragraphs if p[0][0] in ("S", "P") and len(p[1]) >= 4]
    for meta, pseq in paragraphs:
        addrs = [a for _, a in pseq]
        for pos in range(min(3, len(addrs))):
            para_start_pos[pos][addrs[pos]] += 1
        para_end_pos[addrs[-1]] += 1

        for i in range(len(addrs) - 1):
            bigram_cnt[(addrs[i], addrs[i + 1])] += 1
        for i in range(len(addrs) - 2):
            trigram_cnt[(addrs[i], addrs[i + 1], addrs[i + 2])] += 1
            context_slots[(addrs[i], addrs[i + 2])][addrs[i + 1]] += 1
        for i in range(len(addrs) - 3):
            fourgram_cnt[(addrs[i], addrs[i + 1], addrs[i + 2], addrs[i + 3])] += 1

    def fmt_addr(a: str) -> str:
        top_w = addr_forms[a].most_common(1)[0][0] if addr_forms[a] else "?"
        return f"{a}({top_w})"

    print(f"=== 1. СИНТАКСИС НАЧАЛА И КОНЦА АБЗАЦЕВ (всего абзацев: {len(paragraphs)}, рецептов S/P: {len(recipe_paras)}) ===")
    for pos, label in [(0, "1-е слово абзаца (INITIATOR / Recipe?)"), (1, "2-е слово абзаца"), (2, "3-е слово абзаца")]:
        top_items = ", ".join(f"{fmt_addr(a)}:{c}" for a, c in para_start_pos[pos].most_common(8))
        print(f"  {label:38s}: {top_items}")
    top_end = ", ".join(f"{fmt_addr(a)}:{c}" for a, c in para_end_pos.most_common(8))
    print(f"  {'Финальное слово абзаца (TERMINATOR)':38s}: {top_end}")

    print("\n=== 2. УСТОЙЧИВЫЕ ФРАЗОВЫЕ ФОРМУЛЫ (ТРИГРАММЫ И 4-ГРАММЫ АДРЕСОВ) ===")
    print("  Топ-12 триграмм (устойчивые 3-словные конструкции):")
    for (a, b, c), cnt in trigram_cnt.most_common(12):
        print(f"    [{cnt:2d}x] {fmt_addr(a)} -> {fmt_addr(b)} -> {fmt_addr(c)}")

    print("\n  Топ-8 4-грамм (целые формульные звенья):")
    for (a, b, c, d), cnt in fourgram_cnt.most_common(8):
        if cnt >= 2:
            print(f"    [{cnt:2d}x] {fmt_addr(a)} -> {fmt_addr(b)} -> {fmt_addr(c)} -> {fmt_addr(d)}")

    print("\n=== 3. ПРОДУКТИВНЫЕ СИНТАКСИЧЕСКИЕ РАМКИ [ЛЕВЫЙ _ ПРАВЫЙ] (ПАРАДИГМЫ СЛОВ ОДНОГО КЛАССА) ===")
    productive_frames = [
        (len(fillers), sum(fillers.values()), frame, fillers)
        for frame, fillers in context_slots.items()
        if len(fillers) >= 6
    ]
    productive_frames.sort(reverse=True)
    for uniq_f, tot_f, (left_a, right_a), fillers in productive_frames[:12]:
        sample_fillers = ", ".join(f"{fmt_addr(x)}:{c}" for x, c in fillers.most_common(6))
        print(f"  Рамка [{fmt_addr(left_a)} ___ {fmt_addr(right_a)}] (уник={uniq_f:2d}, всего={tot_f:2d}): {sample_fillers}")

    # Присваиваем предварительные грамматические роли узлам для разметки живых рецептов
    init_set = {a for a, _ in para_start_pos[0].most_common(15)}
    term_set = {a for a, _ in para_end_pos.most_common(15)}
    # Узлы, которые чаще всего выступают как левый или правый борт рамок — это предлоги/связки (LINKERS)
    frame_borders = Counter()
    for (la, ra), fillers in context_slots.items():
        s = sum(fillers.values())
        frame_borders[la] += s
        frame_borders[ra] += s
    linker_set = {a for a, _ in frame_borders.most_common(25)} - init_set - term_set

    def role_tag(a: str) -> str:
        if a in init_set:
            return "INIT"
        if a in term_set:
            return "TERM"
        if a in linker_set:
            return "LINK"
        return "NOUN"

    print("\n=== 4. РАЗБОР ПЕРВЫХ 6 РЕЦЕПТОВ ИЗ РАЗДЕЛА [S] (f103r) ПО СИНТАКСИЧЕСКИМ РОЛЯМ ===")
    s_recipes = [p for p in recipe_paras if p[0][0] == "S"][:6]
    for (sec, fol, loc), pseq in s_recipes:
        print(f"\n  [{fol}.{loc}] ({len(pseq)} слов):")
        tokens_fmt = [f"{w}[{a}:{role_tag(a)}]" for w, a in pseq[:18]]
        print("    " + " ".join(tokens_fmt) + (" ..." if len(pseq) > 18 else ""))


if __name__ == "__main__":
    main()

