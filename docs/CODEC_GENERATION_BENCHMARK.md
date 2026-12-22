### Corpus, Round-Trip, and Generation Comparison

Sample: the first 15,000 corpus words; generation is reproducible (`seed=42`).

| Metric | Original ZL3b | Round-trip codec | Autonomous generation |
| :--- | ---: | ---: | ---: |
| H1 (bits) | 3.8571 | 3.8797 | 3.8608 |
| H2 (bits) | 2.2538 | 2.5337 | 2.4723 |
| Mean word length | 4.91 | 6.89 | 7.64 |
| TTR | 0.3077 | 0.2187 | 0.2905 |
| Unique words | 4616 | 3245 | 4357 |
