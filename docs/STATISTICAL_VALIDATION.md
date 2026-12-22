### Automated Statistical Validation of the Corpus (`analysis/analyze_corpus_statistics.py`)

* **Processed corpus size:** `5,146` lines, `36,525` tokens, and `1,407` active volvelle cells (of `1,728` possible).
* **Coverage by verified and anchored nodes (`VERIFIED` + `ANCHORED`):** **`9,410` tokens (`25.8%` of the corpus)**.
* **Balance between semantic content and grammatical framing:**
  * Content lexemes (`R1 ∈ {2, 3, 4, 6, 7}` — plants, vessels, operations, measures, symptoms/zodiac): **`17,953` tokens (`49.2%`)**.
  * Grammatical and rubrication framework (`R1 ∈ {1, 5, 8}` — incipits, smoothing links, clauses, dosages): **`18,572` tokens (`50.8%`)**.
* **Thematic heterogeneity across sections (a $\chi^2$ test of the distribution of eight sectors across six manuscript sections):** $\chi^2 = 3,378.8$ with $\text{df} = 35$ ($p < 10^{-10}$), statistically rejecting the hypothesis of homogeneous random text.

| Representation level | Unique units | Entropy $H_1$ (bits) | Conditional entropy $H_2$ (bits) | Random-noise $H_2$ | Zipf exponent $\alpha$ | Index of coincidence (IoC) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1a. EVA (character level)** | `26` | `3.8596` | `2.0918` | — | — | `0.07726` |
| **1b. EVA (word-form level)** | `8,081` | `10.4668` | — | — | `0.9116` | `0.00315` |
| **2. Volvelle addresses (`R1.R2.R3.R4`)** | `1,407` | `9.1091` | `5.0837` | `5.6024` | `0.7474` | `0.00292` |
| **3. Latin text (after homophone consolidation)** | `194` | `5.6247` | `5.0687` | `5.3064` | `1.7921` | `0.03703` |
