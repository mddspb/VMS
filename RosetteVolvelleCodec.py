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
        # --- РОЗЕТКА: строгая каноническая матрица 9 x 3 x 8 = 216 узлов ---
        self.RING_2_BUS = {
            'k': 0, 'chk': 0, 'shk': 0,
            't': 1, 'cht': 1, 'sht': 1,
            'p': 2, 'chp': 2, 'shp': 2,
            'f': 3, 'chf': 3, 'shf': 3,
            'cph': 4, 'cth': 4, 'ckh': 4, 'cfh': 4,
            'chckh': 4, 'chcth': 4, 'chcph': 4, 'chcfh': 4,
            'shckh': 4, 'shcth': 4, 'shcph': 4, 'shcfh': 4,
            'ch': 5, 'sh': 5,
            'l': 6, 'ol': 6,
            'r': 7, 'or': 7,
            's': 8, 'd': 8, 'chd': 8, 'shd': 8,
            '': 0,
        }

        # 3 концентрические зоны: o/a-кольцо (0), e-кольцо (1), прямое/i-кольцо (2)
        self.RING_3_ZONE = {
            'a': 0, 'o': 0, 'eo': 0, 'eeo': 0, 'ea': 0, 'oa': 0, 'ao': 0,
            'e': 1, 'ee': 1, 'eee': 1, 'ei': 1, 'eei': 1,
            '': 2, 'i': 2, 'ii': 2, 'ai': 2, 'aai': 2, 'oi': 2, 'oo': 2,
        }

        # 8 строгих секторных индексов (0..7)
        self.RING_4_INDEX = {
            'r': 0, 'or': 0, 'ar': 0, 'ir': 0, 'air': 0, 'aiir': 0,
            'l': 1, 'ol': 1, 'al': 1, 'il': 1, 'ail': 1, 'aiil': 1,
            'n': 2, 'in': 2, 'iin': 2, 'iiin': 2, 'on': 2, 'an': 2,
            'ain': 3, 'aiin': 3, 'aiiin': 3, 'oin': 3, 'oiin': 3,
            'y': 4, 'ey': 4, 'eey': 4, 'oy': 4, 'ay': 4, 'chy': 4, 'shy': 4, 'ky': 4, 'ty': 4,
            'dy': 5, 'edy': 5, 'eedy': 5, 'ody': 5, 'ady': 5, 'chdy': 5, 'shdy': 5, 'kdy': 5, 'tdy': 5,
            'ly': 6, 'oly': 6, 'aly': 6, 'ely': 6,
            'ry': 7, 'ory': 7, 'ary': 7, 'ery': 7, 's': 7, 'os': 7, 'es': 7, 'as': 7,
        }

        # --- ВОЛЬВЕЛЛА: 8 строгих входных каналов (mod 8) ---
        self.RING_1_ENTRY = {
            '': 0,
            'o': 1, 'ol': 1, 'or': 1,
            'qo': 2, 'qol': 2, 'qor': 2,
            'q': 3, 'qa': 3, 'qe': 3,
            'd': 4, 'da': 4, 'do': 4, 'de': 4,
            'y': 5, 'yo': 5, 'ya': 5, 'yt': 5, 'yk': 5,
            'so': 6, 'sa': 6, 'l': 6, 'al': 6, 'ar': 6,
            'to': 7, 'ta': 7, 'po': 7, 'fo': 7,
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
        if w in self.RING_3_ZONE:
            r3 = self.RING_3_ZONE[w]
            return {'r2': 0, 'r3': r3, 'r4': 0, 'node_id': (r3 * 8) % 216}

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
        is_nomenclator: bool = False,
        nomenclator_fixed_stopper: int = 0,
    ) -> dict:
        raw = word.lower().strip()
        was_reset = False
        had_line_m = False

        if is_new_entry and is_long_gallows:
            self.reset_full()
            was_reset = True

        # Управляющий сигнал 'm' в конце любого слова
        payload = raw
        if payload.endswith('m') and len(payload) > 1:
            payload = payload[:-1]
            had_line_m = True
        elif payload == 'm':
            if not is_nomenclator:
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
                'is_nomenclator': is_nomenclator,
            }

        # Если это номенклатор (подпись чертежа или имя собственное в тексте):
        # НЕ сдвигаем общий итератор _step_counter и используем фиксированный ключ (стопор)
        if is_nomenclator:
            current_step = self._step_counter
            current_stopper_idx = nomenclator_fixed_stopper
            stopper = self.STOPPERS[current_stopper_idx]
        else:
            current_step = self._step_counter
            current_stopper_idx = self._stopper_index
            stopper = self.STOPPERS[current_stopper_idx]

            self._step_counter += 1
            if self._step_counter % self.STOPPER_PERIOD == 0:
                self._stopper_index = (self._stopper_index + 1) % len(self.STOPPERS)

            if had_line_m:
                self.line_reset()

        # Разбор префикса R1 и перестановка на Розетке
        w = payload
        prefix = ''
        for p in sorted(self.RING_1_ENTRY.keys(), key=len, reverse=True):
            if p and w.startswith(p) and len(w) > len(p):
                prefix = p
                w = w[len(p):]
                break

        rosette = self.rosette_permute(w)

        r1 = self.RING_1_ENTRY.get(prefix, 0) if prefix else 0
        shift = (r1 + current_stopper_idx) % 8
        final_node_id = (rosette['node_id'] + shift * 27) % 216
        tag_nom = "[NOM]" if is_nomenclator else ""
        label = (
            f"VALVA_{final_node_id:03d}{tag_nom}"
            if r1 <= 1
            else f"VALVA_{final_node_id:03d}[M{r1}]{tag_nom}"
        )

        return {
            'word': raw,
            'payload': payload,
            'code': f"{r1}.{rosette['r2']}.{rosette['r3']}.{rosette['r4']}",
            'prefix_mod': r1,
            'node_id': final_node_id,
            'base_node_id': rosette['node_id'],
            'stopper': stopper['name'],
            'step': current_step,
            'label': label,
            'was_reset': was_reset,
            'had_line_m': had_line_m,
            'is_control': False,
            'is_nomenclator': is_nomenclator,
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

def analyze_corpus(corpus_path: Path, nomenclator_mode: bool = False, suffix: str = ""):
    codec = RosetteVolvelleCodec()
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    # --- ПРОХОД 1: Сбор всех подписей чертежей по листам (словарь номенклаторов) ---
    folio_labels = defaultdict(set)
    all_diagram_labels = set()
    parsed_lines = []

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f_in:
        for line in f_in:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            match = line_pattern.match(line)
            if not match:
                continue

            folio, locus, transcriber, raw_text = match.groups()
            # СТРОГО один транскрибер (H = Takahashi), иначе текст дублируется 3 раза!
            if transcriber and transcriber != "H":
                continue

            clean_text = re.sub(r"\{[^}]*\}", "", raw_text)
            clean_text = re.sub(r"<[^>]*>", "", clean_text)
            clean_text = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean_text)
            clean_text = re.sub(r"[.,]+", " ", clean_text)
            words = re.findall(r"[a-zA-Z]+", clean_text)
            if not words:
                continue

            is_label = any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L"))
            if is_label:
                for w in words:
                    clean_w = w.lower().rstrip('m') if len(w) > 1 else w.lower()
                    folio_labels[folio].add(clean_w)
                    all_diagram_labels.add(clean_w)

            parsed_lines.append((folio, locus, raw_text, words, is_label))

    # --- ПРОХОД 2: Декодирование с заморозкой итератора на номенклаторах ---
    balneo_valves = Counter()
    zodiac_nodes = Counter()
    balneo_by_folio = defaultdict(list)
    total_words = 0
    total_nomenclators = 0
    total_full_resets = 0
    total_soft_shifts = 0
    total_line_resets = 0
    skipped_word_counts = Counter()

    with Path(f"decoded_manuscript{suffix}.txt").open("w", encoding="utf-8") as f_out:
        f_out.write("=== VOYNICH ROSETTE -> VOLVELLE CODE STREAM (NOMENCLATOR MODE) ===\n")

        for folio, locus, raw_text, words, is_label in parsed_lines:
            is_paragraph_start = (",@P" in locus) or ("<%>" in raw_text)
            has_end_of_thought = ("<$>" in raw_text)
            folio_num = int(re.search(r"\d+", folio).group())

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

                # Проверка: является ли токен самой подписью на рисунке ИЛИ номенклатором внутри абзаца
                norm_tok = tok.lower().rstrip('m') if len(tok) > 1 else tok.lower()
                is_nom = is_label or (nomenclator_mode and (norm_tok in folio_labels[folio]))

                try:
                    dec = codec.decode_word(
                        tok,
                        is_new_entry=is_new_entry,
                        is_long_gallows=is_long_gallows,
                        is_line_end=is_line_end,
                        is_nomenclator=is_nom,
                        nomenclator_fixed_stopper=0,  # базовое положение ключа для подписей (0° Север)
                    )
                except ValueError:
                    skipped_word_counts[tok.lower()] += 1
                    continue

                if dec['is_control']:
                    decoded_line.append("[m]")
                    total_line_resets += 1
                    continue

                total_words += 1
                if dec['is_nomenclator']:
                    total_nomenclators += 1
                else:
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

            if has_end_of_thought and not is_label:
                codec.shift_soft()
                total_soft_shifts += 1
                decoded_line.append("[$]")

            f_out.write(f"[{folio}.{locus}] {' '.join(decoded_line)}\n")

if __name__ == "__main__":
    input_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    analyze_corpus(input_file)