import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

class RosetteVolvelleCodec:
    """
    Чистый кодек: Розетка (f85r-f86v) -> Воловелла (f57v).
    Сбросы - это управление, а не код:
    - Полный сброс: длинная виселица в начале новой записи
    - Сдвиг: точка, закончил мысль, задумался
    - Перевод строки: m в конце строки
    """

    def __init__(self):
        # --- РОЗЕТКА: перестановка, 9 x 8 x 8 = 216 узлов ---
        self.RING_2_BUS = {
            'k': 0, 't': 1, 'p': 2, 'f': 3,
            'cph': 4, 'cth': 4, 'ckh': 4, 'cfh': 4,
            'ch': 5, 'sh': 5, 'l': 6, 'r': 7, 's': 8,
            '': 0,
        }
        self.RING_3_ZONE = {
            'a': 0, 'o': 1, 'e': 2, 'ee': 2,
            '': 3, 'y': 4, 'ol': 5, 'ar': 6, 'al': 7,
        }
        self.RING_4_INDEX = {
            'r': 0, 'l': 1, 'm': 2,
            'n': 3, 'in': 3, 'ain': 3, 'aiin': 3, 'iiin': 3,
            'y': 4, 'dy': 5, 'edy': 5, 'eedy': 5,
            'ly': 6, 'ry': 7, 'ky': 7, 'ty': 7,
        }

        # --- ВОЛОВЕЛЛА: поворот ---
        self.RING_1_ENTRY = {
            '': 0, 'o': 1, 'qo': 2, 'q': 3,
            'ch': 4, 'sh': 5, 'd': 6, 'y': 7,
        }

        # Короткие виселицы внутри слова - это код, шина R2. НЕ сброс.
        self.SHORT_GALLOWS = {'k', 't', 'p', 'f', 'cph', 'cth', 'ckh', 'cfh'}
        # Длинные виселицы в начале абзаца - это управление, сброс.
        # В транскрипции EVA они выглядят так же, как короткие,
        # но на пергаменте они в 2 раза выше строки, с петлей.
        # Отличить их можно только по позиции: первое слово в абзаце + высокая.
        # Здесь мы помечаем их через параметр is_long_gallows в decode_word.

        # 4 стопора f57v
        self.STOPPERS = [
            {'name': 'N_male_V', 'arms': 'V', 'angle': 0},
            {'name': 'W_female_45', 'arms': 'one_45', 'angle': 90},
            {'name': 'S_female_V', 'arms': 'V', 'angle': 180},
            {'name': 'E_male_ball', 'arms': 'ball', 'angle': 270},
        ]
        self.STOPPER_PERIOD = 17

        self._step_counter = 0
        self._stopper_index = 0

        self.REV_R1 = {v: k for k, v in self.RING_1_ENTRY.items()}
        self.REV_R2 = {0: 'k', 1: 't', 2: 'p', 3: 'f', 4: 'cph', 5: 'ch', 6: 'l', 7: 'r', 8: 's'}
        self.REV_R3 = {0: 'a', 1: 'o', 2: 'e', 3: '', 4: 'y', 5: 'ol', 6: 'ar', 7: 'al'}
        self.REV_R4 = {0: 'r', 1: 'l', 2: 'm', 3: 'aiin', 4: 'y', 5: 'dy', 6: 'ly', 7: 'ry'}

    # ---------- УПРАВЛЕНИЕ: три уровня сброса ----------

    def reset_full(self):
        """Полный сброс: начало нового письма. Длинная виселица в начале абзаца."""
        self._step_counter = 0
        self._stopper_index = 0

    def shift_soft(self):
        """
        Сдвиг: закончил мысль, задумался. Точка '.' в тексте.
        Не полный сброс. Только щелчок на следующий стопор.
        """
        self._stopper_index = (self._stopper_index + 1) % 4
        # Выравниваем счетчик на границу стопора, чтобы следующий щелчок
        # через 17 слов был ровно на границе, а не в середине
        self._step_counter = (self._step_counter // self.STOPPER_PERIOD + 1) * self.STOPPER_PERIOD

    def line_reset(self):
        """
        Перевод строки: m в конце строки.
        Как Enter на машинке: каретка вернулась, диск выровнялся на границу стопора.
        """
        # Если мы уже на границе, ничего не делаем
        if self._step_counter % self.STOPPER_PERIOD != 0:
            self._step_counter = (self._step_counter // self.STOPPER_PERIOD + 1) * self.STOPPER_PERIOD
            self._stopper_index = (self._stopper_index + 1) % 4

    def reset(self):
        # Алиас для совместимости, = полный сброс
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
        base_node_id = r2 * 24 + r3 * 8 + r4
        return {'r2': r2, 'r3': r3, 'r4': r4, 'node_id': base_node_id}

    # ---------- ЭТАП 2: ВОЛОВЕЛЛА ----------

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

        # Автоматический шаг: каждые 17 слов - щелчок
        self._step_counter += 1
        if self._step_counter % self.STOPPER_PERIOD == 0:
            self._stopper_index = (self._stopper_index + 1) % 4

        return {
            'prefix_mod': r1, 'prefix_matched': matched,
            'stopper': stopper['name'], 'stopper_index': self._stopper_index,
            'step': self._step_counter, 'shift': shift,
            'base_node_id': base_node_id, 'node_id': shifted_node_id,
            'label': f"VALVA_{shifted_node_id:03d}" if r1 in (0, 1) else f"VALVA_{shifted_node_id:03d}[M{r1}]",
        }

    # ---------- ПОЛНЫЙ ПРОХОД ----------

    def decode_word(self, word: str, is_new_entry: bool = False, is_long_gallows: bool = False) -> dict:
        """
        word: слово Войнича
        is_new_entry: первое слово в новой строке / абзаце
        is_long_gallows: слово начинается с ДЛИННОЙ виселицы (в 2 раза выше строки).
                         Короткая виселица внутри слова - это код, а не сброс.
        Сброс только если оба True: начало записи + длинная виселица.
        """
        raw = word.lower().strip()
        was_reset = False

        if is_new_entry and is_long_gallows:
            self.reset_full()
            was_reset = True

        w = raw
        prefix = ''
        for p in sorted(self.RING_1_ENTRY.keys(), key=len, reverse=True):
            if p and w.startswith(p) and len(w) > len(p):
                prefix = p
                w = w[len(p):]
                break

        rosette = self.rosette_permute(w)
        volvelle = self.volvelle_shift(rosette['node_id'], prefix)

        return {
            'word': raw,
            'code': f"{volvelle['prefix_mod']}.{rosette['r2']}.{rosette['r3']}.{rosette['r4']}",
            'prefix_mod': volvelle['prefix_mod'],
            'node_id': volvelle['node_id'],
            'base_node_id': rosette['node_id'],
            'stopper': volvelle['stopper'],
            'step': volvelle['step'],
            'label': volvelle['label'],
            'was_reset': was_reset,
        }

    def encode_node(self, node_id: int, prefix_mod: int = 1) -> str:
        r2 = (node_id // 24) % 9
        rem = node_id % 24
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
            "REV_R1": self.REV_R1, "REV_R2": self.REV_R2,
            "REV_R3": self.REV_R3, "REV_R4": self.REV_R4,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

# ---------- ПРИМЕР: чтение книги ----------
# Подписи под девушками, подписи под растениями - это содержимое.
# Кодек их просто декодирует, как любой другой текст.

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

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f_in, \
         Path("decoded_manuscript.txt").open("w", encoding="utf-8") as f_out:

        f_out.write("=== VOYNICH ROSETTE -> VOLVELLE CODE STREAM ===\n")
        f_out.write("=== Полный сброс = длинная виселица в начале записи ===\n")
        f_out.write("=== Сдвиг = точка, закончил мысль ===\n\n")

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

            # ВАЖНО: теперь не разбиваем по точкам, а сохраняем их.
            # Точка - это не разделитель, это команда сдвига.
            clean_text = re.sub(r"\{[^}]*\}", "", raw_text)
            clean_text = re.sub(r"<[^>]*>", "", clean_text)
            # Токены + точки, в порядке, как в строке
            parts = re.findall(r"[a-zA-Z]+|[.]", clean_text)
            if not parts:
                continue

            folio_num = int(re.search(r"\d+", folio).group())
            is_label = any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp"))

            decoded_line = []
            word_index_in_line = 0
            for part in parts:
                if part == '.':
                    # Закончил мысль, задумался - сдвиг, не полный сброс
                    codec.shift_soft()
                    total_soft_shifts += 1
                    decoded_line.append("[.]")
                    continue

                tok = re.sub(r"[^a-zA-Z]", "", part)
                if not tok:
                    continue

                # Первое слово в строке = кандидат на начало новой записи
                is_new_entry = (word_index_in_line == 0)
                # Длинная виселица: в транскрипции ее не отличить от короткой.
                # Пока эвристика: первое слово в строке + начинается с виселицы
                # + длина слова > 3 (длинная виселица всегда в длинном слове-начале).
                # Когда будет разметка по высоте глифов, сюда подставится настоящий флаг.
                starts_with_gallows = any(
                    tok.lower().startswith(g) or
                    any(tok.lower().startswith(p + g) for p in ('o', 'qo', 'q'))
                    for g in ('k', 't', 'p', 'f', 'cph', 'cth', 'ckh', 'cfh')
                )
                is_long_gallows = is_new_entry and starts_with_gallows and len(tok) > 3

                try:
                    dec = codec.decode_word(tok, is_new_entry=is_new_entry, is_long_gallows=is_long_gallows)
                except ValueError:
                    continue
                total_words += 1
                word_index_in_line += 1
                if dec['was_reset']:
                    total_full_resets += 1
                decoded_line.append(f"{dec['word']}({dec['label']}:{dec['stopper']})")

                if is_label:
                    if 75 <= folio_num <= 84:
                        balneo_valves[dec['node_id']] += 1
                        balneo_by_folio[folio].append({
                            "locus": locus, "word": tok,
                            "code": dec['code'], "valve_id": dec['label'],
                            "stopper": dec['stopper'],
                        })
                    elif 67 <= folio_num <= 73:
                        zodiac_nodes[dec['node_id']] += 1

            # Конец строки: m в конце строки = перевод каретки
            # В корпусе это конец строки в файле. Делаем line_reset.
            codec.line_reset()
            total_line_resets += 1

            f_out.write(f"[{folio}.{locus}] {' '.join(decoded_line)}\n")

    shared_node_ids = sorted(set(balneo_valves.keys()) & set(zodiac_nodes.keys()))

    report = {
        "total_words_processed": total_words,
        "total_full_resets_long_gallows": total_full_resets,
        "total_soft_shifts_on_dot": total_soft_shifts,
        "total_line_resets": total_line_resets,
        "unique_valve_ids_in_basins": len(balneo_valves),
        "unique_node_ids_in_zodiac": len(zodiac_nodes),
        "shared_valve_ids_between_basins_and_zodiac": [
            {
                "node_id": nid,
                "valve_code": f"VALVA_{nid:03d}",
                "canonical_word": codec.encode_node(nid, prefix_mod=1),
                "count_in_basins": balneo_valves[nid],
                "count_in_zodiac": zodiac_nodes[nid],
            }
            for nid in shared_node_ids
        ],
        "basins_valves_by_folio": dict(balneo_by_folio),
    }

    with Path("valves_registry.json").open("w", encoding="utf-8") as f_rep:
        json.dump(report, f_rep, ensure_ascii=False, indent=2)

    codec.export_js_config(Path("docs/codec_tables.json"))
    print(f"Готово! Слов: {total_words}. Полных сбросов: {total_full_resets}. Сдвигов на точке: {total_soft_shifts}. Переводов строки: {total_line_resets}. Совпадающих узлов: {len(shared_node_ids)}")

if __name__ == "__main__":
    input_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    analyze_corpus(input_file)