import re

from medieval_botany import (
    BOTANY_BY_FOLIO,
    MEDIEVAL_BOTANY,
    extract_linnaean_names,
    resolve_medieval_botany,
)


def test_reviewer_names():
    names = (
        "Atropa belladonna",
        "Syzygium aromaticum",
        "Symphytum officinale",
        "Hyoscyamus niger",
        "Origanum vulgare",
        "Calendula officinalis",
        "Pisum sativum",
        "Inula conyza",
        "Centaurea diffusa",
        "Silene vulgaris",
        "Thymus capitata",
        "Lamium amplexicaule",
        "Cirsium oleraceum",
        "Cirsium arvense",
        "Ricinus communis",
        "Crocus vernus",
        "Erodium malacoides",
        "Mentha longifolia",
        "Ruta graveolens",
        "Rosmarinus officinalis",
        "Ribes nigrum",
        "Coriandrum sativum",
        "Scorzonera hispanica",
        "Trientalis europaea",
        "Valeriana officinalis",
        "Astragalus hypoglottis",
        "Sonchus oleraceus",
        "Salvia officinalis",
        "Senecio vulgaris",
        "Fagopyrum esculentum",
        "Cichorium intybus",
        "Dictamnus albus",
    )
    for name in names:
        resolved = resolve_medieval_botany(name)
        assert resolved is not None
        assert resolved["review_status"] == "pending_review"
        assert resolved["medieval_latin"]


def test_unknown_name_uses_genus_fallback():
    resolved = resolve_medieval_botany("Aconitum columbianum")
    assert resolved is not None
    assert resolved["medieval_latin"] == "aconitum"
    assert resolved["review_status"] == "needs_source_verification"


def test_reviewer_mapping_is_nonempty():
    expected = {
        "Linnaea borealis": "serpyllum",
        "Zantedeschia species": "arum",
        "Telfairia pedata": "cucurbita",
        "Pueraria lobata": "bryonia",
        "Actaea rubra": "christophoriana",
        "Conyza bonariensis": "conyza",
        "Cycas revoluta": "palma",
        "Perovskia atriplicifolia": "salvia",
        "Anthyrium filix femina": "filix",
        "Equesetum arvense": "cauda equina",
    }
    for species, medieval_latin in expected.items():
        resolved = resolve_medieval_botany(species)
        assert resolved is not None
        assert resolved["medieval_latin"] == medieval_latin
    assert len(MEDIEVAL_BOTANY) >= 42


def test_genus_updates_apply():
    expected = {
        "Alchemilla vulgaris": "pes leonis",
        "Aquilegia vulgaris": "aquilina",
        "Prunella vulgaris": "consolida minor",
        "Taraxacum officinale": "dens leonis",
        "Veronica triphyllos": "betonica",
        "Pedicularis flammea": "crista galli",
        "Leucanthemum vulgare": "buphthalmum",
        "Lythrum salicaria": "lysimachia",
    }
    for species, medieval_latin in expected.items():
        resolved = resolve_medieval_botany(species)
        assert resolved is not None
        assert resolved["medieval_latin"] == medieval_latin


def test_botanical_labels_have_no_trailing_numeric_annotations():
    assert all(
        not re.search(r"\(\d+(?:,\d+)*\)", value)
        for value in BOTANY_BY_FOLIO.values()
    )


def test_extract_linnaean_names_handles_multitoken_names():
    assert extract_linnaean_names("Lady Fern (Anthyrium filix femina)") == [
        "Anthyrium filix femina"
    ]
    assert extract_linnaean_names("Crocus (Crocus sativus v. Aquila)") == [
        "Crocus sativus v. Aquila"
    ]


def test_folio_botany_index_is_canonical():
    from enrich_lexicon_and_verbs import BOTANY_BY_FOLIO as imported_index

    assert imported_index is BOTANY_BY_FOLIO
    assert imported_index["f1v"] == "Deadly Nightshade, Belladonna (Atropa belladonna)"


def test_full_latin_export_prefers_medieval_name():
    from export_latin_text import token_to_latin

    entry = {
        "botanical_candidates": [
            "f1v: Deadly Nightshade, Belladonna (Atropa belladonna)"
        ],
        "botanical_medieval": [
            {
                "linnaean": "Atropa belladonna",
                "medieval_latin": "solatrum mortale",
                "notes": "Аптекарское название белладонны",
                "review_status": "pending_review",
            }
        ],
    }

    assert token_to_latin("7.3.3.6", entry) == "solatrum mortale"


def test_full_latin_export_matches_multitoken_species():
    from export_latin_text import token_to_latin

    species = "Anthyrium filix femina"
    entry = {
        "botanical_candidates": [f"f52v: Fern ({species})"],
        "botanical_medieval": [resolve_medieval_botany(species)],
    }

    assert token_to_latin("7.1.1.1", entry) == "filix"
