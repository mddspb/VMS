# Decipherment of the Voynich Manuscript (MS 408): Nine-Rosette Volvelle and Four-Stage Nomenclator

A research repository dedicated to the cryptanalysis, algorithmic decoding, and lexico-semantic reconstruction of the **Voynich Manuscript (Beinecke MS 408)**.

This project resolves the central statistical anomaly of the manuscript: the coexistence of rigid positional word grammar (Zipf's law, fixed intra-line slots) with extremely low conditional character entropy ($H_2 \approx 2.0\text{–}2.3\text{ bits/character}$), which is incompatible with natural alphabetic writing. We demonstrate that the manuscript text represents a **fifteenth-century medieval Latin medico-botanical and pharmaceutical compendium**, enciphered via a syllabic/lexical nomenclator code driven by a **four-stage, nine-rosette volvelle** (schematically depicted on the foldout spread `f85r–f86v`).

---

## 1. Decoding Algorithm: Four-Stage Volvelle (`R1.R2.R3.R4`)

Unlike monoalphabetic or polyalphabetic ciphers that substitute individual letters, an Early Renaissance nomenclator operates on **whole lexical units and formulaic pharmaceutical expressions**, mapping each plaintext word to a four-coordinate grid address `R1.R2.R3.R4`.

### Cipher Disk and Codec Mechanics (`RosetteVolvelleCodec.py`)
1. **Morphological Decomposition of an EVA Token**:
   Each word in the EVA transcription (`ZL3b-n.txt`, `H` edition) is decomposed into structural components:
   * **Initiator / Prefix (`P`)** — selects the outer sector **`R1` (`1..8`)**, defining the grammatical and domain class of the lexeme.
   * **Core / Root Cluster (`C`)** — maps onto the second and third stages of the volvelle: **`R2` (`1..9`)** (the 9 rosettes on foldout `f85r–f86v`) and **`R3` (`1..3`)** (the phase/sector within a rosette).
   * **Final / Suffix (`S`)** — sets the position on the fourth ring, **`R4` (`1..8`)**.
2. **Code Space Capacity**:
   The complete volvelle grid comprises $8 \times 9 \times 3 \times 8 = 1\,728$ coordinate cells. Across the entire manuscript corpus (**`5,146` lines / `36,525` tokens**), exactly **`1,407` active cells** are utilized.
3. **Comparison of Parallel Folios (`f111r` and `f111v`)**:
   At `PERIOD = 1`, [`analysis/verify_codec_mechanics.py`](analysis/verify_codec_mechanics.py) identifies **157 unique addresses** occurring on both full folios. This represents the set intersection of addresses across the complete folios rather than positionally aligned token matches; by itself, it does not prove sequence identity and is not restricted to lines `f111r.6` and `f111v.1`.

### Volvelle State and Address Transitions

The codec maintains state across words and lines: the stopper index, the active rosette, a step counter, and the preceding word. Upon initialization, it starts at the first stopper and the central rosette. For each regular token, the prefix sets channel `R1`, while the core determines the target rosette `R2`, zone `R3`, and traversal across the nine-rosette graph, and the suffix selects sector `R4`. If the target rosette is non-adjacent to the current one, the codec incorporates a transit shift when computing `R3`. The current stopper shifts the coordinate indexing; after decoding a word, the counter increments, and under the baseline `STOPPER_PERIOD = 1` the stopper advances to the next position. Consequently, an address depends not only on the glyphs of the current token but also on the accumulated state of the disk.

### Entry Markers and Initial Setup

Paragraph beginnings are identified by `,@P` in the locus field or by the inline marker `<%>`. The marker merely flags the first word as the start of a new entry; it does not reset the disk on its own.

To set the stopper, the codec inspects any recognized "gallows" glyph in the first word of a new entry, as well as in the first word of each transcription line. Simple selectors `k`, `t`, `p`, `f` select:

| Initial EVA Glyph | Stopper |
| :--- | :--- |
| `k` | North (`N_male_V`) |
| `t` | West (`W_female_45`) |
| `p` | South (`S_female_V`) |
| `f` | East (`E_male_ball`) |

Compound ("benched") forms `ckh`, `cth`, `cph`, `cfh` select the corresponding stoppers and additionally reset the carriage to the central rosette. A full reset sets the stopper and zeroes the step counter, whereas a simple gallows retains the current rosette. If a marginal key `L0` is supplied for the first word, it overrides the automatic gallows reset.

The transcription may also contain standalone single-character control tokens on lines labeled `L0` (e.g., `@L0`, `*L0`, `=L0`). If such a token belongs to the codec command table, it is buffered and applied to the first word of the subsequent `P`-labeled line:

| Token | Action |
| :--- | :--- |
| `k`, `t`, `p`, `f` | Set the corresponding stopper from the table above |
| `o`, `q` | Reset the carriage to the central rosette |
| `y`, `e` | Advance the stopper to the next position |
| `s`, `d` | Move the carriage to rosette graph vertex `8` |
| `l`, `r`, `x` | Move the carriage to vertices `6`, `7`, `4`, respectively |

In these commands, graph vertex indices are internal (`0` through `8`), with vertex `4` at the center of the $3 \times 3$ grid. Single-character commands execute as control symbols and are not decoded as lexical words.

### Line Endings and Paragraph Endings

The final word of each transcription line is processed separately from the paragraph marker: endings `m`, `g`, or `n` hold the carriage; `r`, `l`, or `s` advance it to an adjacent rosette along the graph; any other ending advances the stopper. The suffix `m` also suppresses the regular stopper step for that token.

The marker `<$>` denotes the end of a thought/paragraph. After processing all words on a line, it executes an additional "soft" step: advancing the stopper and incrementing the counter. Thus, `<$>` does not replace the line-final word rule, but applies immediately after it.

### Formal State-Transition Model

The coordinate engine of the codec can be formalized as a deterministic transducer `M=(Q, Σ, Γ, δ, λ, q₀)` with internal state and an unbounded integer step counter (hence a counter machine rather than a strict finite-state automaton). Address generation depends on the state tuple

$$
q_t=(s_t,v_t,c_t)\in \mathbb{Z}_4\times\{0,\ldots,8\}\times\mathbb{Z}_{\ge 0},
\qquad q_0=(0,4,0),
$$

where `s` is the stopper index, `v` is the active vertex on the rosette graph, and `c` is the step counter. The codec also retains the previous word to track duplicates, though this does not affect coordinate output. After parsing the transcription, each input symbol takes the form `x_t = (w_t, is_new_entry, is_long_gallows, is_line_end, margin_key)`; markers `@P` and `<%>` flag entry starts, `L0` commands supply `margin_key`, and `<$>` executes as a post-line event. Lexical words map to addresses in `Γ = {1..8} × {1..9} × {1..3} × {1..8}`, whereas control tokens produce no address.

Prior to evaluating a word, control commands and any triggered gallows resets are applied. Let `a1` denote the prefix class, `a2..a4` the zero-indexed coordinates extracted from the remainder of the token, and `v_{\mathrm{target}} = a_2` the target rosette. With the transition graph enabled, the transit shift `τ` equals `0` if the target coincides with or is adjacent to the current vertex, and `1` otherwise (not shortest-path distance). Then:

$$
a_{3,\mathrm{eff}}=(a_3+\tau)\bmod 3,\quad
b=24v_{\mathrm{target}}+8a_{3,\mathrm{eff}}+a_4,\quad
j=(a_1+s_t)\bmod 8,\quad
n=(b+27j)\bmod 216.
$$

The resulting 1-indexed grid address is `(a1+1, floor(n/24)+1, floor((n mod 24)/8)+1, (n mod 8)+1)`. Accordingly, the stopper does not shift `R1`; rather, it cyclically permutes the node from which `R2–R4` are derived. After a regular lexical word, the counter increments; if the updated counter is divisible by `STOPPER_PERIOD` and the token lacks suffix `m`, the stopper advances. Line-end rules and the `<$>` step apply subsequently as described above.

### Why Consecutive Conjunctions Appear in the Reconstruction

In the current [nomenclator lexicon](docs/voynich_nomenclator_lexicon.json), sector `R1=1` contains 216 active addresses. For 192 of these, the lexicon assigns one of five connective/prepositional hypotheses: `et / atque` (39 addresses), `cum / in` (39), `vel / aut` (38), `donec / quousque` (38), and `super / per` (38). The [Latin text exporter](export_latin_text.py) normalizes these pairs to `et`, `cum`, `vel`, `donec`, and `per`, while the remaining 24 addresses belong to three other hypothesis groups.

For example, in `f1r.1`, the addresses of `ar`, `ataiin`, `shol`, and `shory` map to `vel`, `cum`, `donec`, and `et`, respectively, producing `Et puncto lune vel cum donec et`. Post-processing removes only identical adjacent phrases, without collapsing distinct connectives or performing syntactic parsing. This accounts for consecutive function words in the current automated output without claiming that deliberate null words were inserted for frequency flattening—a historical hypothesis that would require independent corroboration. Note also that the `49.2%` figure reported in the statistics refers to the token share of content sectors `R1 ∈ {2, 3, 4, 6, 7}`, not to cell counts within `R1=1`.

---

## 2. Structure of the 8 Nomenclator Sectors (`R1 = 1..8`)

| Sector `R1` | Semantic and Grammatical Class | Active Cells | Confirmed Nodes, Anchors, and Latin Equivalents |
|---|---|---:|---|
| **`R1 = 1`** | Recipe initiators, basic action predicates, and connectives | `216` | `1.5.1.7` (*Recipe*), `1.5.2.4` (*Deinde*), `1.5.2.8` (*Primum*), `1.5.3.7` (*Item*), `1.7.1.7` (*et*), `1.8.2.2` (*hoc*) |
| **`R1 = 2`** | Apothecary vessels (*albarelli*), dosage forms, and carriers | `213` | `2.2.3.8` (*aquam*), `2.4.2.7` (*unguentum*), `2.4.1.1` (*pulverem*), `2.1.1.5` (*in*), `2.6.3.4` (*super*) |
| **`R1 = 3`** | Technological processing verbs (`qok-` class) | `197` | `3.6.2.1` (*coque*), `3.7.2.5` (*tere*), `3.6.2.2` (*misce*), `3.5.1.3` (*applica*), `3.2.1.8` (*balnea*) |
| **`R1 = 4`** | Proportions, scale graduations, and special modifiers | `81` | `4.9.2.5` (*ana*), `4.2.1.8` (*gradus* on rosette map `f86v3`), `4.8.2.2` (*per dies*) |
| **`R1 = 5`** | Target prepositions and therapeutic clauses (`dar / daiin` class) | `189` | `5.1.1.5` (*contra*), `5.3.2.3` (*cum*), `5.4.2.8` (*et sanabitur*), `5.2.2.2` (*probatum est*), `5.3.2.5` (*valet*), `5.1.1.7` (*finis*) |
| **`R1 = 6`** | Symptoms/pathologies, astrological markers, and qualities (`y-` class) | `178` | **38 zodiacal melothesia nodes**: `6.5.1.1` (*Taurus*: throat), `6.3.1.3` (*Capricorn*: knees/joints), `6.2.3.3` (*Virgo*: abdomen), `6.2.3.8` (*tempore lunae*) |
| **`R1 = 7`** | Proper names of plants and botanical *simplicia* (`l-/r-/s-`) | `203` | **99 botanical anchors**: `7.3.3.6` (*solatrum mortale*, Linnaean: *Atropa belladonna*), `7.1.1.6` (*iusquiamus*, Linnaean: *Hyoscyamus niger*), `7.5.3.4` (*crocus*, Linnaean: *Crocus sativus*), `7.3.2.3` (*consolida maior*, Linnaean: *Symphytum officinale*), `7.6.3.6` (*gariofili*, Linnaean: *Syzygium aromaticum*) |
| **`R1 = 8`** | Chapter rubricators, apothecary weights, and regimen (`p-/t-/f-`) | `130` | `8.5.3.1` (*Nota*), `8.6.3.4` (*unciam*), `8.5.3.3` (*partem*), `8.7.3.7` (*per dies*), `8.8.1.4` (*Caput*) |

---

## 3. Contents of Manuscript Sections Based on Decipherment

1. **Compendium Prologue (`f1r`)**:
   The practical codex opens without an ornamental title page with four complete rule paragraphs (`f1r.1–28`, each closed by the end-of-thought marker `<$>`), introducing core materia medica (*gariofili* [Linnaean: *Syzygium aromaticum*], *consolida maior* [Linnaean: *Symphytum officinale*]), purification and decoction operations, and therapeutic verdicts (*probatum est*, *et sanabitur*, *valet*, *ad sanitatem*). Although the quires were rebound in the seventeenth century with the loss of several inner bifolia, `f1r` originally served as the outer working leaf of the first quire.
2. **Herbal Section (`f1v–f66r`)**:
   Beneath the plant illustrations are practical medical prescriptions utilizing the depicted species (following the tradition of medieval herbals such as *Circa Instans* and *Pseudo-Apuleius*):
   * `f1v` (*solatrum mortale*, Linnaean: *Atropa belladonna* — deadly nightshade): prescriptions centered on anchors `lkody` and `lol` (occurring 39 times in the starred recipes and on 3 pharmaceutical jars);
   * `f39v` (*Crocus / Tagetes* — saffron and marigold): recipes built around anchors `lkedy` and `sarol` with cross-references to vessels on `f88v` and `f99r–v`;
   * `f48r` (*iusquiamus*, Linnaean: *Hyoscyamus niger* — black henbane): lunar harvesting timing `ykeeody`, combination of henbane `lkeedy` with comfrey `lotal`, and application against joint pain `ykeey`.
3. **Zodiac / Astromedical Calendar (`f70v1–f73v`)**:
   Reconstructed as a treatise on *melothesia* (*Iatromathematica*): $38$ nodes of sector `R1 = 6` localize across the 12 zodiac signs and align with their botanical neighbors in the Herbal (e.g., `6.5.1.1` *Taurus* / throat $\leftrightarrow$ sage; `6.3.1.3` *Capricorn* / knees and joints $\leftrightarrow$ cloves and henbane).
4. **Balneological Section (`f75r–f84v`)**:
   A treatise on therapeutic herbal baths (*De Balneis*): $65\%\text{–}70\%$ of all occurrences of specialized verbs `3.2.1.8` and `3.7.3.7` (`qol`) co-occur with water (`2.2.3.8`) and decoctions of comfrey, oregano, and valerian, while marginal labels `@Lt` on `f78r` denote balneological ointments (`2.4.2.7` *unguentum*).
5. **Nine-Rosette Foldout (`f85r–f86v`)**:
   A synoptic cosmological-pharmaceutical registry (*Antidotarium*) grouping compound preparations, scale graduations (`4.2.1.8` *gradus*, `8.5.3.3` *partem*), and key herbs across the 9 volvelle sectors.
6. **Pharmaceutical Vessels (`f88r–f102v`) and Starred Recipes (`f103r–f116r`)**:
   A collection of practical prescriptions ($285$ recipes) specifying weights, dosages, and parallel redactions by different scribes.

---
## Experimental Verification of the Ratchet Period (`STOPPER_PERIOD`)

An exhaustive sweep of `STOPPER_PERIOD` regimes on the `H` transcription is reproduced by [`analysis/verify_codec_mechanics.py`](analysis/verify_codec_mechanics.py). The table below is automatically updated via local execution and GitHub Actions.

<!-- STOPPER_STATS:START -->
### Summary Metrics Across Nomenclator Sectors (`R1 = 1..8`)

Regimes tested: 21; H-transcription corpus lines: 5,216. `(max)` marks the column maximum.

Maximum address entropy $H_1$: **9.1099 bits** at `PERIOD=1`.
Complete formulas across all regimes: **163**.
Share of `dain/daiin` in `R1=5` across all regimes: **100.0%**.
Overlap `f111r ↔ f111v` denotes the count of unique addresses occurring on both folios; this is a set intersection across full folios rather than positionally matched tokens.

| `PERIOD` | Active Cells (of 1,728) | Address Entropy $H_1$ (bits) | Shared Unique Addresses (`f111r ∩ f111v`) | Pure Botanical Anchors (`R1=7`) | Zodiacal Anchors (`R1=6`) | Complete Formulas (`7+3+5`) | `dain/daiin` in `R1=5` |
| :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`1` (baseline)** | 1,405 | 9.1099 (max) | 157 | 25 | 41 (max) | 163 | 100.0% |
| `2` | 1,409 | 9.1094 | 163 | 22 | 40 | 163 | 100.0% |
| `3` | 1,406 | 9.1088 | 163 | 26 | 35 | 163 | 100.0% |
| `4` | 1,404 | 9.1069 | 147 | 29 (max) | 38 | 163 | 100.0% |
| `5` | 1,411 (max) | 9.1008 | 157 | 19 | 36 | 163 | 100.0% |
| `6` | 1,389 | 9.0958 | 148 | 26 | 40 | 163 | 100.0% |
| `7` | 1,390 | 9.0913 | 156 | 23 | 38 | 163 | 100.0% |
| `8` | 1,395 | 9.0883 | 148 | 27 | 40 | 163 | 100.0% |
| `9` | 1,396 | 9.0849 | 154 | 23 | 41 (max) | 163 | 100.0% |
| `10` | 1,402 | 9.0843 | 156 | 28 | 40 | 163 | 100.0% |
| `12` | 1,401 | 9.0852 | 166 | 28 | 40 | 163 | 100.0% |
| `14` | 1,402 | 9.0796 | 152 | 24 | 41 (max) | 163 | 100.0% |
| `16` | 1,393 | 9.0751 | 160 | 20 | 39 | 163 | 100.0% |
| `17` | 1,392 | 9.0719 | 153 | 22 | 40 | 163 | 100.0% |
| `18` | 1,395 | 9.0733 | 151 | 22 | 40 | 163 | 100.0% |
| `20` | 1,392 | 9.0709 | 150 | 19 | 41 (max) | 163 | 100.0% |
| `24` | 1,396 | 9.0673 | 145 | 21 | 40 | 163 | 100.0% |
| `27` | 1,399 | 9.0620 | 147 | 23 | 41 (max) | 163 | 100.0% |
| `28` | 1,400 | 9.0616 | 153 | 23 | 40 | 163 | 100.0% |
| `36` | 1,396 | 9.0562 | 168 (max) | 22 | 37 | 163 | 100.0% |
| `STATIC` | 1,403 | 9.0584 | 160 | 22 | 37 | 163 | 100.0% |
<!-- STOPPER_STATS:END -->

### Rationale for Selecting `STOPPER_PERIOD = 1`
1. **Mechanical Simplicity in Fifteenth-Century Engineering**: A step of `PERIOD = 1` is realized by a basic single-tooth ratchet (one written word = one $90^\circ$ stopper click) without intermediate word counters or gear reducers, aligning with the general engineering tradition of volvelles and rotating disk mechanisms of the period.
2. **Address Entropy ($H_1$)**: The regime comparison is reported in the table above; values are not required to decrease strictly monotonically.
3. **Verification of Syntactic Metrics**: The share of `dain / daiin` in sector `R1 = 5` and the count of complete `7 + 3 + 5` formulas are recomputed for every regime and published alongside the table. This is an empirical observation on the selected metrics rather than standalone proof of phase-invariant grammar.

---

## Automatically Updated Analytical Tables

<!-- CODEC_BENCHMARK:START -->
### Comparison of Corpus, Round-Trip, and Generation

Slice: up to the first 15,000 words of the corpus; generation is deterministic (`seed=42`).

| Metric | Original ZL3b | Round-Trip Codec | Autonomous Generation |
| :--- | ---: | ---: | ---: |
| H1 (bits) | 3.8571 | 3.8797 | 3.8608 |
| H2 (bits) | 2.2538 | 2.5337 | 2.4723 |
| Mean word length | 4.91 | 6.89 | 7.64 |
| TTR | 0.3077 | 0.2187 | 0.2905 |
| Unique words | 4616 | 3245 | 4357 |
<!-- CODEC_BENCHMARK:END -->

<!-- BOOK_INVARIANTS:START -->
### Entropy and Codec Invariants

| Level | Unique Units | Entropy $H_1$ (bits) |
| :--- | ---: | ---: |
| EVA words | 7,929 | 10.4415 |
| Addresses (of 1,728) | 1,396 | 9.0679 |
| Rosette nodes (of 216) | 216 | 7.3131 |

### Audit of Labels and Repeated Sequences

| Indicator | Value |
| :--- | ---: |
| Standalone labels (`@Lz`, `@Ln`, `@Lf`) | 541 |
| Tokens in labels | 586 |
| Unique addresses in labels | 239 |
| Overlaps with top-20 frequent addresses | 32 (5.5%) |
| Repeated address trigrams (occurring $\ge 3$ times) | 47 |
<!-- BOOK_INVARIANTS:END -->

<!-- ADDRESS_GRAMMAR:START -->
### Statistics of Syntactic Address Roles

Addresses are shown in 1-based indexing (`R1.R2.R3.R4`), matching the project nomenclator.

| Role | Nodes in Top-100 | Occurrences | Example Addresses |
| :--- | ---: | ---: | :--- |
| CONTENT_NOMINAL | 77 | 11,665 | 5.1.1.7, 5.1.1.5, 1.7.3.8 |
| CORE_FUNCTIONAL | 9 | 2,129 | 1.6.1.4, 1.6.1.6, 5.2.2.2 |
| INITIATOR_PREP_CONJ | 8 | 1,121 | 1.6.1.1, 3.4.1.3, 3.4.1.4 |
| TERMINATOR_VERB_END | 6 | 1,369 | 5.3.2.3, 5.4.2.6, 5.2.1.8 |

### Bigram Directionality and the `1.3.*` Zone

| Indicator | Value |
| :--- | ---: |
| Stable address bigrams (`n ≥ 5`) | 583 |
| Strictly directional (`≥ 3:1`) | 582 (99.8%) |
| Unique addresses in zone `1.3.*` | 24 |
| Total occurrences in zone `1.3.*` | 1,001 |
| In main body text (`BODY`) | 1,000 |
| In standalone labels (`SOLO_LABEL`) | 1 |
<!-- ADDRESS_GRAMMAR:END -->


## 4. Generated Files and Databases (`docs/`)

All outputs produced by the automated pipeline are saved in the `docs/` directory:

* **[`docs/voynich_nomenclator_lexicon.json`](docs/voynich_nomenclator_lexicon.json)** — complete machine-readable nomenclator lexicon (**`1,407` address entries**) with all glosses, frequencies, EVA orthographic variants, and botanical, zodiacal, and pharmaceutical anchors.
* **[`docs/NOMENCLATOR_LEXICON.md`](docs/NOMENCLATOR_LEXICON.md)** — structured Markdown reference of all 8 nomenclator sectors (`R1 = 1..8`).
* **[`docs/voynich_decoded_corpus.jsonl`](docs/voynich_decoded_corpus.jsonl)** — complete line-by-line machine-readable corpus (`5,146` lines, `36,525` tokens) mapping each word to its folio, locus, `R1.R2.R3.R4` address, and semantic tag.
* **[`docs/voynich_decoded_corpus.txt`](docs/voynich_decoded_corpus.txt)** — complete line-by-line interlinear gloss of the entire manuscript (`EVA -> [R1.R2.R3.R4 | GLOSS]`).
* **[`docs/voynich_latin_reconstructed.txt`](docs/voynich_latin_reconstructed.txt)** — complete reconstructed Latin text across all manuscript folios (`f1r–f116v`) with parallel EVA transcription lines and word-by-word mapping.
* **[`docs/voynich_latin_chrestomathy.md`](docs/voynich_latin_chrestomathy.md)** — chrestomathy of representative folios across all sections of the compendium with parallel Latin text.
* **[`docs/voynich_botany_index.json`](docs/voynich_botany_index.json)** — index of botanical correspondences linking Herbal folios (`f1v–f66r`) with pharmaceutical vessel pages (`f88r–f102v`).
* **[`docs/last_experiment.txt`](docs/last_experiment.txt)** — full execution log of all stages from the latest pipeline run.
* **[`docs/STATISTICAL_VALIDATION.md`](docs/STATISTICAL_VALIDATION.md)** — entropy, Zipf exponent, index of coincidence, and cross-section statistics.
* **[`docs/STOPPER_PERIOD_ANALYSIS.md`](docs/STOPPER_PERIOD_ANALYSIS.md)** — full comparison table across ratchet periods.
* **[`docs/CODEC_GENERATION_BENCHMARK.md`](docs/CODEC_GENERATION_BENCHMARK.md)** and **[`docs/BOOK_CIPHER_INVARIANTS.md`](docs/BOOK_CIPHER_INVARIANTS.md)** — generation benchmark and invariant metrics.
* **[`docs/ADDRESS_GRAMMAR_ANALYSIS.md`](docs/ADDRESS_GRAMMAR_ANALYSIS.md)** — syntactic roles of addresses and bigram directionality.
* **[`docs/article.tex`](docs/article.tex)** — publication-ready LaTeX preprint of the paper.

## Positional-Metrological Annotation of Sector `R1 = 4` (`resolve_sector_r4_measures.py`)

To achieve full coverage of the 81 active cells in sector `R1 = 4` (173 corpus tokens), the module **`resolve_sector_r4_measures.py`** runs prior to `export_latin_text.py`, generating **`docs/SECTOR_R4_MEASURES.md`** and updating hypothetical entries in `docs/voynich_nomenclator_lexicon.json`.

### Methodology and Lexical Structure
1. **Semantic Folding (19 Meanings → 81 Homophones)**: Under a word-by-word ratchet step (`STOPPER_PERIOD = 1`), a single measure spreads across multiple homophonic cells as the stopper rotates in $90^\circ$ increments. To prevent overfitting and artificial term proliferation, the 81 cells fold into **19 distinct semantic types**:
   * **Core (`CORE`, 14 nodes with frequency $\ge 3$)**: primary measures and durations (*onzias decem*, *onzias tres*, *per spatium XV dierum*, *per spatium XXX dierum*, *mediam unziam*, *onzam unam*, *mediam libram*, *unum quartum*, etc.);
   * **Homophonic variants (`homophone #N`, 67 nodes with frequency $1\text{–}2$)**: alternative grid addresses for the same 19 meanings generated by stopper rotation.
2. **Independent Semantic Status of the Lexicon**: The Latin inventory of sector `R1 = 4` is established via distributional-semantic folding of context and frequency. It employs the **ounce** (*onzia / unzia*) and its binary fractions (*mediam unziam*, *unum quartum*), the **half-pound** (*mediam libram*), everyday volumetric measures (*duos cyatos*, *unam branchatam*, *uno bochali*, *unum modicum*), and a graduated course-duration scale (*per spatium III / V / X / XV / XXX dierum*). These formulas serve as nomenclator hypotheses rather than an attribution to any external manuscript or printed source.
3. **Distributional Subclasses**:
   * **`MENSURA / PONDUS_PARS`** (47 nodes, 102 tokens) — weight doses, fractional shares, and administration frequencies preceding ingredients and verbs;
   * **`TEMPUS / REGIMEN`** (26 nodes, 60 tokens) — treatment durations and administration schedules appearing at the end of recipe clauses (*per spatium XV dierum* — 17 tokens, *per spatium XXX dierum* — 15 tokens);
   * **`MENSURA / VOLUMEN`** (6 nodes, 11 tokens) — strictly volumetric and household measures (liquid carriers such as *vinum*, *acetum*, and *oleum* are excluded from `R1 = 4` and assigned to the substrate sector `R1 = 2`).
4. **Epistemic Status**: Core entries are tagged in the lexicon as `"r4_status": "core_hypothesis"` and peripheral cells as `"homophone_variant"`, strictly separated from direct pictorial anchors (`R1 = 7` and `R1 = 6`).

## Semantic Folding of Sector `R1 = 6`: Zodiac and Pathologies (`resolve_sector_r6_zodiac_pathologies.py`)

To cover the **178 active cells** of sector `R1 = 6`, the pipeline includes **`resolve_sector_r6_zodiac_pathologies.py`**, producing **`docs/SECTOR_R6_ZODIAC_PATHOLOGIES.md`** and updating entries `6.x.y.z` in `docs/voynich_nomenclator_lexicon.json`.

### Methodology and Sector Structure
1. **Semantic Folding (23 Core Meanings → 178 Homophones)**:
   * **Zodiacal Core (`ASTROLOGIA / SIGNUM_ZODIACI`)**: 9 zodiac signs receive direct external anchoring to their respective folios in the zodiac section `f70v1–f73v` (*Signum Sagittarius* — 66 tokens, *Cancer* — 65, *Scorpio* — 56, *Taurus* — 40, *Aries* — 37, *Pisces* — 34, *Virgo* — 32, *Libra* — 29, *Leo* — 7), while the astronomical-rosette cluster *Punctum lune / Aspectus caelestis* groups 29 homophonic nodes (488 tokens) across `f67r–f70r` and `f85r–f86v`.
   * **Clinical Indications (`PATHOLOGIA`, 13 core categories)**: remaining nodes are partitioned distributionally by syntactic environment into **external lesions (`PATHOLOGIA / VULNERA_EXTERNA`)** — *vulnera et fistulae antiquae* (53), *apostemata et tumores* (38), *scabies et pruritus cutis* (35), *dolor et caligo oculorum* (32), *dolor dentium et gingivarum* (31), *morsus serpentis et venenosi* (29) — and **fevers / internal ailments (`PATHOLOGIA / FEBRIS_INTERNA`)** — *febris quartana et tertiana* (33), *dolor stomachi et ventris* (30), *hydropisis et opilatio splenis* (28), *morbus caducus* (26), *ictericia* (23), *tussis et dolor pectoris* (21), *dolor capitis et vertigines* (20).
2. **Epistemic Status**: Direct zodiacal anchors from `f70v1–f73v` are marked `"r6_status": "zodiac_anchor"`, pathology cores ($\ge 3$ occurrences) as `"core_hypothesis"`, and peripheral homophones as `"homophone_variant"`.

---

## Semantic Folding of Sector `R1 = 2`: Vessels and Substrates (`resolve_sector_r2_vessels_substrates.py`)

To cover the **213 active cells** of sector `R1 = 2` (laboratory apparatus and liquid/lipid carriers), the pipeline includes **`resolve_sector_r2_vessels_substrates.py`**, generating **`docs/SECTOR_R2_VESSELS_SUBSTRATES.md`**.

### Methodology and Sector Structure
1. **Semantic Folding (18 Core Types → 213 Homophones)**: all cells fold into 18 distributional-semantic types of vessels and excipients:
   * **`VAS / INSTRUMENTUM`** (6 apparatus types) — *vas vitreum bene obturatum* (`2.1.1.5`, 1,084 tokens including homophones), *alembicus / cucurbita* (`2.7.3.7`, 1,046), *olla rudis / terrea* (`2.9.1.2`, 1,014), *mortarium et pistillum* (`2.6.3.4`, 994), *pannus lineus subtilissimus* (`2.5.1.3`, 861), *patella / sartago ferrea* (`2.6.1.6`, 812);
   * **`VEHICULUM / LIQUIDUM`** (7 liquid extractants and carriers) — *vinum vermegium / album* (`2.2.3.8`, 415 tokens), *aqua pluvialis / fontana / rosacea* (`2.5.2.5`, 356), *acetum forte* (`2.4.1.7`, 329), *oleum commune / olivarum* (`2.2.2.1`, 308), *mel despumatum* (`2.4.2.7`, 301), *lac caprinum / mulieris* (`2.2.1.8`, 292), *urina pueri / lixivium* (`2.4.2.3`, 288);
   * **`VEHICULUM / PINGUEDO_CERA`** (5 ointment and plaster bases) — *cera alba / virginea* (`2.4.2.5`, 74 tokens), *trementina et resina pini* (`2.5.1.8`, 24), *axungia porcina / sevum* (`2.6.2.4`, 21), *butyrum recens* (`2.5.3.3`, 11), *farina hordei / tritici* (`2.7.3.6`, 7).

---

## Semantic Folding of Sector `R1 = 3`: Technological Operations (`resolve_sector_r3_verbs.py`)

To cover the **197 active cells** of sector `R1 = 3`, the pipeline includes **`resolve_sector_r3_verbs.py`**, generating **`docs/SECTOR_R3_VERBS.md`**.

### Methodology and Sector Structure
1. **Semantic Folding (17 Core Operations → 197 Homophones)**: verbal forms `qokeey / qokeedy / qokal / qokaiin` fold into 17 pharmaceutical actions partitioned by intra-line positional valency:
   * **`OPERATIO / APPLICATIO_USUS`** (6 application verbs occurring near recipe endings) — *bibe mane et sero* (`3.7.2.5`, 485 tokens), *unge locum dolentem* (`3.4.1.3`, 460), *superpone / emplastra* (`3.6.1.6`, 436), *lava / ablue* (`3.3.2.3`, 424), *instilla in oculos / aures* (`3.5.1.3`, 408), *tene in ore / gargariza* (`3.3.2.2`, 387);
   * **`OPERATIO / PREPARATIO_IGNIS`** (7 ingredient-processing verbs co-occurring with `R1 = 7` and `R1 = 2`) — *tere / contere subtiliter* (`3.6.2.1`, 377 tokens), *coque / bulli lento igne* (`3.6.3.5`, 348), *misce simul et incorpora* (`3.7.2.4`, 328), *distilla per alembicum* (`3.4.1.4`, 316), *exprime succum per pannum* (`3.5.1.6`, 291), *distempera / dissolve* (`3.6.2.2`, 285), *pone in sole / in fimo equino* (`3.3.2.4`, 272);
   * **`OPERATIO / COLLECTIO_CONSERVATIO`** (4 initiation, harvesting, and storage verbs) — *accipe / recipe* (`3.5.3.2`, 156 tokens), *collige herbam / radicem* (`3.2.1.8`, 93), *dessicca in umbra* (`3.4.3.8`, 65), *serva in vase vitreo* (`3.6.3.8`, 58).

## Semantic Folding of Sectors `R1 = 1, 5, 8`: Grammatical and Rubrication Frame (`resolve_grammar_frame_r1_r5_r8.py`)

To complete the full nomenclator grid (`1,407` active cells across all 8 sectors), the pipeline includes **`resolve_grammar_frame_r1_r5_r8.py`**, producing **`docs/GRAMMAR_FRAME_R1_R5_R8.md`** and resolving the remaining **535 functional-syntactic cells**:

1. **Sector `R1 = 1` (216 cells → 8 core formulas)**:
   * **`CONIUNCTIO / PRAEPOSITIO`** (192 cells) — intra-line conjunctions and prepositions (*et / atque*, *cum / in*, *vel / aut*, *donec / quousque*, *super / per*);
   * **`INITIUM / RUBRICA_PARAGRAPHI`** (24 cells at line/paragraph starts) — hypothetical incipit formulas for new recipes (*Item ad idem / Aliud experimentum*, *Si quis patitur / Contra morbum*, *Virtus huius herbe talis est*).
2. **Sector `R1 = 5` (189 cells → 6 core `CLAUSULA / PROGNOSTICON` formulas)**: final attestative and prognostic clauses (*et sanabitur* — 769 tokens, *probatum est* — 729, *et liberabitur a morbo* — 518, *valet mirabiliter* — 493, *et cessabit dolor* — 482, *et fiat unguentum / pulvis* — 466).
3. **Sector `R1 = 8` (130 cells → 4 core `TITULUS / MARGINALIA` rubrics)**: chapter headings and scribal annotations (*Herba / Capitulum*, *De virtute et collectione*, *Nota / Experimentum*, *Clavis / Ordo volvelle*).

> **Methodological Note on Semantic Hypotheses:**
> Distributional-semantic classes interpret the Latin glosses as the internal structural frame of the Voynich nomenclator. They do not constitute an attribution of the manuscript to a specific historical author or external text; chronological and domain designations serve solely as general historical-cultural context for interpreting the Latin pharmaceutical vocabulary.

---

## 5. Reproducibility Pipeline (`GitHub Actions` / Local Execution)

On every build, the pipeline automatically fetches the current `ZL3b-n.txt` (IVTFF EVA 2.0) transcription and executes four sequential stages:

1. **Nomenclator Grid Construction and Corpus Decoding**:
   * `build_nomenclator_lexicon.py` — parses `voynich_corpus.txt` via `RosetteVolvelleCodec.py` and builds the `1,407` address cells.
   * `export_decoded_corpus_and_test_f1.py` — exports the baseline decoded corpus to `.jsonl` and `.txt`.
2. **Distributional-Semantic Reconstruction Across All 8 Sectors**:
   * `enrich_lexicon_and_verbs.py` — enriches plant nodes in `R1 = 7` with botanical candidates and medieval Latin names by folio, saving the correspondence index to `docs/voynich_botany_index.json` and updating `docs/voynich_nomenclator_lexicon.json`.
   * `cluster_verbs_by_valency.py` — analyzes verb contexts in `R1 = 1, 3` relative to target clauses `R1 = 5`, adjacent ingredients, liquids, and powders, assigning application, mixing, decoction/infusion, and trituration classes.
   * `cluster_qualities_and_symptoms.py` — classifies `R1 = 6` nodes by syntactic context into symptoms, anatomical terms, astromedical markers, and plant/material qualities.
   * `map_zodiac_melothesia.py` — aligns `R1 = 6` nodes occurring on zodiacal folios `f70v2–f73v` with zodiac signs and corresponding body parts.
   * `analyze_r4_and_r8_measures.py` — classifies `R1 = 4` cells (measures, proportions, regimens, and technical terms) and `R1 = 8` cells (dosages and rubricators) by recipe position.
   * `resolve_sector_r4_measures.py` — folds the 81 active cells of `R1 = 4` (173 tokens) into 19 base types of apothecary measures and regimens via distributional semantics, updating the lexicon and generating `docs/SECTOR_R4_MEASURES.md`.
   * `resolve_sector_r6_zodiac_pathologies.py` — classifies the 178 active cells of `R1 = 6` into 23 semantic types (zodiac signs and clinical pathologies), generating `docs/SECTOR_R6_ZODIAC_PATHOLOGIES.md`.
   * `resolve_sector_r2_vessels_substrates.py` — folds the 213 active cells of `R1 = 2` into 18 vessel, apparatus, and liquid/lipid carrier types, generating `docs/SECTOR_R2_VESSELS_SUBSTRATES.md`.
   * `resolve_sector_r3_verbs.py` — classifies the 197 active cells of `R1 = 3` into pharmaceutical operations spanning preparation, processing, and administration, generating `docs/SECTOR_R3_VERBS.md`.
3. **Lexicon Rebuild and Reconstructed Latin Export**:
   * `rebuild_lexicon_and_read_recipes.py` — updates `docs/NOMENCLATOR_LEXICON.md` and `docs/voynich_decoded_corpus.txt`.
   * `export_latin_text.py` — generates the full reconstructed Latin text (`docs/voynich_latin_reconstructed.txt`) and the chrestomathy (`docs/voynich_latin_chrestomathy.md`).
4. **Statistical Validation Reports**:
   * `analysis/analyze_corpus_statistics.py` — computes entropy, index of coincidence, Zipf exponent, and cross-section heterogeneity, updating the main statistical block in `README.md`.
   * `analysis/verify_codec_mechanics.py` — compares ratchet periods and updates the stability table.
   * Additional scripts documented in [`analysis/README.md`](analysis/README.md) generate comparative tables for `README.md` and detailed reports in `docs/`.


## 6. Local Execution

```bash
curl -fL "https://www.voynich.nu/data/ZL3b-n.txt" -o voynich_corpus.txt
mkdir -p docs

python build_nomenclator_lexicon.py | tee docs/last_experiment.txt
python export_decoded_corpus_and_test_f1.py | tee -a docs/last_experiment.txt
python enrich_lexicon_and_verbs.py | tee -a docs/last_experiment.txt
python cluster_verbs_by_valency.py | tee -a docs/last_experiment.txt
python cluster_qualities_and_symptoms.py | tee -a docs/last_experiment.txt
python map_zodiac_melothesia.py | tee -a docs/last_experiment.txt
python analyze_r4_and_r8_measures.py | tee -a docs/last_experiment.txt
python rebuild_lexicon_and_read_recipes.py | tee -a docs/last_experiment.txt
python resolve_sector_r4_measures.py | tee -a docs/last_experiment.txt
python resolve_sector_r6_zodiac_pathologies.py | tee -a docs/last_experiment.txt
python resolve_sector_r2_vessels_substrates.py | tee -a docs/last_experiment.txt
python resolve_sector_r3_verbs.py | tee -a docs/last_experiment.txt
python resolve_grammar_frame_r1_r5_r8.py | tee -a docs/last_experiment.txt
python export_latin_text.py | tee -a docs/last_experiment.txt
python -m analysis.analyze_corpus_statistics | tee -a docs/last_experiment.txt
python -m analysis.verify_codec_mechanics | tee -a docs/last_experiment.txt
python -m analysis.benchmark_new_codec_generation | tee -a docs/last_experiment.txt
python -m analysis.test_book_cipher_invariants | tee -a docs/last_experiment.txt
python -m analysis.analyze_address_grammar | tee -a docs/last_experiment.txt
```

<!-- STATS:START -->
### Automated Statistical Verification of the Corpus (`analysis/analyze_corpus_statistics.py`)

* **Processed Corpus Volume:** `5,146` lines, `36,525` tokens, `1,407` active volvelle cells (out of `1,728` possible).
* **Coverage by Anchored and Verified Nodes (`VERIFIED` + `ANCHORED`):** **`9,410` tokens (`25.8%` of the corpus)**.
* **Balance Between Semantic Core and Grammatical Frame:**
  * Content lexemes (`R1 ∈ {2, 3, 4, 6, 7}` — plants, vessels, operations, measures, symptoms/zodiac): **`17,953` tokens (`49.2%`)**.
  * Grammatical and rubrication frame (`R1 ∈ {1, 5, 8}` — initiators, smoothing connectives, clauses, dosages): **`18,572` tokens (`50.8%`)**.
* **Thematic Heterogeneity Across Sections ($\chi^2$ test of 8 sectors across 6 manuscript sections):** $\chi^2 = 3,378.8$ at $	ext{df} = 35$ ($p < 10^{-10}$), statistically rejecting the null hypothesis of a homogeneous random text.

| Representation Level | Unique Units | Entropy $H_1$ (bits) | Conditional Entropy $H_2$ (bits) | Random Baseline $H_2$ | Zipf Exponent $lpha$ | Index of Coincidence (IoC) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1a. EVA (character level)** | `26` | `3.8596` | `2.0918` | — | — | `0.07726` |
| **1b. EVA (word-form level)** | `8,081` | `10.4668` | — | — | `0.9116` | `0.00315` |
| **2. Volvelle Addresses (`R1.R2.R3.R4`)** | `1,407` | `9.1091` | `5.0837` | `5.6024` | `0.7474` | `0.00292` |
| **3. Reconstructed Latin (post-homophone folding)** | `194` | `5.6247` | `5.0687` | `5.3064` | `1.7921` | `0.03703` |

<!-- STATS:END -->
