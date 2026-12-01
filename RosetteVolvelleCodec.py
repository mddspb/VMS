import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


class RosetteVolvelleCodec:
    """
    Чистый кодек: Розетка (f85r-f86v) -> Вольвелла (f57v).
    Управляющие сигналы по реальной разметке ZL3b-n.txt (IVTFF 2.0):
    - Полный сброс (0° / Север): длинная виселица в начале абзаца (<%> или ,@P)
    - Мягкий сдвиг (щелчок +1 стопор): маркер конца блока/мысли <$>
    - Перевод каретки (выравнивание на границу стопора): финальная 'm' в конце строки
    - Обычный ход (+1 шаг): каждое слово (межсловные точки '.' и ',' — это пробелы)
    """

    def __init__(self):
        # --- РОЗЕТКА: перестановка, 9 x 3 x 8 = 216 узлов ---
        self.RING_2_BUS = {
            'k': 0, 'kch': 0, 'ksh': 0, 'kd': 0,
            't': 1, 'tch': 1, 'tsh': 1, 'td': 1,
            'p': 2, 'pch': 2, 'psh': 2, 'pd': 2,
            'f': 3, 'fch': 3, 'fsh': 3, 'fd': 3,
            'cph': 4, 'cth': 4, 'ckh': 4, 'cfh': 4, 'd': 4,
            'ch': 5, 'sh': 5, 'chckh': 5, 'chcth': 5, 'chcph': 5, 'chcfh': 5,
            'shckh': 5, 'shcth': 5, 'shcph': 5, 'shcfh': 5,
            'chk': 5, 'cht': 5, 'chp': 5, 'chf': 5, 'chd': 5, 'shd': 5,
            'l': 6, 'lk': 6, 'lt': 6, 'lp': 6, 'lf': 6, 'lch': 6, 'lsh': 6,
            'r': 7, 'rk': 7, 'rt': 7, 'rch': 7, 'rsh': 7,
            's': 8, 'sk': 8, 'st': 8, 'sch': 8, 'ssh': 8,
            '': 0, 'checkh': 5, 'checth': 5, 'sheckh': 5, 'shecth': 5, 'chockh': 5, 'chocth': 5, 'ched': 5, 'shed': 5,
        }

        # 3 базовые зоны (9 * 3 * 8 = 216) + все гласные связки корпуса
        self.RING_3_ZONE = {
            'a': 0, 'o': 0, 'ar': 0, 'al': 0, 'ol': 0, 'or': 0,
            'ai': 0, 'oi': 0, 'oa': 0, 'ao': 0, 'air': 0, 'oir': 0,
            'e': 1, 'ee': 1, 'eee': 1, 'y': 1,
            'eo': 1, 'ea': 1, 'eeo': 1, 'eea': 1, 'oe': 1, 'ey': 1, 'eey': 1,
            '': 2,
        }

        # 8 индексов (0..7). Финальный управляющий символ 'm' исключен.
        self.RING_4_INDEX = {
            'ai': 0, 'a': 0, 'r': 0, 'or': 0, 'ar': 0, 'er': 0, 'eer': 0,
            'l': 1, 'ol': 1, 'al': 1, 'el': 1, 'eel': 1,
            'n': 2, 'in': 2, 'iin': 2, 'iiin': 2,
            'ain': 3, 'aiin': 3, 'aiiin': 3, 'oiin': 3, 'eiin': 3,
            'y': 4, 'oy': 4, 'ay': 4, 'ey': 4, 'eey': 4, 'ky': 4, 'ty': 4, 'py': 4, 'fy': 4,
            'dy': 5, 'edy': 5, 'eedy': 5, 'ody': 5, 'ady': 5, 'chdy': 5, 'shdy': 5,
            'ly': 6, 'oly': 6, 'aly': 6, 'ely': 6, 'eely': 6,
            'ry': 7, 'ory': 7, 'ary': 7, 'ery': 7, 's': 7, 'os': 7, 'es': 7, 'ees': 7, 'o': 7,
        }

        # --- ВОЛЬВЕЛЛА: входные префиксы (mod 8) ---
        self.RING_1_ENTRY = {
            '': 0,
            'o': 1, 'ol': 1, 'or': 1, 'al': 1, 'ar': 1,
            'qo': 2, 'qol': 2, 'qor': 2,
            'q': 3, 'qa': 3, 'qe': 3,
            'd': 4, 'da': 4, 'do': 4,
            'y': 5, 'yk': 5, 'yt': 5, 'yp': 5, 'yf': 5,
            'so': 6, 'l': 6,
            'to': 7, 'r': 7,
        }

        self.SHORT_GALLOWS = {'k', 't', 'p', 'f', 'cph', 'cth', 'ckh', 'cfh'}

        self.STOPPERS = [
            {'name': 'N_male_V', 'arms': 'V', 'angle': 0},
            {'name': 'W_female_45', 'arms': 'one_45', 'angle': 90},
            {'name': 'S_female_V', 'arms': 'V', 'angle': 180},
            {'name': 'E_male_ball', 'arms': 'ball', 'angle': 270},
        ]
        self.STOPPER_PERIOD = 17

        self._step_counter = 0
        self._stopper_index = 0

        self.REV_R1 = {0: '', 1: 'o', 2: 'qo', 3: 'q', 4: 'd', 5: 'y', 6: 'so', 7: 'to'}
        self.REV_R2 = {0: 'k', 1: 't', 2: 'p', 3: 'f', 4: 'cph', 5: 'ch', 6: 'l', 7: 'r', 8: 's'}
        self.REV_R3 = {0: 'a', 1: 'e', 2: ''}
        self.REV_R4 = {0: 'r', 1: 'l', 2: 'in', 3: 'aiin', 4: 'y', 5: 'dy', 6: 'ly', 7: 'ry'}





    # ---------- УПРАВЛЕНИЕ: три уровня сброса ----------

    def reset_full(self):
        """Полный сброс на Север (0°): длинная виселица в начале абзаца."""
        self._step_counter = 0
        self._stopper_index = 0

    def shift_soft(self):
        """Мягкий сдвиг на маркере конца блока <$>: щелчок на следующий стопор."""
        self._stopper_index = (self._stopper_index + 1) % 4
        self._step_counter = (self._step_counter // self.STOPPER_PERIOD + 1) * self.STOPPER_PERIOD

    def line_reset(self):
        """Перевод каретки по финальному 'm': выравнивание на границу ближайшего стопора."""
        if self._step_counter % self.STOPPER_PERIOD != 0:
            self._step_counter = (self._step_counter // self.STOPPER_PERIOD + 1) * self.STOPPER_PERIOD
            self._stopper_index = (self._stopper_index + 1) % 4

    def reset(self):
        self.reset_full()

    # ---------- ЭТАП 1: РОЗЕТКА ----------

    def rosette_permute(self, word: str) -> dict:
        w = word.lower().strip()
        r2 = 0
        for r in sorted(self.RING_2_BUS.keys(), key=len, reverse=True):
            if r and w.startswith(r):
                r2 = self.RING_2_BUS[r]
                w = w[len(r):]
                break

        r4 = 0
        for u in sorted(self.RING_4_INDEX.keys(), key=len, reverse=True):
            if u and w.endswith(u):
                r4 = self.RING_4_INDEX[u]
                w = w[:-len(u)]
                break

        if w in self.RING_3_ZONE:
            r3 = self.RING_3_ZONE[w]
        elif w == '':
            r3 = self.RING_3_ZONE['']
        else:
            raise ValueError(f"Розетка: неизвестная зона '{w}' в слове '{word}'")

        base_node_id = (r2 * 24 + r3 * 8 + r4) % 216
        return {'r2': r2, 'r3': r3, 'r4': r4, 'node_id': base_node_id}

    # ---------- ЭТАП 2: ВОЛЬВЕЛЛА ----------

    def volvelle_shift(self, base_node_id: int, prefix: str) -> dict:
        r1 = 0
        matched = ''
        for p in sorted(self.RING_1_ENTRY.keys(), key=len, reverse=True):
            if p and prefix.startswith(p):
                r1 = self.RING_1_ENTRY[p]
                matched = p
                break

        stopper = self.STOPPERS[self._stopper_index]
        shift = (r1 + self._stopper_index) % 8
        shifted_node_id = (base_node_id + shift * 27) % 216

        self._step_counter += 1
        if self._step_counter % self.STOPPER_PERIOD == 0:
            self._stopper_index = (self._stopper_index + 1) % 4

        return {
            'prefix_mod': r1,
            'prefix_matched': matched,
            'stopper': stopper['name'],
            'stopper_index': self._stopper_index,
            'step': self._step_counter,
            'shift': shift,
            'base_node_id': base_node_id,
            'node_id': shifted_node_id,
            'label': f"VALVA_{shifted_node_id:03d}" if r1 in (0, 1) else f"VALVA_{shifted_node_id:03d}[M{r1}]",
        }

    # ---------- ПОЛНЫЙ ПРОХОД (ДЕКОДИРОВАНИЕ) ----------

    def decode_word(
        self,
        word: str,
        is_new_entry: bool = False,
        is_long_gallows: bool = False,
        is_line_end: bool = False,
    ) -> dict:
        raw = word.lower().strip()
        was_reset = False
        had_line_m = False

        if is_new_entry and is_long_gallows:
            self.reset_full()
            was_reset = True

        # Управляющий сигнал 'm' в конце любого слова (конец строки или разрыв перед рисунком)
        payload = raw
        if payload.endswith('m') and len(payload) > 1:
            payload = payload[:-1]
            had_line_m = True
        elif payload == 'm':
            self.line_reset()
            return {
                'word': raw,
                'payload': '',
                'code': '',
                'prefix_mod': 0,
                'node_id': None,
                'base_node_id': None,
                'stopper': '',
                'step': self._step_counter,
                'label': '[m]',
                'was_reset': False,
                'had_line_m': True,
                'is_control': True,
            }

        w = payload
        prefix = ''
        for p in sorted(self.RING_1_ENTRY.keys(), key=len, reverse=True):
            if p and w.startswith(p) and len(w) > len(p):
                prefix = p
                w = w[len(p):]
                break

        rosette = self.rosette_permute(w)
        volvelle = self.volvelle_shift(rosette['node_id'], prefix)

        if had_line_m:
            self.line_reset()

        return {
            'word': raw,
            'payload': payload,
            'code': f"{volvelle['prefix_mod']}.{rosette['r2']}.{rosette['r3']}.{rosette['r4']}",
            'prefix_mod': volvelle['prefix_mod'],
            'node_id': volvelle['node_id'],
            'base_node_id': rosette['node_id'],
            'stopper': volvelle['stopper'],
            'step': volvelle['step'],
            'label': volvelle['label'],
            'was_reset': was_reset,
            'had_line_m': had_line_m,
            'is_control': False,
        }

    # ---------- ОБРАТНОЕ ПРЕОБРАЗОВАНИЕ (БИЕКЦИЯ) ----------

    def encode_node(self, target_node_id: int, prefix_mod: int = 1, stateful: bool = True) -> str:
        """
        stateful=True: учитывает текущий стопор вольвеллы и двигает счетчик (строгая биекция с decode_word).
        stateful=False: статическая форма слова без учета динамического сдвига вольвеллы.
        """
        if stateful:
            shift = (prefix_mod + self._stopper_index) % 8
            base_node_id = (target_node_id - shift * 27) % 216
            self._step_counter += 1
            if self._step_counter % self.STOPPER_PERIOD == 0:
                self._stopper_index = (self._stopper_index + 1) % 4
        else:
            base_node_id = target_node_id % 216

        r2 = (base_node_id // 24) % 9
        rem = base_node_id % 24
        r3 = rem // 8
        r4 = rem % 8
        return f"{self.REV_R1.get(prefix_mod, 'o')}{self.REV_R2[r2]}{self.REV_R3[r3]}{self.REV_R4[r4]}"

    def export_js_config(self, out_path: Path):
        config = {
            "RING_1_ENTRY": self.RING_1_ENTRY,
            "RING_2_BUS": self.RING_2_BUS,
            "RING_3_ZONE": self.RING_3_ZONE,
            "RING_4_INDEX": self.RING_4_INDEX,
            "SHORT_GALLOWS": sorted(self.SHORT_GALLOWS),
            "STOPPERS": self.STOPPERS,
            "STOPPER_PERIOD": self.STOPPER_PERIOD,
            "REV_R1": self.REV_R1,
            "REV_R2": self.REV_R2,
            "REV_R3": self.REV_R3,
            "REV_R4": self.REV_R4,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)


# ---------- ПАРСЕР КОРПУСА ZL3b-n.txt (IVTFF 2.0) ----------

def analyze_corpus(corpus_path: Path):
    codec = RosetteVolvelleCodec()
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    balneo_valves = Counter()
    zodiac_nodes = Counter()
    balneo_by_folio = defaultdict(list)
    total_words = 0
    total_full_resets = 0
    total_soft_shifts = 0
    total_line_resets = 0
    skipped_word_counts = Counter()

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f_in,          Path("decoded_manuscript.txt").open("w", encoding="utf-8") as f_out:

        f_out.write("=== VOYNICH ROSETTE -> VOLVELLE CODE STREAM ===\n")
        f_out.write("=== Полный сброс (0°) = длинная виселица в начале абзаца (<%> / ,@P) ===\n")
        f_out.write("=== Мягкий сдвиг (+1 стопор) = маркер конца блока <$> ===\n")
        f_out.write("=== Перевод каретки (граница стопора) = финальная 'm' ===\n")

        for line in f_in:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            match = line_pattern.match(line)
            if not match:
                continue

            folio, locus, transcriber, raw_text = match.groups()
            if transcriber and transcriber not in ("H", "U", "T"):
                continue

            # 1. Детекторы границ абзаца и конца мысли в ZL3b-n.txt
            is_paragraph_start = (",@P" in locus) or ("<%>" in raw_text)
            has_end_of_thought = ("<$>" in raw_text)

            # 2. Очистка разметки IVTFF 2.0 (межсловные '.' и ',' превращаются в пробелы)
            clean_text = re.sub(r"\{[^}]*\}", "", raw_text)                  # комментарии {...}
            clean_text = re.sub(r"<[^>]*>", "", clean_text)                   # теги <%>, <$>, <!@254;>
            clean_text = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean_text)   # [cth:oto] -> cth
            clean_text = re.sub(r"[.,]+", " ", clean_text)                    # межсловные пробелы '.' и ','

            words = re.findall(r"[a-zA-Z]+", clean_text)
            if not words:
                continue

            folio_num = int(re.search(r"\d+", folio).group())
            is_label = any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L"))

            decoded_line = []
            word_index_in_line = 0
            last_idx = len(words) - 1

            for idx, tok in enumerate(words):
                is_new_entry = is_paragraph_start and (word_index_in_line == 0)
                is_line_end = (idx == last_idx)

                starts_with_gallows = any(
                    tok.lower().startswith(g) or
                    any(tok.lower().startswith(p + g) for p in ('o', 'qo', 'q', 'd', 'y'))
                    for g in ('k', 't', 'p', 'f', 'cph', 'cth', 'ckh', 'cfh')
                )
                is_long_gallows = is_new_entry and starts_with_gallows and len(tok) > 3

                try:
                    dec = codec.decode_word(
                        tok,
                        is_new_entry=is_new_entry,
                        is_long_gallows=is_long_gallows,
                        is_line_end=is_line_end,
                    )
                except ValueError:
                    skipped_word_counts[tok.lower()] += 1
                    continue

                if dec.get('is_control'):
                    decoded_line.append("[m]")
                    total_line_resets += 1
                    continue

                if dec['is_control']:
                    decoded_line.append("[m]")
                    total_line_resets += 1
                    continue

                total_words += 1
                word_index_in_line += 1
                if dec['was_reset']:
                    total_full_resets += 1

                token_str = f"{dec['payload']}({dec['label']}:{dec['stopper']})"
                if dec['had_line_m']:
                    token_str += " [m]"
                    total_line_resets += 1
                decoded_line.append(token_str)

                if is_label:
                    if 75 <= folio_num <= 84:
                        balneo_valves[dec['node_id']] += 1
                        balneo_by_folio[folio].append({
                            "locus": locus,
                            "word": tok,
                            "payload": dec['payload'],
                            "code": dec['code'],
                            "valve_id": dec['label'],
                            "stopper": dec['stopper'],
                        })
                    elif 67 <= folio_num <= 73:
                        zodiac_nodes[dec['node_id']] += 1

            # Мягкий сдвиг при маркере конца блока <$>
            if has_end_of_thought:
                codec.shift_soft()
                total_soft_shifts += 1
                decoded_line.append("[$]")

            f_out.write(f"[{folio}.{locus}] {' '.join(decoded_line)}\n")

    total_skipped_words = sum(skipped_word_counts.values())
    shared_node_ids = sorted(set(balneo_valves.keys()) & set(zodiac_nodes.keys()))

    report = {
        "total_words_processed": total_words,
        "skipped_unknown_zones": total_skipped_words,
        "unique_skipped_words": len(skipped_word_counts),
        "most_common_skipped_words": [
            {"word": word, "count": count}
            for word, count in skipped_word_counts.most_common(50)
        ],
        "total_full_resets_long_gallows": total_full_resets,
        "total_soft_shifts_on_end_marker": total_soft_shifts,
        "total_line_resets_on_m": total_line_resets,
        "unique_valve_ids_in_basins": len(balneo_valves),
        "unique_node_ids_in_zodiac": len(zodiac_nodes),
        "shared_valve_ids_between_basins_and_zodiac": [
            {
                "node_id": nid,
                "valve_code": f"VALVA_{nid:03d}",
                "canonical_word": codec.encode_node(nid, prefix_mod=1, stateful=False),
                "count_in_basins": balneo_valves[nid],
                "count_in_zodiac": zodiac_nodes[nid],
            }
            for nid in shared_node_ids
        ],
        "basins_valves_by_folio": dict(balneo_by_folio),
    }

    out_reg = Path("docs/valves_registry.json")
    out_reg.parent.mkdir(parents=True, exist_ok=True)
    with out_reg.open("w", encoding="utf-8") as f_rep:
        json.dump(report, f_rep, ensure_ascii=False, indent=2)

    codec.export_js_config(Path("docs/codec_tables.json"))
    print(
        f"Готово! Слов: {total_words} (пропущено: {total_skipped_words}). "
        f"Полных сбросов: {total_full_resets}. Сдвигов на <$>: {total_soft_shifts}. "
        f"Переводов строки на 'm': {total_line_resets}. Совпадающих узлов: {len(shared_node_ids)}"
    )


if __name__ == "__main__":
    input_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    analyze_corpus(input_file)