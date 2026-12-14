# Латинские рецептурные формулы XV века для восстановления номенклатора (из «Алхимического травника»)

Список настоящих латинских слов XV века, выписанных из старинного лечебника
**«Алхимический травник»** (*Herbarium Alchemistarum*) — 98 глав о лекарственных травах.
Ближайшие по месту и времени рукописи:

* **Bodley Canon. Misc. 408** — Милан, 1378.
* **Florence BBU 106** — Северная Италия, первая половина XV века.
* Транскрипция и перевод: Marco Ponzi, ViridisGreen
  («A transcription and translation of the so-called "Alchemical herbal"»).

Это лечебник той же эпохи и того же края, что и рукопись MS 408, которую мы расшифровываем, —
и в нём есть готовые латинские слова для заполнения пустых секторов номенклатора.

> **Важно:** это список **кандидатов** для восстановления значений ячеек, а не
> окончательное назначение конкретному адресу `R1.R2.R3.R4`. Точную привязку формы к адресу
> следует подтверждать по окружению в `docs/voynich_decoded_corpus.jsonl`.

---

## 1. Глаголы обработки сырья (сектор `R1 = 3`)

Сейчас 197 ячеек сектора сводятся к пяти общим тегам (`coque`, `tere`, `misce`, `applica`,
`praepara`). Ниже — реальные глагольные формы из травника, которыми можно развести
повторяющиеся адреса (ср. пару `3.7.2.5` и `3.5.1.7`, которые в текущей сборке обе читаются
как `tere`).

| Латинская форма | Значение | Контекст в травнике | Вхождений в травнике |
|---|---|---|---:|
| `accipe` / `accipiat` | возьми | `Accipe folia et radices…` | 158 |
| `pista` / `pistet` / `pistentur` | истолки, разотри (от *pinsere*) | `…et pistet eam et faciat emplastrum` | 31 |
| `tunde` | истолки (грубо, в ступке) | парный к *contere* в рефренах | 0 |
| `contere` | разотри (в порошок) | парный к *tunde* в рефренах | 0 |
| `pulveriza` / `fac pulverem` | растолки в порошок | `…fac pulverem et de pulvere pone in vulneribus` | 56 |
| `coque` | вари | `…et coque eam cum vino vermegio` | 24 |
| `fac bullire` | вскипяти, доведи до кипения | `…omnia ista fac bullire simul` | 5 |
| `misce` / `misceantur` | смешай | `…insimul misce et coque cum ovis` | 11 |
| `incorporentur` | смешай до однородности | `…tantum quod incorporentur` | 2 |
| `infunde` / `tempera` | настои / разведи | `…tempera cum aceto` | 2 (*tempera*) |
| `distilla` (→ `aqua distillata`) | перегони | `…fac aquam distillatam` | 1 |
| `emplastra` / `emplastretur` | наложи пластырь | `…emplastrentur super morsuram` | 31 |
| `pone` | положи | `…pone super feritam` | 50 |
| `unge` | намажь | `…unge os fractum` | 3 |
| `confricet` | натри | `…confricet linguam superius et inferius` | 1 |
| `calefac` / `calida` | нагрей | `…calefac ad ignem… sic calidam pone` | 7 |
| `da bibere` / `da comedere` | дай выпить / съесть | `…da ei bibere cum bono vino` | — |
| `comede` / `bibe` | ешь / пей | `…comede ieiuno stomacho` | 15 / 14 |
| `collige` / `colligitur` | собери / собирается | `Colligitur de mense maii` | 24 |

> Частотность посчитана скриптом `analyze_ponzi_frequencies.py` по латинскому слою травника
> (`docs/alchemical_herbal_latin.txt`): `0` — форма в тексте не встретилась, `—` — не считалось
> отдельной конструкцией.

---

## 2. Меры веса, объёма и дозировки (секторы `R1 = 4`, `R1 = 8`)

| Латинская форма | Значение | Вхождений в травнике |
|---|---|---:|
| `uncia` / `onzia` | унция (≈ 27 г) | 10 |
| `libra`; `media libra` | фунт; полфунта | 2 |
| `drachma` | драхма (1/8 унции) | 0 |
| `scrupulus` | скрупул (1/24 унции) | 0 |
| `granum` | гран | 1 |
| `cyatus` | киаф (жидкая мера) | 2 |
| `manipulus` | горсть, пучок | 0 |
| `pugillus` | щепотка | 0 |
| `branchata` | охапка, горсть | 1 |
| `media octava` | 1/8 унции | 3 |
| `quartum` | четверть унции | 5 |
| `quantum satis` | сколько потребуется | — |
| `per spatium … dierum` | в течение N дней | 66 |
| `in mane et in sero` | утром и вечером | — |
| `ieiuno stomacho` | натощак | — |
| `per dies XX` / `ad dies` | ежедневно N раз / до N дней | — |

