# Сектор R1 = 4: семантическая свертка (19 мер/режимов на 81 омофон)

При шаге храповика `PERIOD = 1` одна и та же аптекарская мера при повороте стопора на 90° раскладывается на несколько ячеек-омофонов. Поэтому 81 активный узел сектора `R1 = 4` (173 токена) сворачивается в **19 базовых смысловых типов**, сопоставленных с североитальянским травником *Alchemical Herbal* (Marco Ponzi).

## 1. Сводная таблица смыслов и сверка пропорций с Понци

| Подкласс | Базовая латинская мера / режим | Узлов-омофонов | Токенов в Войниче | Встречаемость в *Alchemical Herbal* (Понци) | Узлы вольвеллы (частота) |
| :--- | :--- | :---: | :---: | :--- | :--- |
| `MENSURA / PONDUS_PARS` | **onzias decem** | 7 | 26 | 3 главы (гл. 7, 13, 23) | 4.9.2.5 (19), 4.6.3.1 (2), 4.1.2.5 (1), 4.5.1.7 (1), 4.7.2.1 (1), 4.8.3.6 (1), 4.9.3.1 (1) |
| `MENSURA / PONDUS_PARS` | **onzias tres** | 6 | 24 | 2 главы (гл. 8, 36) | 4.2.3.3 (18), 4.6.3.4 (2), 4.1.3.4 (1), 4.5.3.2 (1), 4.7.2.2 (1), 4.8.3.7 (1) |
| `TEMPUS / REGIMEN` | **per spatium XV dierum** | 4 | 17 | 25 глав (абсолютный лидер сроков в Понци) | 4.8.2.2 (13), 4.7.1.8 (2), 4.3.3.4 (1), 4.7.1.7 (1) |
| `TEMPUS / REGIMEN` | **per spatium XXX dierum** | 4 | 15 | 8 глав (гл. 1, 2, 7, 17, 54, 64, 70, 71) | 4.1.2.8 (11), 4.7.2.7 (2), 4.5.1.6 (1), 4.7.3.2 (1) |
| `MENSURA / PONDUS_PARS` | **mediam unziam** | 6 | 10 | 10 глав (гл. 80–96, самая частая доза) | 4.3.1.3 (4), 4.6.3.5 (2), 4.2.2.2 (1), 4.6.1.1 (1), 4.7.2.6 (1), 4.8.3.8 (1) |
| `MENSURA / PONDUS_PARS` | **onzam unam** | 6 | 9 | 2 главы (гл. 71, 92) | 4.2.1.8 (3), 4.8.1.3 (2), 4.2.2.3 (1), 4.6.1.3 (1), 4.7.2.8 (1), 4.9.1.3 (1) |
| `MENSURA / PONDUS_PARS` | **mediam libram** | 6 | 9 | 2 главы (гл. 8, 71) | 4.3.2.8 (3), 4.8.1.8 (2), 4.3.2.5 (1), 4.6.1.8 (1), 4.7.3.1 (1), 4.9.2.1 (1) |
| `MENSURA / PONDUS_PARS` | **unum quartum** | 6 | 9 | 2 главы (гл. 83, 90) | 4.8.3.2 (3), 4.8.2.8 (2), 4.3.2.6 (1), 4.6.2.2 (1), 4.7.3.4 (1), 4.9.2.2 (1) |
| `MENSURA / PONDUS_PARS` | **totidem / cuiuslibet rei** | 6 | 8 | 2 главы (гл. 36, 68) | 4.9.1.2 (3), 4.1.1.2 (1), 4.4.2.3 (1), 4.6.3.6 (1), 4.7.3.7 (1), 4.9.2.6 (1) |
| `TEMPUS / REGIMEN` | **per spatium X dierum** | 4 | 7 | 10 глав (гл. 7, 25, 36, 39, 46, 60, 62, 78, 79, 90) | 4.5.1.3 (3), 4.8.1.7 (2), 4.5.2.5 (1), 4.8.2.5 (1) |
| `TEMPUS / REGIMEN` | **per spatium III dierum** | 4 | 7 | 4 главы (гл. 7, 8, 16, 53) | 4.5.3.1 (3), 4.8.2.6 (2), 4.5.2.8 (1), 4.8.3.4 (1) |
| `MENSURA / PONDUS_PARS` | **per tres vices / quater aut quinquies** | 6 | 7 | 3 главы (гл. 40, 88, 90) | 4.4.2.5 (2), 4.1.1.5 (1), 4.5.1.2 (1), 4.7.1.4 (1), 4.8.2.7 (1), 4.9.2.8 (1) |
| `TEMPUS / REGIMEN` | **per spatium V dierum** | 4 | 6 | 4 главы (гл. 22, 37, 41, 45) | 4.6.1.5 (3), 4.1.2.1 (1), 4.5.3.5 (1), 4.9.2.3 (1) |
| `MENSURA / VOLUMEN` | **duos cyatos** | 2 | 4 | 1 глава (гл. 13) | 4.7.2.4 (3), 4.5.2.6 (1) |
| `MENSURA / VOLUMEN` | **unam branchatam** | 2 | 4 | 1 глава (гл. 21) | 4.9.3.5 (3), 4.8.3.1 (1) |
| `TEMPUS / REGIMEN` | **in mane et in sero / ieiuno stomacho** | 3 | 4 | 6+ глав (гл. 30, 44, 57, 58, 62 и др.) | 4.3.2.3 (2), 4.1.2.2 (1), 4.6.2.5 (1) |
| `TEMPUS / REGIMEN` | **per spatium trium / unius horarum** | 3 | 4 | 3 главы (гл. 15, 40, 69) | 4.6.3.7 (2), 4.2.2.4 (1), 4.7.1.6 (1) |
| `MENSURA / VOLUMEN` | **uno bochali** | 1 | 2 | 1 глава (гл. 92) | 4.3.2.7 (2) |
| `MENSURA / VOLUMEN` | **unum modicum** | 1 | 1 | 5 глав (гл. 52, 79, 81, 86, 90) | 4.1.3.8 (1) |

