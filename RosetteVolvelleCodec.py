import json
from pathlib import Path


class RosetteVolvelleCodec:
    """
    Кодек: Карта 9 Розеток (f85r-f86v, связный граф 3x3) -> Вольвелла (f57v).
    Выход: 216 омофонических узлов (9 омофонов x 24 класса букв) на 8 входных каналов.
    """

    def __init__(self, use_rosette_graph: bool = True):
        self.use_rosette_graph = use_rosette_graph

        # Топология графа 9 розеток (f85r-f86v): сетка 3x3
        self.ROSETTE_ADJACENCY = {
            0: {1, 3, 4},
            1: {0, 2, 4},
            2: {1, 4, 5},
            3: {0, 4, 6},
            4: {0, 1, 2, 3, 5, 6, 7, 8},
            5: {2, 4, 8},
            6: {3, 4, 7},
            7: {4, 6, 8},
            8: {4, 5, 7},
        }

        # --- КОЛЬЦО 2: 9 шин (0..8) ---
        self.RING_2_BUS = {
            'k': 0, 'chk': 0, 'shk': 0, 'kch': 0, 'ksh': 0, 'lk': 0, 'rk': 0,
            'ckh': 0, 'chckh': 0, 'shckh': 0,
            't': 1, 'cht': 1, 'sht': 1, 'tch': 1, 'tsh': 1, 'lt': 1, 'rt': 1,
            'cth': 1, 'chcth': 1, 'shcth': 1,
            'p': 2, 'chp': 2, 'shp': 2, 'pch': 2, 'psh': 2, 'lp': 2, 'rp': 2,
            'cph': 2, 'chcph': 2, 'shcph': 2,
            'f': 3, 'chf': 3, 'shf': 3, 'fch': 3, 'fsh': 3, 'lf': 3, 'rf': 3,
            'cfh': 3, 'chcfh': 3, 'shcfh': 3,
            'c': 4, 'q': 4, 'g': 4, 'v': 4, 'x': 4,
            'ch': 5, 'sh': 5, 'lch': 5, 'lsh': 5, 'rch': 5, 'rsh': 5, 'sch': 5, 'ssh': 5,
            'l': 6,
            'r': 7,
            's': 8, 'd': 8, 'chd': 8, 'shd': 8, 'ld': 8, 'rd': 8,
            '': 4,
        }

        # --- КОЛЬЦО 3: 3 концентрические зоны (0..2) ---
        self.RING_3_ZONE = {
            # Зона 0 (o / a)
            'a': 0, 'o': 0, 'eo': 0, 'eeo': 0, 'ea': 0, 'oa': 0, 'ao': 0,
            'ol': 0, 'al': 0, 'or': 0, 'ar': 0, 'od': 0, 'ad': 0,
            'ara': 0, 'aro': 0, 'oro': 0, 'ora': 0, 'oda': 0, 'odo': 0,
            'aira': 0, 'airo': 0, 'oai': 0, 'aai': 0, 'olai': 0, 'orai': 0,
            # Зона 1 (e)
            'e': 1, 'ee': 1, 'eee': 1, 'ei': 1, 'eei': 1,
            'ed': 1, 'eed': 1, 'eda': 1, 'edo': 1, 'eeda': 1, 'eedo': 1,
            'eol': 1, 'eor': 1, 'eeol': 1, 'eeor': 1,
            'ey': 1, 'eey': 1, 'es': 1, 'ees': 1, 'ech': 1, 'eech': 1,
            'oe': 1, 'oee': 1, 'eea': 1, 'eeea': 1, 'eeeo': 1, 'eoai': 1,
            # Зона 2 (прямой / i / транзитные маркеры)
            '': 2, 'i': 2, 'ii': 2, 'iii': 2, 'ai': 2, 'aii': 2, 'oi': 2, 'oo': 2,
            'y': 2, 's': 2, 'ch': 2, 'sh': 2, 'd': 2, 'l': 2, 'r': 2,
        }

        # --- КОЛЬЦО 4: 8 секторных индексов (0..7) ---
        self.RING_4_INDEX = {
            'r': 0, 'ir': 0, 'air': 0, 'aiir': 0, 'dar': 0, 'dor': 0, 'dir': 0, 'kar': 0, 'tar': 0, 'par': 0, 'lar': 0, 'lor': 0, 'or': 0, 'ar': 0,
            'l': 1, 'il': 1, 'ail': 1, 'aiil': 1, 'dal': 1, 'dol': 1, 'dil': 1, 'kal': 1, 'tal': 1, 'kol': 1, 'tol': 1, 'lal': 1, 'lol': 1, 'chol': 1, 'ol': 1, 'al': 1,
            'n': 2, 'in': 2, 'iin': 2, 'iiin': 2, 'din': 2, 'diin': 2, 'kain': 2, 'tain': 2, 'lain': 2, 'am': 2, 'om': 2, 'im': 2, 'an': 2, 'on': 2,
            'ain': 3, 'aiin': 3, 'aiiin': 3, 'oin': 3, 'oiin': 3, 'dain': 3, 'daiin': 3, 'kaiin': 3, 'taiin': 3, 'laiin': 3, 'saiin': 3,
            'y': 4, 'ey': 4, 'eey': 4, 'chy': 4, 'shy': 4, 'ky': 4, 'ty': 4, 'py': 4, 'ckhy': 4, 'cthy': 4, 'cphy': 4, 'keey': 4, 'teey': 4, 'key': 4, 'tey': 4, 'kchy': 4, 'tchy': 4, 'pchy': 4, 'ckhey': 4, 'cthey': 4, 'chey': 4, 'shey': 4,
            'dy': 5, 'edy': 5, 'eedy': 5, 'chdy': 5, 'shdy': 5, 'kdy': 5, 'tdy': 5, 'd': 5, 'ed': 5, 'eed': 5, 'kedy': 5, 'tedy': 5, 'keedy': 5, 'teedy': 5, 'dchy': 5, 'lody': 5, 'keody': 5,
            'ly': 6, 'ely': 6, 'dly': 6, 'ldy': 6, 'aldy': 6, 'oldy': 6, 'ls': 6,
            'ry': 7, 'ery': 7, 's': 7, 'es': 7, 'dry': 7, 'k': 7, 't': 7, 'p': 7, 'f': 7, 'g': 7, 'x': 7,
        }

        # --- КОЛЬЦО 1: 8 входных каналов (0..7) ---
        self.RING_1_ENTRY = {
            '': 0,
            'o': 1, 'ol': 1, 'or': 1,
            'qo': 2, 'qol': 2, 'qor': 2,
            'q': 3, 'qa': 3, 'qe': 3,
            'd': 4, 'da': 4, 'do': 4, 'de': 4, 'dy': 4,
            'y': 5, 'yo': 5, 'ya': 5, 'yt': 5, 'yk': 5,
            'so': 6, 'sa': 6, 'l': 6, 'al': 6, 'ar': 6, 'r': 6,
            'to': 7, 'ta': 7, 'po': 7, 'fo': 7,
        }

        self.CONTROL_SINGLES = {
            'y': ('STEP', 1),
            'o': ('CENTER', 0),
            's': ('BUS_SHIFT', 8),
            'd': ('BUS_SHIFT', 8),
            'l': ('BUS_SHIFT', 6),
            'r': ('BUS_SHIFT', 7),
            'k': ('STOPPER_SET', 0),
            't': ('STOPPER_SET', 1),
            'p': ('STOPPER_SET', 2),
            'f': ('STOPPER_SET', 3),
            'q': ('CENTER', 0),
            'e': ('STEP', 1),
            'x': ('BUS_SHIFT', 4),
        }

        self.SHORT_GALLOWS = {'k', 't', 'p', 'f', 'cph', 'cth', 'ckh', 'cfh'}
        self.GALLOWS_SELECTORS = {'k': 0, 't': 1, 'p': 2, 'f': 3}
        self.COMPOUND_GALLOWS = {'ckh': 0, 'cth': 1, 'cph': 2, 'cfh': 3}

        self.STOPPERS = [
            {'name': 'N_male_V', 'arms': 'V', 'angle': 0},
            {'name': 'W_female_45', 'arms': 'one_45', 'angle': 90},
            {'name': 'S_female_V', 'arms': 'V', 'angle': 180},
            {'name': 'E_male_ball', 'arms': 'ball', 'angle': 270},
        ]
        self.STOPPER_PERIOD = 1

        self._step_counter = 0
        self._stopper_index = 0
        self._current_rosette = 4
        self._last_word = ''

        self.REV_R1 = {0: '', 1: 'o', 2: 'qo', 3: 'q', 4: 'da', 5: 'y', 6: 'so', 7: 'to'}
        self.REV_R2 = {0: 'k', 1: 't', 2: 'p', 3: 'f', 4: 'c', 5: 'ch', 6: 'l', 7: 'r', 8: 's'}
        self.REV_R3 = {0: 'o', 1: 'e', 2: 'i'}
        self.REV_R4 = {0: 'r', 1: 'l', 2: 'in', 3: 'aiin', 4: 'y', 5: 'dy', 6: 'ly', 7: 'ry'}

        self.HOMOPHONES_R1 = {
            0: [('', 10)],
            1: [('o', 6), ('ol', 2), ('or', 2)],
            2: [('qo', 7), ('qol', 2), ('qor', 1)],
            3: [('q', 5), ('qa', 3), ('qe', 2)],
            4: [('d', 5), ('da', 3), ('do', 1), ('de', 1)],
            5: [('y', 5), ('yo', 2), ('ya', 1), ('yt', 1), ('yk', 1)],
            6: [('al', 3), ('ar', 3), ('so', 2), ('sa', 1), ('l', 1)],
            7: [('to', 4), ('ta', 3), ('po', 2), ('fo', 1)],
        }
        self.HOMOPHONES_R2 = {
            0: [('k', 5), ('ckh', 2), ('chk', 1), ('kch', 1), ('lk', 1)],
            1: [('t', 5), ('cth', 2), ('cht', 1), ('tch', 1), ('lt', 1)],
            2: [('p', 5), ('cph', 2), ('chp', 1), ('pch', 1), ('lp', 1)],
            3: [('f', 5), ('cfh', 2), ('chf', 1), ('fch', 1), ('lf', 1)],
            4: [('', 6), ('q', 2), ('cth', 1), ('ckh', 1)],
            5: [('ch', 6), ('sh', 4), ('lch', 1), ('rch', 1)],
            6: [('l', 10)],
            7: [('r', 10)],
            8: [('d', 6), ('s', 4), ('shd', 1)],
        }
        self.HOMOPHONES_R3 = {
            0: [('a', 4), ('o', 4), ('ol', 1), ('or', 1), ('al', 1), ('ar', 1), ('eo', 1)],
            1: [('e', 4), ('ee', 3), ('ed', 2), ('ey', 1), ('eol', 1), ('eee', 1)],
            2: [('', 7), ('i', 2), ('ai', 2), ('ii', 1)],
        }
        self.HOMOPHONES_R4 = {
            0: [('r', 4), ('ar', 3), ('or', 2), ('air', 2), ('dar', 1), ('kar', 1)],
            1: [('l', 3), ('ol', 3), ('al', 3), ('chol', 2), ('dal', 1), ('kal', 1)],
            2: [('in', 4), ('iin', 3), ('am', 2), ('om', 1), ('din', 1)],
            3: [('aiin', 5), ('daiin', 4), ('ain', 2), ('kaiin', 1), ('saiin', 1)],
            4: [('y', 4), ('ey', 3), ('chy', 2), ('shy', 2), ('ky', 1), ('chey', 1), ('shey', 1)],
            5: [('dy', 4), ('edy', 3), ('eedy', 2), ('chdy', 2), ('shdy', 2), ('kedy', 1)],
            6: [('ly', 4), ('ldy', 3), ('aldy', 2), ('oldy', 1), ('dly', 1)],
            7: [('s', 4), ('ry', 3), ('es', 2), ('ery', 2), ('k', 1)],
        }

    # ---------- УПРАВЛЕНИЕ ----------

    def reset_full(self, stopper_idx: int = 0, to_center: bool = True):
        """Установка вольвеллы на заданный стопор (0..3) и при необходимости в центральную розетку (4)."""
        self._step_counter = 0
        self._stopper_index = stopper_idx % 4
        self._last_word = ''
        if to_center:
            self._current_rosette = 4

    def reset(self):
        self.reset_full(stopper_idx=0, to_center=True)

    def shift_soft(self):
        """Мягкий сдвиг на маркере конца блока <$>: щелчок на следующий стопор."""
        self._stopper_index = (self._stopper_index + 1) % 4
        self._step_counter += 1

    def line_reset(self):
        """Фиксация каретки на изолированном токене 'm' (режим HOLD)."""
        pass

    def apply_control_token(self, token: str) -> dict | None:
        """Выполняет управляющую команду одиночного символа (на полях *L0/@L0 или внутри строки)."""
        ch = token.lower().strip()
        if ch not in self.CONTROL_SINGLES:
            return None

        cmd, arg = self.CONTROL_SINGLES[ch]
        if cmd == 'STOPPER_SET':
            self._stopper_index = arg % len(self.STOPPERS)
        elif cmd == 'BUS_SHIFT':
            self._step_rosette_graph(arg)
        elif cmd == 'CENTER':
            self._current_rosette = 4
        elif cmd == 'STEP':
            self._stopper_index = (self._stopper_index + arg) % len(self.STOPPERS)
            self._step_counter += 1

        return {
            'word': ch,
            'payload': '',
            'code': f"{self._stopper_index}.{self._current_rosette}.2.0",
            'prefix_mod': 0,
            'node_id': None,
            'base_node_id': None,
            'stopper': self.STOPPERS[self._stopper_index]['name'],
            'step': self._step_counter,
            'label': f"[{ch}:{cmd}]",
            'was_reset': cmd in ('STOPPER_SET', 'CENTER'),
            'had_line_m': False,
            'terminal_action': cmd,
            'is_control': True,
        }

    def detect_gallows_command(self, word: str) -> tuple[int | None, bool]:
        """Возвращает (stopper_idx, is_compound) по виселице в слове или (None, False)."""
        w = word.lower().strip()
        for comp, st_idx in self.COMPOUND_GALLOWS.items():
            if comp in w:
                return st_idx, True
        for g_char, st_idx in self.GALLOWS_SELECTORS.items():
            if w.startswith(g_char) or (len(w) > 2 and w[1] == g_char and w[0] in 'oqdys'):
                return st_idx, False
        return None, False

    def apply_line_terminal(self, last_word: str) -> str:
        """Применяет правило финального ограничителя последнего слова в строке."""
        w = last_word.lower().strip()
        if w.endswith(('m', 'g', 'n')):
            return 'HOLD'
        if w.endswith(('r', 'l', 's')):
            if self.use_rosette_graph:
                neighbors = sorted(self.ROSETTE_ADJACENCY[self._current_rosette])
                self._current_rosette = neighbors[self._step_counter % len(neighbors)]
            return 'SHIFT_BUS'
        self._stopper_index = (self._stopper_index + 1) % 4
        return 'STEP'

    def _step_rosette_graph(self, target_bus: int) -> tuple[int, int]:
        if not self.use_rosette_graph or target_bus == self._current_rosette:
            self._current_rosette = target_bus
            return self._current_rosette, 0

        transit = 0 if target_bus in self.ROSETTE_ADJACENCY[self._current_rosette] else 1
        self._current_rosette = target_bus
        return self._current_rosette, transit

    def rosette_permute(self, word: str) -> dict:
        w = word.lower().strip()
        if w in self.RING_3_ZONE:
            r3 = self.RING_3_ZONE[w]
            active_rosette, transit_shift = self._step_rosette_graph(4)
            eff_r3 = (r3 + transit_shift) % 3
            return {
                'r2': active_rosette,
                'r3': eff_r3,
                'r4': 0,
                'transit': transit_shift,
                'node_id': (active_rosette * 24 + eff_r3 * 8) % 216,
            }

        r2 = 4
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
        else:
            matched_prefix_zone = None
            for z_key in sorted(self.RING_3_ZONE.keys(), key=len, reverse=True):
                if z_key and w.startswith(z_key):
                    matched_prefix_zone = self.RING_3_ZONE[z_key]
                    break
            if matched_prefix_zone is not None and len(w) <= 6:
                r3 = matched_prefix_zone
            else:
                raise ValueError(f"Розетка: неизвестная зона '{w}' в слове '{word}'")

        active_rosette, transit_shift = self._step_rosette_graph(r2)
        eff_r3 = (r3 + transit_shift) % 3
        base_node_id = (active_rosette * 24 + eff_r3 * 8 + r4) % 216
        return {
            'r2': active_rosette,
            'r3': eff_r3,
            'r4': r4,
            'transit': transit_shift,
            'node_id': base_node_id,
        }
    def decode_word(
        self,
        word: str,
        is_new_entry: bool = False,
        is_long_gallows: bool = False,
        is_line_end: bool = False,
        margin_key: str | None = None,
    ) -> dict:
        raw = word.lower().strip()
        was_reset = False
        had_line_m = False
        terminal_action = ''

        if margin_key and self.apply_control_token(margin_key) is not None:
            was_reset = True

        if len(raw) == 1 and raw in self.CONTROL_SINGLES:
            ctrl_res = self.apply_control_token(raw)
            if is_line_end:
                ctrl_res['terminal_action'] = self.apply_line_terminal(raw)
            self._last_word = raw
            return ctrl_res

        g_stopper, is_compound = self.detect_gallows_command(raw)
        if g_stopper is not None and (is_new_entry or is_long_gallows) and not margin_key:
            self.reset_full(stopper_idx=g_stopper, to_center=is_compound)
            was_reset = True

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
                'terminal_action': 'HOLD',
                'is_control': True,
            }

        if raw == self._last_word and not is_new_entry:
            self._repeat_streak += 1
        else:
            self._repeat_streak = 0
        self._last_word = raw

        current_step = self._step_counter
        current_stopper_idx = self._stopper_index
        stopper = self.STOPPERS[current_stopper_idx]

        self._step_counter += 1
        if not had_line_m and (self._step_counter % self.STOPPER_PERIOD == 0):
            self._stopper_index = (self._stopper_index + 1) % len(self.STOPPERS)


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

        eff_r2 = (final_node_id // 24) % 9
        rem = final_node_id % 24
        eff_r3 = rem // 8
        eff_r4 = rem % 8

        label = (
            f"VALVA_{final_node_id:03d}"
            if r1 <= 1
            else f"VALVA_{final_node_id:03d}[M{r1}]"
        )

        if is_line_end:
            terminal_action = self.apply_line_terminal(raw)

        return {
            'word': raw,
            'payload': payload,
            'code': f"{r1}.{eff_r2}.{eff_r3}.{eff_r4}",
            'raw_code': f"{r1}.{rosette['r2']}.{rosette['r3']}.{rosette['r4']}",
            'prefix_mod': r1,
            'node_id': final_node_id,
            'base_node_id': rosette['node_id'],
            'stopper': stopper['name'],
            'step': current_step,
            'label': label,
            'was_reset': was_reset,
            'had_line_m': had_line_m,
            'terminal_action': terminal_action,
            'is_control': False,
        }

    def _pick_track_by_stopper(self, table: dict, slot: int, track_idx: int) -> str:
        choices = table.get(slot, [('', 1)])
        return choices[track_idx % len(choices)][0]

    def encode_node(
        self,
        target_node_id: int,
        prefix_mod: int = 1,
        stateful: bool = True,
        homophonic: bool = False,
    ) -> str:
        cur_stopper = self._stopper_index
        if stateful:
            shift = (prefix_mod + cur_stopper) % 8
            base_node_id = (target_node_id - shift * 27) % 216
            self._step_counter += 1
            if self._step_counter % self.STOPPER_PERIOD == 0:
                self._stopper_index = (self._stopper_index + 1) % len(self.STOPPERS)
        else:
            base_node_id = target_node_id % 216

        r2 = (base_node_id // 24) % 9
        rem = base_node_id % 24
        eff_r3 = rem // 8
        r4 = rem % 8

        # Обратный шаг по графу 9 розеток: синхронизируем _current_rosette и компенсируем transit_shift
        _, transit_shift = self._step_rosette_graph(r2)
        raw_r3 = (eff_r3 - transit_shift) % 3

        if not homophonic:
            p1 = self.REV_R1.get(prefix_mod, 'o')
            p2 = self.REV_R2[r2]
            p3 = self.REV_R3[raw_r3]
            p4 = self.REV_R4[r4]
            # Если суффикс начинается на ту же букву, что и зона (напр. 'i' + 'in'), убираем дубль зоны
            if p3 == 'i' and p4.startswith('i'):
                p3 = ''
            return f"{p1}{p2}{p3}{p4}"

        p1 = self._pick_track_by_stopper(self.HOMOPHONES_R1, prefix_mod, cur_stopper)
        p2 = self._pick_track_by_stopper(self.HOMOPHONES_R2, r2, cur_stopper)
        p3 = self._pick_track_by_stopper(self.HOMOPHONES_R3, raw_r3, cur_stopper)
        p4 = self._pick_track_by_stopper(self.HOMOPHONES_R4, r4, cur_stopper)

        word = f"{p1}{p2}{p3}{p4}"
        return word if word else "o"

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
            
def _split_compound_voynich_word(word: str) -> list[str]:
    """Разбивает слипшееся без пробела слово (например, dalqokar -> ['dal', 'qokar'])."""
    w = word.lower()
    if len(w) <= 7:
        return [w]
    for seam in ('qo', 'ch', 'sh', 'ok', 'ot', 'da', 'ol', 'or'):
        idx = w.find(seam, 2)
        if 2 <= idx <= len(w) - 2:
            return [w[:idx], w[idx:]]
    return [w]
