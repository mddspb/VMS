import re
import sys
from collections import defaultdict
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

def inspect_f69r_and_f76r(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    f69_lines = []
    f76_lines = []

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            m = line_pattern.match(line)
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue

            clean = re.sub(r"\{[^}]*\}", "", raw)
            clean = re.sub(r"<[^>]*>", "", clean)
            clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
            clean = re.sub(r"[.,]+", " ", clean)
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
            if not words:
                continue

            if folio == "f69r":
                f69_lines.append((locus, words))
            elif folio == "f76r":
                f76_lines.append((locus, words))

    print("=== 1. ПОЛНАЯ ШКАЛА МЕТОК НА ЛИСТЕ f69r ===")
    for loc, words in f69_lines:
        if "L" in loc:
            w_str = " ".join(words)
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(words[0], is_new_entry=True, is_line_end=True)
                code = dec.get("code") or "?"
            except ValueError:
                code = "?"
            print(f"  {loc:10s} | {w_str:20s} | код={code}")

    print("\n=== 2. МАРГИНАЛЬНЫЕ МЕТКИ (*L0) И НАЧАЛА АБЗАЦЕВ НА ЛИСТЕ f76r ===")
    for idx, (loc, words) in enumerate(f76_lines):
        if "L" in loc or "@P" in loc or "+P" in loc:
            w_str = " ".join(words[:5])
            codec.reset_full(stopper_idx=0, to_center=True)
            try:
                dec = codec.decode_word(words[0], is_new_entry=True, is_line_end=True)
                code = dec.get("code") or "?"
            except ValueError:
                code = "?"
            marker = "<<< МЕТКА НА ПОЛЕ" if "L" in loc else ""
            print(f"  стр.{idx+1:2d} ({loc:10s}) | {w_str:35s} | код={code:8s} {marker}")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    inspect_f69r_and_f76r(Path(arg_path))
