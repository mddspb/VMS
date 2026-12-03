import re
import sys
from pathlib import Path
from RosetteVolvelleCodec import RosetteVolvelleCodec

def test_key_driven_decoding(corpus_path: Path):
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    for target_folio, best_shift in (("f49v", 3), ("f66r", 1)):
        margins = []
        text_lines = []
        with corpus_path.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                m = line_pattern.match(line)
                if not m:
                    continue
                folio, locus, trans, raw = m.groups()
                if folio != target_folio or (trans and trans != "H"):
                    continue

                clean = re.sub(r"\{[^}]*\}", "", raw)
                clean = re.sub(r"<[^>]*>", "", clean)
                clean = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean)
                clean = re.sub(r"[.,]+", " ", clean)
                words = [w.lower() for w in re.findall(r"[a-zA-Z]+", clean)]
                if not words:
                    continue

                if "L0" in locus and len(words) == 1 and len(words[0]) <= 2:
                    margins.append(words[0])
                elif "P" in locus:
                    text_lines.append(words)

        # Режим A: обычный сброс в 0
        codec_base = RosetteVolvelleCodec(use_rosette_graph=True)
        # Режим B: начальная установка по маргинальному ключу
        codec_keyed = RosetteVolvelleCodec(use_rosette_graph=True)

        base_ok = base_skip = 0
        key_ok = key_skip = 0

        for idx, m_key in enumerate(margins):
            t_idx = idx + best_shift
            if not (0 <= t_idx < len(text_lines)):
                continue
            words = text_lines[t_idx]

            # Режим A
            codec_base.reset_full(stopper_idx=0, to_center=True)
            for w_i, w in enumerate(words):
                try:
                    res = codec_base.decode_word(w, is_new_entry=(w_i == 0), is_line_end=(w_i == len(words) - 1))
                    base_ok += 1
                    base_skip += len(res.get("skipped", []))
                except ValueError:
                    pass

            # Режим B: сначала прокручиваем машину маргинальным ключом m_key
            codec_keyed.reset_full(stopper_idx=0, to_center=True)
            try:
                codec_keyed.decode_word(m_key, is_new_entry=True, is_line_end=False)
            except ValueError:
                pass
            for w_i, w in enumerate(words):
                try:
                    res = codec_keyed.decode_word(w, is_new_entry=False, is_line_end=(w_i == len(words) - 1))
                    key_ok += 1
                    key_skip += len(res.get("skipped", []))
                except ValueError:
                    pass

        print(f"=== КАЛИБРОВКА ПО МАРГИНАЛЬНОЙ КОЛОНКЕ НА {target_folio} (сдвиг +{best_shift}) ===")
        print(f"  Без ключа (сброс в 0):        разобрано слов = {base_ok:3d} | пропущено букв = {base_skip:3d}")
        print(f"  С ключом писца с поля (m_key): разобрано слов = {key_ok:3d} | пропущено букв = {key_skip:3d}\n")

if __name__ == "__main__":
    arg_path = next(iter(sys.argv[1:]), "voynich_corpus.txt")
    test_key_driven_decoding(Path(arg_path))
