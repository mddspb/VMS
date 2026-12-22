import csv
import re
import sys
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

def normalize_latin_15c(text: str) -> list[str]:
    """Normalize Latin orthography to fifteenth-century conventions (v->u, j->i, ae/oe->e)."""
    text = text.upper()
    text = text.replace("J", "I").replace("V", "U")
    text = text.replace("AE", "E").replace("OE", "E")
    return re.findall(r"[A-Z]{1,20}", text)

def unpack_csv_bibles(payload_dir: Path):
    """Automatically extract canonical books from the scrollmapper/bible_databases CSV files."""
    targets = {
        "Psalms": "01_psalterium.txt",
        "Genesis": "02_genesis.txt",
        "John": "03_ioannes.txt",
        "Song of Solomon": "04_canticum.txt",
        "Proverbs": "05_proverbia.txt",
        "Revelation": "06_apocalypsis.txt",
    }
    for csv_path in sorted(payload_dir.glob("*.csv")):
        prefix = csv_path.stem.lower()
        books = defaultdict(list)
        with csv_path.open("r", encoding="utf-8", errors="ignore") as f:
            reader = csv.DictReader(f)
            for row in reader:
                b = row.get("Book") or row.get("book") or row.get("book_id") or ""
                t = row.get("Text") or row.get("text") or ""
                if b and t:
                    books[b].append(t)
        if not books:
            continue

        all_verses = [v for vs in books.values() for v in vs]
        Path(payload_dir, f"{prefix}_00_all.txt").write_text("\n".join(all_verses), encoding="utf-8")

        for key, fname in targets.items():
            for bname, verses in books.items():
                if key.lower() == bname.lower() or key.lower() in bname.lower():
                    out_file = payload_dir / f"{prefix}_{fname}"
                    out_file.write_text("\n".join(verses), encoding="utf-8")
                    break

def build_text_syntax_profile(words: list[str], top_k: int = 100) -> dict | None:
    """Build an objective distributional profile of a text, following analyze_address_grammar.py."""
    word_cnt = Counter(words)
    tot_words = len(words)
    if tot_words < 200:
        return None

    h1 = -sum((c / tot_words) * math.log2(c / tot_words) for c in word_cnt.values())
    lines = [words[i:i+8] for i in range(0, len(words), 8)]

    pos_cnt = defaultdict(Counter)
    bigrams = Counter()
    out_nb = defaultdict(Counter)
    in_nb = defaultdict(Counter)

    for line in lines:
        n = len(line)
        for i, w in enumerate(line):
            if i == 0:
                pos_cnt[w]["START"] += 1
            elif i == n - 1:
                pos_cnt[w]["END"] += 1
            else:
                pos_cnt[w]["MID"] += 1
            if i < n - 1:
                nxt = line[i + 1]
                bigrams[(w, nxt)] += 1
                out_nb[w][nxt] += 1
                in_nb[nxt][w] += 1

    asym_pairs = 0
    checked_pairs = 0
    for (a, b), c_ab in bigrams.items():
        if c_ab >= 3:
            checked_pairs += 1
            c_ba = bigrams.get((b, a), 0)
            if max(c_ab, c_ba) / max(1, min(c_ab, c_ba)) >= 3.0:
                asym_pairs += 1
    asym_ratio = asym_pairs / max(1, checked_pairs)

    top100 = [w for w, _ in word_cnt.most_common(top_k)]
    role_counts = Counter()
    zipf_curve = []

    for w in top100:
        tot = word_cnt[w]
        zipf_curve.append(tot / tot_words)
        ps = pos_cnt[w]["START"] / tot
        pe = pos_cnt[w]["END"] / tot
        out_tot = sum(out_nb[w].values()) or 1
        in_tot = sum(in_nb[w].values()) or 1
        oe = -sum((c / out_tot) * math.log2(c / out_tot) for c in out_nb[w].values())
        ie = -sum((c / in_tot) * math.log2(c / in_tot) for c in in_nb[w].values())

        if ps >= 0.28 and pe < 0.08:
            role_counts["INITIATOR"] += 1
        elif pe >= 0.22 and ps < 0.12:
            role_counts["TERMINATOR"] += 1
        elif oe > 5.0 and ie > 5.0:
            role_counts["CORE_FUNCTIONAL"] += 1
        else:
            role_counts["CONTENT_NOMINAL"] += 1

    return {
        "total_words": tot_words,
        "unique_words": len(word_cnt),
        "entropy_h1": round(h1, 4),
        "asymmetry_ratio": round(asym_ratio, 4),
        "roles": dict(role_counts),
        "zipf_top20": zipf_curve[:20],
        "top15_words": [w for w, _ in word_cnt.most_common(15)]
    }

def score_similarity(voynich_graph: dict, cand: dict) -> float:
    ent_score = max(0.0, 1.0 - abs(cand["entropy_h1"] - 9.0677) / 4.0)
    v_asym = voynich_graph.get("directed_asymmetry_ratio", 0.9857)
    asym_score = max(0.0, 1.0 - abs(cand["asymmetry_ratio"] - v_asym) / 0.5)
    v_roles = {"CONTENT_NOMINAL": 78, "INITIATOR": 9, "CORE_FUNCTIONAL": 8, "TERMINATOR": 5}
    role_err = sum(abs(cand["roles"].get(k, 0) - v_roles[k]) for k in v_roles) / 200.0
    role_score = max(0.0, 1.0 - role_err)
    top20_mass = sum(cand["zipf_top20"])
    zipf_score = max(0.0, 1.0 - abs(top20_mass - 0.165) / 0.20)
    return round((0.30 * ent_score + 0.25 * asym_score + 0.25 * role_score + 0.20 * zipf_score) * 100.0, 2)

def main():
    graph_path = Path("docs/address_syntax_graph.json")
    if not graph_path.exists():
        print("Error: docs/address_syntax_graph.json was not found. Run analyze_address_grammar.py first.")
        sys.exit(1)

    voynich_graph = json.loads(graph_path.read_text(encoding="utf-8"))
    payload_dir = Path("payload")
    payload_dir.mkdir(exist_ok=True)

    unpack_csv_bibles(payload_dir)

    txt_files = sorted(payload_dir.glob("*.txt"))
    if not txt_files:
        print("The payload/ directory is empty.")
        sys.exit(0)

    report_lines = [
        f"=== COMPARING THE VOYNICH ADDRESS GRAPH WITH CANONICAL TEXTS ({len(txt_files)} books) ===\n"
    ]
    results = []
    for fp in txt_files:
        raw = fp.read_text(encoding="utf-8", errors="ignore")
        words = normalize_latin_15c(raw)
        prof = build_text_syntax_profile(words)
        if not prof:
            continue
        sim = score_similarity(voynich_graph, prof)
        results.append((sim, fp.name, prof))

    results.sort(reverse=True, key=lambda x: x[0])
    for sim, name, prof in results:
        block = (
            f"Candidate: {name:34s} | Similarity: {sim:5.2f}%\n"
            f"  Words: {prof['total_words']} (unique: {prof['unique_words']}) | H1={prof['entropy_h1']} | Asymmetry={prof['asymmetry_ratio']*100:.1f}%\n"
            f"  Top-100 roles: {prof['roles']}\n"
            f"  Top 10 forms (15th-century orthography): {', '.join(prof['top15_words'][:10])}\n"
        )
        report_lines.append(block)

    out_text = "\n".join(report_lines)
    Path("docs/keybook_match_report.txt").write_text(out_text, encoding="utf-8")
    print(out_text)

if __name__ == "__main__":
    main()
