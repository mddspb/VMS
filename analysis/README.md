# Аналитические скрипты

Основные отчётные скрипты запускаются из корня репозитория как Python-модули. Они читают `voynich_corpus.txt` или исходный HTML в корне и обновляют обозначенные машинно-генерируемые блоки README. Подробные отчёты сохраняются в `docs/`.

| Скрипт | Назначение | Результат |
| :--- | :--- | :--- |
| `verify_codec_mechanics.py` | Перебор периодов стопора и сравнение метрик декодирования | Таблица в блоке `STOPPER_STATS`; `docs/STOPPER_PERIOD_ANALYSIS.md` |
| `benchmark_new_codec_generation.py` | Сравнение корпуса, round-trip кодека и синтетической генерации | Блок `CODEC_BENCHMARK`; `docs/CODEC_GENERATION_BENCHMARK.md` |
| `test_book_cipher_invariants.py` | Энтропия слов, адресов и узлов; аудит подписей и повторяющихся триграмм | Блок `BOOK_INVARIANTS`; `docs/BOOK_CIPHER_INVARIANTS.md` |
| `analyze_address_grammar.py` | Позиционные роли адресов, направленность биграмм и зона `1.3.*` | Блок `ADDRESS_GRAMMAR`; JSON-граф и `docs/ADDRESS_GRAMMAR_ANALYSIS.md` |
| `analyze_ponzi_frequencies.py` | Частоты лексических шаблонов в латинском слое *Alchemical Herbal* | Блок `PONZI_FREQUENCIES`; `docs/PONZI_FREQUENCIES.md` с полными частотами |
| `analyze_corpus_statistics.py` | Энтропия, индекс совпадений, показатель Ципфа и тематическая неоднородность корпуса | Блок `STATS`; `docs/STATISTICAL_VALIDATION.md` |

Общая статистика корпуса включена в основной workflow и запускается из корня репозитория командой `python -m analysis.analyze_corpus_statistics`.

Запуск отчётов локально:

```bash
python -m analysis.verify_codec_mechanics
python -m analysis.benchmark_new_codec_generation
python -m analysis.test_book_cipher_invariants
python -m analysis.analyze_address_grammar
python -m analysis.analyze_ponzi_frequencies
python -m analysis.analyze_corpus_statistics
```
