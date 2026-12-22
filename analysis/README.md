# Analytical Scripts

The primary reporting scripts are executed from the repository root as Python modules. They read `voynich_corpus.txt` or the source HTML in the root directory and update the designated machine-generated blocks in `README.md`. Detailed reports are saved in `docs/`.

| Script | Purpose | Output |
| :--- | :--- | :--- |
| `verify_codec_mechanics.py` | Sweeps stopper ratchet periods and compares decoding metrics | Table in the `STOPPER_STATS` block; `docs/STOPPER_PERIOD_ANALYSIS.md` |
| `benchmark_new_codec_generation.py` | Compares the original corpus, round-trip codec output, and synthetic generation | `CODEC_BENCHMARK` block; `docs/CODEC_GENERATION_BENCHMARK.md` |
| `test_book_cipher_invariants.py` | Computes word, address, and node entropies; audits standalone labels and repeated trigrams | `BOOK_INVARIANTS` block; `docs/BOOK_CIPHER_INVARIANTS.md` |
| `analyze_address_grammar.py` | Analyzes positional address roles, bigram directionality, and the `1.3.*` zone | `ADDRESS_GRAMMAR` block; JSON graph and `docs/ADDRESS_GRAMMAR_ANALYSIS.md` |
| `analyze_corpus_statistics.py` | Computes entropy, index of coincidence, Zipf exponent, and cross-section heterogeneity | `STATS` block; `docs/STATISTICAL_VALIDATION.md` |

Overall corpus statistics are integrated into the main workflow and executed from the repository root via `python -m analysis.analyze_corpus_statistics`.

Running the reports locally:

```bash
python -m analysis.verify_codec_mechanics
python -m analysis.benchmark_new_codec_generation
python -m analysis.test_book_cipher_invariants
python -m analysis.analyze_address_grammar
python -m analysis.analyze_corpus_statistics
```
