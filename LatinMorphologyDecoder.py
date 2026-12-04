import json
import re
import sys
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec


class LatinMorphologyCodec:
    """
    Высокоуровневый морфологический декодер поверх RosetteVolvelleCodec.
    Преобразует координаты узлов (r1, r2, r3, r4) в согласованные латинские словоформы
    через откалиброванное наборное поле 9 розеток x 8 секторов (docs/calibrated_grid_72.json).
    """

    def __init__(self, grid_path: str = "docs/calibrated_grid_72.json", use_rosette_graph: bool = True):
        self.base_codec = RosetteVolvelleCodec(use_rosette_graph=use_rosette_graph)
        data = json.loads(Path(grid_path).read_text(encoding="utf-8"))
        self.r3_shift = int(data.get("r3_shift", 0))
        self.r1_mult = int(data.get("r1_mult", 0))
        self.grid_72 = [None] * 72
        for cell in data["grid_72"]:
            self.grid_72[int(cell["cell"])] = cell

    def reset_full(self, stopper_idx: int = 0, to_center: bool = True):
        self.base_codec.reset_full(stopper_idx=stopper_idx, to_center=to_center)

    def decode_word_morph(self, word: str, is_new_entry: bool = False, is_line_end: bool = False) -> dict:
        res = self.base_codec.decode_word(word, is_new_entry=is_new_entry, is_line_end=is_line_end)
        if res.get("node_id") is None:
            res["latin_word"] = None
            res["latin_stem"] = None
            res["latin_pos"] = None
            res["latin_tag"] = None
            return res

        r1, r2, r3, r4 = (int(x) for x in res["code"].split("."))
        eff_r2 = (r2 + r3 * self.r3_shift) % 9
        eff_r4 = (r4 + r3) % 8
        eff_r1 = (r1 + r3 * self.r1_mult) % 8

        cell = self.grid_72[eff_r2 * 8 + eff_r4]
        res["latin_word"] = cell["forms"][eff_r1]
        res["latin_stem"] = cell["stem"]
        res["latin_pos"] = cell["pos"]
        res["latin_tag"] = cell["tags"][eff_r1]
        res["grid_cell"] = f"R{eff_r2}.S{eff_r4}"
        return res


def validate_pools_and_zodiac(corpus_path: str = "voynich_corpus.txt"):
    codec = LatinMorphologyCodec()
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    pools_lines = []
    zodiac_lines = []

    with Path(corpus_path).open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = line_pattern.match(line.strip())
            if not m:
                continue
            folio, locus, trans, raw = m.groups()
            if trans and trans != "H":
                continue
            clean = re.sub(
                r"[.,]+", " ",
                re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", re.sub(r"<[^>]*>|\{[^}]*\}", "", raw))
            )
            words = re.findall(r"[a-zA-Z]+", clean)
            if not words:
                continue

            decoded_tokens = []
            for idx, w in enumerate(words):
                if idx == 0:
                    codec.reset_full(stopper_idx=0, to_center=True)
                try:
                    d = codec.decode_word_morph(w, is_new_entry=(idx == 0), is_line_end=(idx == len(words) - 1))
                except ValueError:
                    continue
                if d["latin_word"]:
                    decoded_tokens.append(d)

            if not decoded_tokens:
                continue

            if folio == "f75v":
                pools_lines.append((locus, decoded_tokens))
            elif folio == "f70v2":
                zodiac_lines.append((locus, decoded_tokens))

    print("=== ВАЛИДАЦИЯ МОРФОЛОГИЧЕСКОГО КОДЕКА: БАССЕЙНЫ (f75v) ===")
    for locus, toks in pools_lines[:24]:
        lat = " ".join(t["latin_word"] for t in toks)
        orig = " ".join(t["word"] for t in toks)
        tags = " ".join(f"{t['latin_word']}({t['latin_tag']})" for t in toks)
        print(f"  [{locus:6s}] {lat:36s} | разбор: {tags} <- ({orig})")

    print("\n=== ВАЛИДАЦИЯ МОРФОЛОГИЧЕСКОГО КОДЕКА: НИМФЫ ЗОДИАКА (f70v2) ===")
    for locus, toks in zodiac_lines[:20]:
        lat = " ".join(t["latin_word"] for t in toks)
        orig = " ".join(t["word"] for t in toks)
        tags = " ".join(f"{t['latin_word']}({t['latin_tag']})" for t in toks)
        print(f"  [{locus:6s}] {lat:36s} | разбор: {tags} <- ({orig})")


if __name__ == "__main__":
    c_path = sys.argv[1] if len(sys.argv) > 1 else "voynich_corpus.txt"
    validate_pools_and_zodiac(c_path)
