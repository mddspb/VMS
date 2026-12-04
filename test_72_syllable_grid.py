import re
import sys
import random
from collections import Counter
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

# 72 латинских слога / морфемы для наборного поля 9 розеток x 8 секторов
SYLLABLES_72 = [
    # Базовые грамматические и предложные слоги (24)
    "ET", "IN", "AD", "DE", "EX", "AB", "PER", "CVM",
    "PRO", "SVB", "NON", "EST", "SIT", "SED", "VEL", "SIC",
    "QVI", "QVAE", "QVOD", "QVE", "SVNT", "ERIT", "ESSE", "ITEM",
    # Продуктивные латинские корни и слоги (24)
    "NA", "TV", "RA", "VIR", "TVS", "DE", "VS", "REI",
    "OM", "NIS", "A", "COR", "PVS", "VI", "TA", "ARS",
    "TER", "IG", "SOL", "LV", "AQ", "VA", "NO", "MEN",
    # Ботанико-фармацевтические слоги (24)
    "HER", "BA", "DIX", "FO", "LI", "FLOS", "SE", "MEN",
    "NVM", "O", "LE", "VM", "DO", "LOR", "LET", "SA",
    "NAT", "RE", "CI", "PE", "CO", "QVE", "CA", "DA"
]

# Входные префиксы вольвеллы R1 (0..7)
R1_PREFIXES = ["", "IN", "AD", "DE", "RE", "ET", "PER", "CON"]

# Словарь целых латинских слов для оценки связности открытого текста
LATIN_DICT = {
    "ET": 2.5, "IN": 2.5, "AD": 2.2, "DE": 2.2, "EX": 2.0, "AB": 2.0,
    "NON": 3.5, "EST": 3.5, "SIT": 3.0, "PER": 3.2, "CVM": 3.2, "PRO": 3.0,
    "SVB": 3.0, "QVI": 3.2, "SED": 3.2, "VEL": 3.0, "SIC": 3.2, "DEI": 3.5,
    "DEO": 3.5, "ARS": 3.5, "RES": 3.5, "REM": 3.5, "REI": 3.5, "SOL": 3.5,
    "SVNT": 5.0, "ERIT": 4.8, "ESSE": 4.8, "QVAE": 5.0, "QVOD": 5.0, "QVE": 3.5,
    "ITEM": 5.0, "DEVS": 5.2, "DEVM": 5.2, "VITA": 5.5, "AQVA": 5.8, "LVNA": 5.2,
    "FLOS": 5.8, "VINVM": 6.8, "OLEVM": 6.8, "TERRA": 6.5, "IGNIS": 6.5,
    "OMNIS": 6.8, "OMNIA": 7.0, "NOMEN": 6.8, "SEMEN": 7.2, "DOLOR": 7.5,
    "VALET": 7.5, "SANAT": 7.5, "COQVE": 7.5, "RADIX": 8.0, "HERBA": 8.0,
    "FOLIA": 8.0, "NATVRA": 8.5, "VIRTVS": 8.5, "CORPVS": 8.5, "RECIPE": 8.8,
    "CALIDA": 8.5, "HERBAE": 8.5, "RADICE": 8.5, "AQVAE": 7.5, "VITAE": 7.5,
    "PERSE": 6.0, "INDE": 5.0, "REDE": 5.0, "ADEST": 6.5, "INEST": 6.5,
    "CONSVNT": 7.0, "PERDIT": 6.8, "REDIT": 6.5, "DENOVO": 7.5, "INSOL": 6.0
}

def render_stream(seq, grid, r1_pref, r3_shift):
    out = []
    for r1, r2, r3, r4 in seq:
        eff_r2 = (r2 + r3 * r3_shift) % 9
        eff_r4 = (r4 + r3) % 8
        core = grid[eff_r2 * 8 + eff_r4]
        pref = r1_pref[r1]
        out.append(f"{pref}{core}")
    return out

def segment_latin(text: str):
    n = len(text)
    dp = [-1e9] * (n + 1)
    back = [0] * (n + 1)
    is_w = [False] * (n + 1)
    dp[0] = 0.0

    for i in range(n):
        if dp[i] < -1e8:
            continue
        bonus = 2.2 if is_w[i] else 0.0
        for L in range(2, min(10, n - i + 1)):
            sub = text[i:i+L]
            if sub in LATIN_DICT:
                val = dp[i] + LATIN_DICT[sub] * (1.0 + 0.12 * L) + bonus
                if val > dp[i + L]:
                    dp[i + L], back[i + L], is_w[i + L] = val, i, True
        if dp[i] - 2.2 > dp[i + 1]:
            dp[i + 1], back[i + 1], is_w[i + 1] = dp[i] - 2.2, i, False

    tokens, matched, long_hits, cur = [], 0, [], n
    while cur > 0:
        prev = back[cur]
        tok = text[prev:cur]
        if tok in LATIN_DICT:
            tokens.append(tok)
            matched += len(tok)
            if len(tok) >= 4:
                long_hits.append(tok)
        else:
            tokens.append(tok.lower())
        cur = prev
    tokens.reverse()
    return " ".join(tokens), matched, long_hits