## 2. Полный реестр 81 ячейки сектора R1 = 4

| Узел | Топ-форма | Частота | Статус | Подкласс | Латинское значение / омофон | Левые R1 | Правые R1 |
| :--- | :--- | :---: | :---: | :--- | :--- | :--- | :--- |
| `4.9.2.5` | `qo` | 19 | `CORE` | `MENSURA / PONDUS_PARS` | *onzias decem* | R1:6, R2:4 | R1:6, R2:5 |
| `4.2.3.3` | `qo` | 18 | `CORE` | `MENSURA / PONDUS_PARS` | *onzias tres* | R1:8, R2:3 | R1:11, R3:4 |
| `4.8.2.2` | `qo` | 13 | `CORE` | `TEMPUS / REGIMEN` | *per spatium XV dierum* | R1:7, R3:1 | R1:5, R7:2 |
| `4.1.2.8` | `qo` | 11 | `CORE` | `TEMPUS / REGIMEN` | *per spatium XXX dierum* | R5:2, R1:2 | R1:7, R2:2 |
| `4.3.1.3` | `qeeey` | 4 | `CORE` | `MENSURA / PONDUS_PARS` | *mediam unziam* | R1:2, R3:1 | R7:1, R1:1 |
| `4.2.1.8` | `qy` | 3 | `CORE` | `MENSURA / PONDUS_PARS` | *onzam unam* | R6:1, R3:1 | R1:3 |
| `4.3.2.8` | `qeedy` | 3 | `CORE` | `MENSURA / PONDUS_PARS` | *mediam libram* | R5:1, R7:1 | R4:1, R3:1 |
| `4.5.1.3` | `qkol` | 3 | `CORE` | `TEMPUS / REGIMEN` | *per spatium X dierum* | R1:1, R5:1 | R5:1, R1:1 |
| `4.5.3.1` | `qcthdys` | 3 | `CORE` | `TEMPUS / REGIMEN` | *per spatium III dierum* | R1:3 | R5:2 |
| `4.6.1.5` | `qek` | 3 | `CORE` | `TEMPUS / REGIMEN` | *per spatium V dierum* | R5:2, R2:1 | R2:2, R1:1 |
| `4.7.2.4` | `qekey` | 3 | `CORE` | `MENSURA / VOLUMEN` | *duos cyatos* | R7:1, R1:1 | R1:2, R7:1 |
| `4.8.3.2` | `qeeey` | 3 | `CORE` | `MENSURA / PONDUS_PARS` | *unum quartum* | R1:2, R2:1 | R1:2, R2:1 |
| `4.9.1.2` | `qy` | 3 | `CORE` | `MENSURA / PONDUS_PARS` | *totidem / cuiuslibet rei* | R6:1, R3:1 | R7:1, R3:1 |
| `4.9.3.5` | `qeedar` | 3 | `CORE` | `MENSURA / VOLUMEN` | *unam branchatam* | R1:2, R3:1 | R1:1, R2:1 |
| `4.3.2.3` | `qar` | 2 | `homophone #1` | `TEMPUS / REGIMEN` | *homophone #1 of in mane et in sero / ieiuno stomacho* | R5:1, R3:1 | R2:1, R7:1 |
| `4.3.2.7` | `qeykeey` | 2 | `homophone #1` | `MENSURA / VOLUMEN` | *homophone #1 of uno bochali* | R1:1, R2:1 | R6:1, R7:1 |
| `4.4.2.5` | `qkain` | 2 | `homophone #1` | `MENSURA / PONDUS_PARS` | *homophone #1 of per tres vices / quater aut quinquies* | R1:1 | R1:1, R2:1 |
| `4.6.3.1` | `qetchy` | 2 | `homophone #2` | `MENSURA / PONDUS_PARS` | *homophone #2 of onzias decem* | R1:2 | R6:1, R3:1 |
| `4.6.3.4` | `qekeey` | 2 | `homophone #2` | `MENSURA / PONDUS_PARS` | *homophone #2 of onzias tres* | R1:1 | R1:1, R2:1 |
| `4.6.3.5` | `qekchdy` | 2 | `homophone #2` | `MENSURA / PONDUS_PARS` | *homophone #2 of mediam unziam* | R1:2 | R5:1, R3:1 |
| `4.6.3.7` | `qedy` | 2 | `homophone #1` | `TEMPUS / REGIMEN` | *homophone #1 of per spatium trium / unius horarum* | R3:2 | R7:1 |
| `4.7.1.8` | `qekar` | 2 | `homophone #2` | `TEMPUS / REGIMEN` | *homophone #2 of per spatium XV dierum* | R3:1 | R2:1 |
| `4.7.2.7` | `qedy` | 2 | `homophone #2` | `TEMPUS / REGIMEN` | *homophone #2 of per spatium XXX dierum* | R7:2 | R2:1 |
| `4.8.1.3` | `qekeochor` | 2 | `homophone #2` | `MENSURA / PONDUS_PARS` | *homophone #2 of onzam unam* | R1:1 | R2:1, R1:1 |
| `4.8.1.7` | `qkeeey` | 2 | `homophone #2` | `TEMPUS / REGIMEN` | *homophone #2 of per spatium X dierum* | R5:1, R1:1 | R1:1, R3:1 |
| `4.8.1.8` | `qekeody` | 2 | `homophone #2` | `MENSURA / PONDUS_PARS` | *homophone #2 of mediam libram* | R1:2 | R1:2 |
| `4.8.2.6` | `qkaiin` | 2 | `homophone #2` | `TEMPUS / REGIMEN` | *homophone #2 of per spatium III dierum* | R5:1, R2:1 | R3:2 |
| `4.8.2.8` | `qekchdy` | 2 | `homophone #2` | `MENSURA / PONDUS_PARS` | *homophone #2 of unum quartum* | R2:2 | R3:1, R2:1 |
| `4.1.1.2` | `qchor` | 1 | `homophone #2` | `MENSURA / PONDUS_PARS` | *homophone #2 of totidem / cuiuslibet rei* | R1:1 | R1:1 |
| `4.1.1.5` | `qey` | 1 | `homophone #2` | `MENSURA / PONDUS_PARS` | *homophone #2 of per tres vices / quater aut quinquies* | R1:1 | R1:1 |
| `4.1.2.1` | `qykchey` | 1 | `homophone #2` | `TEMPUS / REGIMEN` | *homophone #2 of per spatium V dierum* | R2:1 | R5:1 |
| `4.1.2.2` | `qeedy` | 1 | `homophone #2` | `TEMPUS / REGIMEN` | *homophone #2 of in mane et in sero / ieiuno stomacho* | R2:1 | — |
| `4.1.2.5` | `qchar` | 1 | `homophone #3` | `MENSURA / PONDUS_PARS` | *homophone #3 of onzias decem* | R2:1 | R8:1 |
| `4.1.3.4` | `qeeoy` | 1 | `homophone #3` | `MENSURA / PONDUS_PARS` | *homophone #3 of onzias tres* | R2:1 | R1:1 |
| `4.1.3.8` | `qeey` | 1 | `homophone #1` | `MENSURA / VOLUMEN` | *homophone #1 of unum modicum* | R1:1 | R7:1 |
| `4.2.2.2` | `qaiin` | 1 | `homophone #3` | `MENSURA / PONDUS_PARS` | *homophone #3 of mediam unziam* | R3:1 | R2:1 |
| `4.2.2.3` | `qeaiin` | 1 | `homophone #3` | `MENSURA / PONDUS_PARS` | *homophone #3 of onzam unam* | — | R1:1 |
| `4.2.2.4` | `qyoeey` | 1 | `homophone #2` | `TEMPUS / REGIMEN` | *homophone #2 of per spatium trium / unius horarum* | R5:1 | R5:1 |
| `4.3.2.5` | `qaiin` | 1 | `homophone #3` | `MENSURA / PONDUS_PARS` | *homophone #3 of mediam libram* | R2:1 | R2:1 |
| `4.3.2.6` | `qykaiin` | 1 | `homophone #3` | `MENSURA / PONDUS_PARS` | *homophone #3 of unum quartum* | R7:1 | R1:1 |
| `4.3.3.4` | `qchodal` | 1 | `homophone #3` | `TEMPUS / REGIMEN` | *homophone #3 of per spatium XV dierum* | R5:1 | R5:1 |
| `4.4.2.3` | `qekal` | 1 | `homophone #3` | `MENSURA / PONDUS_PARS` | *homophone #3 of totidem / cuiuslibet rei* | R1:1 | R1:1 |
| `4.5.1.2` | `qkor` | 1 | `homophone #3` | `MENSURA / PONDUS_PARS` | *homophone #3 of per tres vices / quater aut quinquies* | — | R1:1 |
| `4.5.1.6` | `qckhy` | 1 | `homophone #3` | `TEMPUS / REGIMEN` | *homophone #3 of per spatium XXX dierum* | R2:1 | R1:1 |
| `4.5.1.7` | `qckhedy` | 1 | `homophone #4` | `MENSURA / PONDUS_PARS` | *homophone #4 of onzias decem* | — | R1:1 |
| `4.5.2.5` | `qkar` | 1 | `homophone #3` | `TEMPUS / REGIMEN` | *homophone #3 of per spatium X dierum* | R1:1 | — |
| `4.5.2.6` | `qcthy` | 1 | `homophone #2` | `MENSURA / VOLUMEN` | *homophone #2 of duos cyatos* | R7:1 | R7:1 |
| `4.5.2.8` | `qekaiin` | 1 | `homophone #3` | `TEMPUS / REGIMEN` | *homophone #3 of per spatium III dierum* | R1:1 | R1:1 |
| `4.5.3.2` | `qckhedy` | 1 | `homophone #4` | `MENSURA / PONDUS_PARS` | *homophone #4 of onzias tres* | R6:1 | R5:1 |
| `4.5.3.5` | `qckham` | 1 | `homophone #3` | `TEMPUS / REGIMEN` | *homophone #3 of per spatium V dierum* | R7:1 | — |
| `4.6.1.1` | `qkoshey` | 1 | `homophone #4` | `MENSURA / PONDUS_PARS` | *homophone #4 of mediam unziam* | R1:1 | R3:1 |
| `4.6.1.3` | `qekeoldy` | 1 | `homophone #4` | `MENSURA / PONDUS_PARS` | *homophone #4 of onzam unam* | R1:1 | R3:1 |
| `4.6.1.8` | `qekaiin` | 1 | `homophone #4` | `MENSURA / PONDUS_PARS` | *homophone #4 of mediam libram* | R1:1 | R3:1 |
| `4.6.2.2` | `qekchdy` | 1 | `homophone #4` | `MENSURA / PONDUS_PARS` | *homophone #4 of unum quartum* | R3:1 | R2:1 |
| `4.6.2.5` | `qetam` | 1 | `homophone #3` | `TEMPUS / REGIMEN` | *homophone #3 of in mane et in sero / ieiuno stomacho* | R2:1 | — |
| `4.6.3.6` | `qepoepy` | 1 | `homophone #4` | `MENSURA / PONDUS_PARS` | *homophone #4 of totidem / cuiuslibet rei* | R1:1 | R1:1 |
| `4.7.1.4` | `qkoy` | 1 | `homophone #4` | `MENSURA / PONDUS_PARS` | *homophone #4 of per tres vices / quater aut quinquies* | R6:1 | R6:1 |
| `4.7.1.6` | `qepchey` | 1 | `homophone #3` | `TEMPUS / REGIMEN` | *homophone #3 of per spatium trium / unius horarum* | R1:1 | R7:1 |
| `4.7.1.7` | `qeteiiin` | 1 | `homophone #4` | `TEMPUS / REGIMEN` | *homophone #4 of per spatium XV dierum* | R1:1 | R5:1 |
| `4.7.2.1` | `qcthy` | 1 | `homophone #5` | `MENSURA / PONDUS_PARS` | *homophone #5 of onzias decem* | R2:1 | R2:1 |
| `4.7.2.2` | `qetchdy` | 1 | `homophone #5` | `MENSURA / PONDUS_PARS` | *homophone #5 of onzias tres* | R2:1 | R2:1 |
| `4.7.2.6` | `qsain` | 1 | `homophone #5` | `MENSURA / PONDUS_PARS` | *homophone #5 of mediam unziam* | R1:1 | R3:1 |
| `4.7.2.8` | `qetair` | 1 | `homophone #5` | `MENSURA / PONDUS_PARS` | *homophone #5 of onzam unam* | R2:1 | R2:1 |
| `4.7.3.1` | `qetal` | 1 | `homophone #5` | `MENSURA / PONDUS_PARS` | *homophone #5 of mediam libram* | R1:1 | R5:1 |
| `4.7.3.2` | `qsg` | 1 | `homophone #4` | `TEMPUS / REGIMEN` | *homophone #4 of per spatium XXX dierum* | R2:1 | — |
| `4.7.3.4` | `qety` | 1 | `homophone #5` | `MENSURA / PONDUS_PARS` | *homophone #5 of unum quartum* | R1:1 | R1:1 |
| `4.7.3.7` | `qckhsy` | 1 | `homophone #5` | `MENSURA / PONDUS_PARS` | *homophone #5 of totidem / cuiuslibet rei* | R1:1 | R2:1 |
| `4.8.2.5` | `qef` | 1 | `homophone #4` | `TEMPUS / REGIMEN` | *homophone #4 of per spatium X dierum* | R1:1 | — |
| `4.8.2.7` | `qekeey` | 1 | `homophone #5` | `MENSURA / PONDUS_PARS` | *homophone #5 of per tres vices / quater aut quinquies* | R2:1 | R2:1 |
| `4.8.3.1` | `qkoldy` | 1 | `homophone #2` | `MENSURA / VOLUMEN` | *homophone #2 of unam branchatam* | R3:1 | R7:1 |
| `4.8.3.4` | `qcphey` | 1 | `homophone #4` | `TEMPUS / REGIMEN` | *homophone #4 of per spatium III dierum* | R1:1 | R1:1 |
| `4.8.3.6` | `qeedeey` | 1 | `homophone #6` | `MENSURA / PONDUS_PARS` | *homophone #6 of onzias decem* | R4:1 | R2:1 |
| `4.8.3.7` | `qety` | 1 | `homophone #6` | `MENSURA / PONDUS_PARS` | *homophone #6 of onzias tres* | R7:1 | R1:1 |
| `4.8.3.8` | `qetedy` | 1 | `homophone #6` | `MENSURA / PONDUS_PARS` | *homophone #6 of mediam unziam* | — | R1:1 |
| `4.9.1.3` | `qykeeol` | 1 | `homophone #6` | `MENSURA / PONDUS_PARS` | *homophone #6 of onzam unam* | R6:1 | R1:1 |
| `4.9.2.1` | `qpol` | 1 | `homophone #6` | `MENSURA / PONDUS_PARS` | *homophone #6 of mediam libram* | R1:1 | R1:1 |
| `4.9.2.2` | `qcho` | 1 | `homophone #6` | `MENSURA / PONDUS_PARS` | *homophone #6 of unum quartum* | R3:1 | R2:1 |
| `4.9.2.3` | `qetchar` | 1 | `homophone #4` | `TEMPUS / REGIMEN` | *homophone #4 of per spatium V dierum* | R2:1 | — |
| `4.9.2.6` | `qetain` | 1 | `homophone #6` | `MENSURA / PONDUS_PARS` | *homophone #6 of totidem / cuiuslibet rei* | R3:1 | R2:1 |
| `4.9.2.8` | `qctheed` | 1 | `homophone #6` | `MENSURA / PONDUS_PARS` | *homophone #6 of per tres vices / quater aut quinquies* | R3:1 | R1:1 |
| `4.9.3.1` | `qfol` | 1 | `homophone #7` | `MENSURA / PONDUS_PARS` | *homophone #7 of onzias decem* | R2:1 | R1:1 |
