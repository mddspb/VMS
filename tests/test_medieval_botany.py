from medieval_botany import (
    BOTANY_BY_FOLIO,
    MEDIEVAL_BOTANY,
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
    assert len(MEDIEVAL_BOTANY) >= 32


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
