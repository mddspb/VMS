# Voynich Manuscript (MS 408) — Rosette Volvelle & 4-Tier Nomenclator Cryptanalysis

Research repository dedicated to the cryptanalysis, structural-semantic reconstruction, and line-by-line decoding of the **Voynich Manuscript (Beinecke Rare Book & Manuscript Library, Yale University, MS 408)**.

The project addresses the statistical and structural paradox of MS 408: how a fifteenth-century Latin medico-botanical compendium with low conditional entropy ($H_2 \approx 2.0\text{–}2.3\text{ bits/character}$) across multiple scribal hands maintains strict botanical, astromedical, and pharmaceutical coherence.

---

## 1. Architectural Model: Four-Tier Volvelle & Nomenclator (`R1.R2.R3.R4`)

The manuscript is analyzed as a multi-tier syllabic code nomenclator mapped via a mechanical cipher device—a **volvelle of nine interconnected rosettes** (`f85r–f86v`). This structure protected proprietary formulas featuring potent *materia medica* (such as *Atropa belladonna*, *Hyoscyamus niger*, and *Papaver somniferum*).

Lexical nodes map to a **four-coordinate address `R1.R2.R3.R4`** within a matrix of **1,728 cells (1,408 active cells** across **5,146 lines / 36,525 tokens**):

* **`R1 = 1`**: Formulaic openers, base predicates & conjunctions (215 active cells, e.g., *Recipe*, *Deinde*, *Item*).
* **`R1 = 2`**: Apothecary vessels (*albarelli*), physical forms & prepositions (210 active cells, e.g., *Vas/Aqua*, *Unguentum*, *Pulvis*).
* **`R1 = 3`**: Pharmaceutical processing verbs (`qok-` class, 196 active cells: *COQUE/INFUNDE*, *TERE*, *MISCE*).
* **`R1 = 4`**: Proportions, special modifiers & scale graduations (81 active cells: *MENSURA*, *GRADUS*).
* **`R1 = 5`**: Goal prepositions & therapeutic clausulae (`dar`/`daiin` class, 191 active cells: *contra/ad*, *et sanabitur*, *valet*).
* **`R1 = 6`**: Symptoms, astrological markers (*melothesia*) & qualities (179 active cells).
* **`R1 = 7`**: Medicinal plants & spices — *Simplicia* (205 active cells, featuring 99 botanical anchors).
* **`R1 = 8`**: Chapter rubrics, apothecary weights & regimen (131 active cells).

---

## 2. Cross-Sectional Reconstruction of MS 408

* **Prologue (`f1r`)**: Paragraphs closed by `<$>` markers introducing base *materia medica* and therapeutic formulas.
* **Herbal (`f1v–f66r`)**: Practical recipes beneath botanical illustrations (e.g., *Atropa belladonna* on `f1v`, Saffron on `f39v`, *Hyoscyamus niger* on `48r`).
* **Zodiac / Astronomical (`f70v1–f73v`)**: Astromedical calendar (*Melothesia*), where nodes in sector `R1 = 6` map to anatomical regions and matching botanical neighbors.
* **Balneological Section (`f75r–f84v`)**: *De Balneis* treatise on therapeutic baths and hydrotherapy clustering processing verbs and water/infusion elements.
* **Nine-Rosette Foldout (`f85r–f86v`) & Pharmacy (`f88r–f116r`)**: Master cosmological index (*Antidotarium*) and 285 starred recipes demonstrating invariant coordinate addresses across scribal hands.

---

## 3. Repository Artifacts & Structure

### Generated Datasets (`docs/`)
* `docs/voynich_nomenclator_lexicon.json` — Complete machine-readable lexicon (1,408 entries).
* `docs/NOMENCLATOR_LEXICON.md` — Human-readable reference guide partitioned across sectors `R1 = 1..8`.
* `docs/voynich_decoded_corpus.txt` / `.jsonl` — Full interlinear decoded corpus (5,146 lines, 36,525 tokens).
* `docs/voynich_botany_index.json` — Botanical cross-reference index.

### Cryptanalytic & Reconstruction Scripts
* `RosetteVolvelleCodec.py` — Deterministic four-tier nine-rosette volvelle encoder/decoder.
* `build_nomenclator_lexicon.py` — Primary lexicon assembly script.
* `export_decoded_corpus_and_test_f1.py` & support pipelines (`enrich_lexicon_and_verbs.py`, `map_zodiac_melothesia.py`, etc.) for distributional-semantic reconstruction.

---

## Citation & Contact

**Author:** Dmitrii Markov (M.Sc. in Computer Science, Independent Researcher)  
**Repository:** [https://github.com/mddspb/VMS](https://github.com/mddspb/VMS)