def eval_grid(grid, r1_pref, r3_shift, streams):
    tot_ch, mat_ch, long_cnt = 0, 0, 0
    for seq in streams:
        s = "".join(render_stream(seq, grid, r1_pref, r3_shift))
        L = len(s)
        if L < 6:
            continue
        tot_ch += L
        _, m, lh = segment_latin(s)
        mat_ch += m
        long_cnt += len(lh)
    if tot_ch == 0:
        return 0.0
    return (mat_ch / tot_ch) * 0.70 + (long_cnt * 3.5 / tot_ch) * 0.30

def main():
    c_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    train_streams, f1r_lines, bot_lines = [], [], []
    with c_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_pattern.match(line.strip())
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue
            clean = re.sub(r"[.,]+", " ", re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw)))
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue
            seq = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    dec = codec.decode_word(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if dec.get("node_id") is not None:
                    seq.append((w, tuple(int(x) for x in dec["code"].split("."))))
            if not seq:
                continue

            f_num = int(re.search(r"\d+", folio).group())
            # Обучаем ТОЛЬКО на не-ботанических разделах (f1r, f57v, f67-f84)!
            if (folio == "f1r" or f_num >= 57) and len(seq) >= 5 and len(train_streams) < 110:
                train_streams.append([r for _, r in seq])
            if folio == "f1r" and len(f1r_lines) < 12:
                f1r_lines.append((locus, seq))
            if folio in ("f2r", "f2v", "f3r", "f3v") and len(bot_lines) < 16:
                bot_lines.append((folio, locus, seq))

    random.seed(1508)
    best = (-1.0, None, 0)

    for restart in range(6):
        grid = list(SYLLABLES_72)
        random.shuffle(grid)
        r3_sh = random.randint(0, 8)
        sc = eval_grid(grid, R1_PREFIXES, r3_sh, train_streams)

        # Случайные парные перестановки ячеек наборного поля 9x8 (Simulated Annealing)
        for step in range(900):
            temp = max(0.002, 0.04 * (1.0 - step / 900.0))
            if random.random() < 0.08:
                old_sh = r3_sh
                r3_sh = random.randint(0, 8)
                nsc = eval_grid(grid, R1_PREFIXES, r3_sh, train_streams)
                if nsc >= sc or random.random() < (nsc - sc) / temp:
                    sc = nsc
                else:
                    r3_sh = old_sh
            else:
                i, j = random.sample(range(72), 2)
                grid[i], grid[j] = grid[j], grid[i]
                nsc = eval_grid(grid, R1_PREFIXES, r3_sh, train_streams)
                if nsc >= sc or random.random() < (nsc - sc) / temp:
                    sc = nsc
                else:
                    grid[i], grid[j] = grid[j], grid[i]

        print(f"  Прогон {restart+1}/6 -> Скор наборного поля 9x8: {sc:.4f} (r3_shift=+{r3_sh})")
        if sc > best[0]:
            best = (sc, list(grid), r3_sh)

    bsc, bgrid, bsh = best
    print(f"\n=== ЛУЧШЕЕ НАБОРНОЕ ПОЛЕ 9x8 = 72 СЛОГА (Скор: {bsc:.4f}, r3_shift=+{bsh}) ===")
    for r2 in range(9):
        row = " ".join(f"{bgrid[r2*8 + r4]:4s}" for r4 in range(8))
        print(f"  Розетка R2={r2}: {row}")

    print("\n=== 1. КОНТРОЛЬ: ВВЕДЕНИЕ f1r ===")
    for locus, seq in f1r_lines:
        syls = render_stream([r for _, r in seq], bgrid, R1_PREFIXES, bsh)
        seg, _, _ = segment_latin("".join(syls))
        print(f"  [{locus:6s}] {seg}")
        print(f"           слогами: {'-'.join(syls)}")

    print("\n=== 2. СЛЕПОЙ ТЕСТ БОТАНИКИ (f2r - f3v, БЕЗ ПЕРЕОБУЧЕНИЯ) ===")
    bot_words = Counter()
    for folio, locus, seq in bot_lines:
        syls = render_stream([r for _, r in seq], bgrid, R1_PREFIXES, bsh)
        seg, _, lh = segment_latin("".join(syls))
        for w in lh:
            bot_words[w] += 1
        print(f"  {folio:4s} [{locus:6s}] {seg}")
        print(f"               слогами: {'-'.join(syls)}")

    print("\n=== ДЛИННЫЕ СЛОВА (>=4 БУКВ), ВСПЛЫВШИЕ В БОТАНИКЕ ===")
    for w, cnt in bot_words.most_common(20):
        print(f"  {w:12s}: {cnt}")

if __name__ == "__main__":
    main()