> Частотность посчитана тем же скриптом `analyze_ponzi_frequencies.py` (`0` — форма в тексте
> не встретилась; `—` — не считалось отдельно). Заметь: `drachma`, `scrupulus`, `manipulus`,
> `pugillus` в травнике **не встречаются** — это книжные меры, а не реальные формы источника.

---

## 3. Финальные формулы прописей (сектор `R1 = 5`)

| Латинская форма | Значение |
|---|---|
| `probatum est` / `est probatum` / `hoc probatum est` | проверено |
| `experimentum verissimum` | вернейший опыт |
| `sanabitur` / `sanatur` / `curatur` | исцелится |
| `liberabitur` | освободится (от недуга) |
| `saldabitur` / `saldatur` | заживёт (рана) |
| `removet dolorem` | снимает боль |
| `nascitur in…` | растёт в… |
| `colligitur de mense…` | собирается в месяц… |

---

## 4. Симптомы и показания (сектор `R1 = 6`)

| Латинская форма | Значение |
|---|---|
| `dolorem capitis` | головная боль |
| `dolorem dentium` | зубная боль |
| `dolorem ventris` | боль в животе |
| `dolorem splenis` | боль в селезёнке |
| `dolorem renum et flanchi` | боль почек и бока |
| `dolorem cordis et stomachi` | боль сердца и желудка |
| `febrem` (*tertianam / quartanam*) | лихорадка (трёх-/четырёхдневная) |
| `ydropicus` | водянка |
| `surdus` | глухота |
| `maculam oculorum` | пятна на глазах (бельмо) |
| `morbum caducum` | эпилепсия (падучая) |
| `morsuram serpentis` | укус змеи |
| `tussim` | кашель |
| `stricturam pectoris` | стеснение в груди |
| `guttas frigidas` | холодная подагра |
| `malum lapidis` | каменная болезнь |
| `fluxum corporis` | расстройство (понос) |
| `vulnera` / `ferita` | раны |

---

## 5. Растения (*Simplicia*, сектор `R1 = 7`) — совпадения с номенклатором

| Название в травнике | Современная идентификация | Связь с MS 408 |
|---|---|---|
| `Consolida major` / `Consolida minor` | Окопник (*Symphytum*) | **уже внесено** (`7.3.2.3`, `7.5.3.4`) — наш PR |
| `Mandragora` (*Luza mandragola*) | Мандрагора (*Mandragora officinarum*) | кандидат для листа мандрагоры |
| `Genziana minor` / `maior` | Горечавка (*Gentiana*) | кандидат для «корневых» листов |
| `Pionia` / `Pionica` | Пион (*Paeonia*) | кандидат для `f39v` |
| `Absintium` | Полынь горькая (*Artemisia absinthium*) | — |
| `Menta` | Мята (*Mentha*) | — |
| `Serpentina` | Змеевик / горец | кандидат «от укуса змеи» |
| `Palma Christi` | Клещевина (*Ricinus communis*) | — |
| `Salsifica` | Козлобородник (*Tragopogon*) | — |
| `Trifolio` | Трилистник | — |
| `Lunaria` | Лунник (*Lunaria*) | — |
| `Oculus Domini` | «глаз господень» | — |
| `Sigillo de Sancta Maria` | Купена / соломонова печать (*Polygonatum*) | — |

---

## 6. Источники

* Marco Ponzi (ViridisGreen), «A transcription and translation of the so-called
  "Alchemical herbal"» — латинский текст 98 глав с переводом, по манускриптам
  Bodley Canon. Misc. 408 и Florence BBU 106.
* Сопутствующие материалы по Джованни Фонтане (авторскому кандидату):
  * Marco Ponzi, «The mnemonic snake in "Secretum de Thesauro" (Giovanni Fontana, 1430 ca)».
  * S. Tomokiyo (cryptiana), «Giovanni Fontana's "Cipher Disk" (ca. 1430) in an Encrypted
    Booklet» — расшифровка Battisti & Battisti (1984) как эталон для сравнения.
