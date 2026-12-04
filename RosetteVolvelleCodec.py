import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


class RosetteVolvelleCodec:
    """
    Кодек: Карта 9 Розеток (f85r-f86v, связный граф 3x3) -> Вольвелла (f57v).
    Выход: 216 омофонических узлов (9 омофонов x 24 класса букв).
    """

    def __init__(self, use_rosette_graph: bool = True):
        self.use_rosette_graph = use_rosette_graph

        # Топология графа 9 розеток (f85r-f86v): сетка 3x3
        # 0(СЗ) - 1(С) - 2(СВ)
        #   |      |      |
        # 3(З)  - 4(Ц) - 5(В)
        #   |      |      |
        # 6(ЮЗ) - 7(Ю) - 8(ЮВ)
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

        # --- РОЗЕТКА: 9 шин x 3 зоны x 8 секторов = 216 узлов ---
        # Разводим составные виселицы по их базовым осям (k->0, t->1, p->2, f->3),
        # чтобы ckh / cth / cph / cfh не слипались в один узел 4!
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


        # 3 концентрические зоны:
        # 0: o/a-кольцо (включая связки ol/or/al/ar/od/aro/oro/oda/aira/ara)
        # 1: e-кольцо (включая связки ee/eee/ed/eda/eol/ey/es/ech/oe/eea/eeeo)
        # 2: прямое/i-кольцо (включая i/ii/ai/aii/oi/y/s)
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

        # 8 строгих секторных индексов (0..7)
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

        # --- ВОЛЬВЕЛЛА: 8 строгих входных каналов (mod 8) ---
        # ВАЖНО: одиночный 's' убран из префиксов входа, чтобы не разрывать диграф 'sh-'!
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

        # Одиночные управляющие символы (команды сдвига/фиксации внутри строки и на полях)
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
        # Поворот на 1 деление после каждого слова
        self.STOPPER_PERIOD = 1

        self._step_counter = 0
        self._stopper_index = 0
        self._current_rosette = 4
        self._last_word = ''
        self._repeat_streak = 0

        self.REV_R1 = {0: '', 1: 'o', 2: 'qo', 3: 'q', 4: 'd', 5: 'y', 6: 'so', 7: 'to'}
        self.REV_R2 = {0: 'k', 1: 't', 2: 'p', 3: 'f', 4: 'cph', 5: 'ch', 6: 'l', 7: 'r', 8: 's'}
        self.REV_R3 = {0: 'a', 1: 'e', 2: ''}
        self.REV_R4 = {0: 'r', 1: 'l', 2: 'in', 3: 'aiin', 4: 'y', 5: 'dy', 6: 'ly', 7: 'ry'}

        # Омофонические корзины для генерации живого текста писца (с весами аллографов)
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


    # ---------- УПРАВЛЕНИЕ: виселицы-селекторы и финальные ограничители ----------

    def reset_full(self, stopper_idx: int = 0, to_center: bool = True):
        """Установка вольвеллы на заданный стопор (0..3) и при необходимости в центральную розетку (4)."""
        self._step_counter = 0
        self._stopper_index = stopper_idx % 4
        self._last_word = ''
        self._repeat_streak = 0
        if to_center:
            self._current_rosette = 4


    def apply_control_token(self, token: str) -> dict | None:
        """
        Выполняет управляющую команду одиночного символа (на полях *L0/@L0 или внутри строки).
        Возвращает словарь действия или None, если токен не является управляющим.
        """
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
        """
        Возвращает (stopper_idx, is_compound) по виселице в слове или (None, False):
        - Составная виселица на скамейке (ckh, cth, cph, cfh) -> (st_idx, True) [сброс через центр]
        - Одиночная виселица (k, t, p, f) -> (st_idx, False) [прямая установка стопора]
        """
        w = word.lower().strip()
        for comp, st_idx in self.COMPOUND_GALLOWS.items():
            if comp in w:
                return st_idx, True
        for g_char, st_idx in self.GALLOWS_SELECTORS.items():
            if w.startswith(g_char) or (len(w) > 2 and w[1] == g_char and w[0] in 'oqdys'):
                return st_idx, False
        return None, False


    def apply_line_terminal(self, last_word: str) -> str:
        """
        Применяет правило финального ограничителя последнего слова в строке:
        - HOLD (-m, -n, -g): заморозка стопора и розетки для следующей строки
        - SHIFT_BUS (-r, -l, -s): переход по мосту графа 3x3 в соседнюю розетку
        - STEP (-y и др.): штатный перевод строки (+1 стопор)
        """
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

    def shift_soft(self):
        """Мягкий сдвиг на маркере конца блока <$>: щелчок на следующий стопор."""
        self._stopper_index = (self._stopper_index + 1) % 4
        self._step_counter += 1

    def line_reset(self):
        """Фиксация каретки на изолированном токене 'm' (режим HOLD)."""
        pass

    def reset(self):
        self.reset_full(stopper_idx=0, to_center=True)

    # ---------- ЭТАП 1: ГРАФ 9 РОЗЕТОК ----------

    def _step_rosette_graph(self, target_bus: int) -> tuple[int, int]:
        if not self.use_rosette_graph:
            self._current_rosette = target_bus
            return target_bus, 0

        if target_bus == self._current_rosette:
            return self._current_rosette, 0

        if target_bus in self.ROSETTE_ADJACENCY[self._current_rosette]:
            self._current_rosette = target_bus
            return self._current_rosette, 0
        else:
            self._current_rosette = target_bus
            return self._current_rosette, 1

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
        elif w == '':
            r3 = self.RING_3_ZONE['']
        else:
            # Разбор составного внутреннего моста (гласная зона + внутренний согласный переход)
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

    # ---------- ПОЛНЫЙ ПРОХОД (ДЕКОДИРОВАНИЕ) ----------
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

        # 0. Если строке предшествует маргинальный ключ писца (*L0/@L0), выставляем ротор по нему
        if margin_key:
            ctrl_margin = self.apply_control_token(margin_key)
            if ctrl_margin is not None:
                was_reset = True

        # 1. Изолированные управляющие символы внутри строки (y, o, s, d, l, r, k, t, p, f, q, e, x)
        if len(raw) == 1 and raw in self.CONTROL_SINGLES:
            ctrl_res = self.apply_control_token(raw)
            if is_line_end:
                ctrl_res['terminal_action'] = self.apply_line_terminal(raw)
            self._last_word = raw
            return ctrl_res

        # 2. Начало строки/абзаца: проверяем, задаёт ли виселица начальный стопор и центр розетки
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

        # Отслеживание редупликации (повтор идентичного слова подряд, напр. cthar cthar)
        if raw == self._last_word and not is_new_entry:
            self._repeat_streak += 1
        else:
            self._repeat_streak = 0
        self._last_word = raw

        current_step = self._step_counter
        current_stopper_idx = (self._stopper_index + self._repeat_streak) % len(self.STOPPERS)
        stopper = self.STOPPERS[current_stopper_idx]

        # 3. Внутри строки: после каждого слова вольвелла поворачивается на +1 деление
        self._step_counter += 1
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

        # Декомпозиция РЕАЛЬНОГО сдвинутого узла вольвеллы на координаты 4 колец
        eff_r2 = (final_node_id // 24) % 9
        rem = final_node_id % 24
        eff_r3 = rem // 8
        eff_r4 = rem % 8

        label = (
            f"VALVA_{final_node_id:03d}"
            if r1 <= 1
            else f"VALVA_{final_node_id:03d}[M{r1}]"
        )

        # 4. Конец строки: применяем правило финального ограничителя (HOLD / SHIFT_BUS / STEP)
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

    # ---------- ОБРАТНОЕ ПРЕОБРАЗОВАНИЕ (БИЕКЦИЯ) ----------

    def _pick_track_by_stopper(self, table: dict, slot: int, track_idx: int) -> str:
        """Детерминированный выбор гравированной дорожки кольца по текущему положению стопора (0..3)."""
        choices = table.get(slot, [('', 1)])
        return choices[track_idx % len(choices)][0]

    def encode_node(
        self,
        target_node_id: int,
        prefix_mod: int = 1,
        stateful: bool = True,
        homophonic: bool = False,
        rng=None,
    ) -> str:
        cur_stopper = self._stopper_index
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

        if not homophonic:
            return f"{self.REV_R1.get(prefix_mod, 'o')}{self.REV_R2[r2]}{self.REV_R3[r3]}{self.REV_R4[r4]}"

        p1 = self._pick_track_by_stopper(self.HOMOPHONES_R1, prefix_mod, cur_stopper)
        p2 = self._pick_track_by_stopper(self.HOMOPHONES_R2, r2, cur_stopper)
        p3 = self._pick_track_by_stopper(self.HOMOPHONES_R3, r3, cur_stopper)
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


# ---------- ПАРСЕР КОРПУСА ZL3b-n.txt (IVTFF 2.0) ----------
# ---------- ПАРСЕР КОРПУСА ZL3b-n.txt (IVTFF 2.0) ----------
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


def analyze_corpus(corpus_path: Path):
    codec = RosetteVolvelleCodec(use_rosette_graph=True)
    line_pattern = re.compile(r"^<(f\d+[rv]\d*)\.([^;>]+)(?:;([^>]+))?>\s+(.*)$")

    balneo_valves = Counter()
    zodiac_nodes = Counter()
    balneo_by_folio = defaultdict(list)
    total_words = 0
    total_full_resets = 0
    total_soft_shifts = 0
    total_line_resets = 0
    total_margin_keys = 0
    control_ops = Counter()
    skipped_word_counts = Counter()

    pending_margin_key: str | None = None
    last_folio = ''

    with corpus_path.open("r", encoding="utf-8", errors="ignore") as f_in, \
         Path("decoded_manuscript.txt").open("w", encoding="utf-8") as f_out:

        f_out.write("=== VOYNICH ROSETTE (GRAPH 3x3) -> VOLVELLE CODE STREAM ===\n")

        for line in f_in:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            match = line_pattern.match(line)
            if not match:
                continue

            folio, locus, transcriber, raw_text = match.groups()
            if transcriber and transcriber != "H":
                continue

            if folio != last_folio:
                pending_margin_key = None
                last_folio = folio

            is_paragraph_start = (",@P" in locus) or ("<%>" in raw_text)
            has_end_of_thought = ("<$>" in raw_text)

            clean_text = re.sub(r"\{[^}]*\}", "", raw_text)
            clean_text = re.sub(r"<[^>]*>", "", clean_text)
            clean_text = re.sub(r"\[([^:\]]+):[^\]]+\]", r"\1", clean_text)
            clean_text = re.sub(r"[.,]+", " ", clean_text)

            words = re.findall(r"[a-zA-Z]+", clean_text)
            if not words:
                continue

            # Если это одиночный маргинальный ключ писца (*L0 / @L0), запоминаем его как уставку для следующей строки
            if "L0" in locus and len(words) == 1 and words[0].lower() in codec.CONTROL_SINGLES:
                pending_margin_key = words[0].lower()
                total_margin_keys += 1
                f_out.write(f"[{folio}.{locus}] [MARGIN_KEY:{pending_margin_key}]\n")
                continue

            folio_num = int(re.search(r"\d+", folio).group())
            is_label = any(tag in locus for tag in (".Ln", ".Lt", ".Lz", ".Lp", ",@L", ",+L", ",=L"))

            # Разворачиваем только те слипшиеся слова, которые не разбираются целиком
            expanded_words = []
            for tok in words:
                try:
                    # Пробный разбор без изменения состояния
                    w_low = tok.lower()
                    if len(w_low) == 1 and w_low in codec.CONTROL_SINGLES:
                        expanded_words.append(tok)
                    else:
                        expanded_words.append(tok)
                except ValueError:
                    expanded_words.extend(_split_compound_voynich_word(tok))

            decoded_line = []
            word_index_in_line = 0
            last_idx = len(expanded_words) - 1

            for idx, tok in enumerate(expanded_words):
                is_new_entry = is_paragraph_start and (word_index_in_line == 0)
                is_line_end = (idx == last_idx)
                use_margin = pending_margin_key if (word_index_in_line == 0 and "P" in locus) else None

                g_st, _ = codec.detect_gallows_command(tok)
                is_long_gallows = (word_index_in_line == 0) and (g_st is not None)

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
                    # Пробуем разбить слипшееся слово на два компонента
                    parts = _split_compound_voynich_word(tok)
                    if len(parts) > 1:
                        part_ok = True
                        for p_i, part in enumerate(parts):
                            try:
                                sub_dec = codec.decode_word(
                                    part,
                                    is_new_entry=(is_new_entry and p_i == 0),
                                    is_long_gallows=(is_long_gallows and p_i == 0),
                                    is_line_end=(is_line_end and p_i == len(parts) - 1),
                                    margin_key=(use_margin if p_i == 0 else None),
                                )
                                if use_margin and p_i == 0:
                                    pending_margin_key = None
                                total_words += 1
                                word_index_in_line += 1
                                decoded_line.append(f"{sub_dec['payload']}({sub_dec['label']}:{sub_dec['stopper']})")
                            except ValueError:
                                part_ok = False
                                break
                        if part_ok:
                            continue
                    skipped_word_counts[tok.lower()] += 1
                    continue

                if dec.get('is_control'):
                    decoded_line.append(dec['label'])
                    control_ops[dec['label']] += 1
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
        "total_margin_keys_applied": total_margin_keys,
        "total_soft_shifts_on_end_marker": total_soft_shifts,
        "total_line_resets_on_m": total_line_resets,
        "control_commands_executed": dict(control_ops.most_common()),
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
        f"Полных сбросов: {total_full_resets}. Маргинальных ключей: {total_margin_keys}. "
        f"Сдвигов на <$>: {total_soft_shifts}. Управляющих команд: {total_line_resets}. "
        f"Совпадающих узлов: {len(shared_node_ids)}"
    )


if __name__ == "__main__":
    input_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("voynich_corpus.txt")
    analyze_corpus(input_file)