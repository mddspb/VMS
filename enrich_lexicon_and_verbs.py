import json
import re
from collections import Counter, defaultdict
from pathlib import Path

# Часть 1 и 2: Словарь BOTANY_TABLE и функция main()
BOTANY_TABLE = {
    "f1r": "Cloves (Syzygium aromaticum)",
    "f1v": "Deadly Nightshade, Belladonna (Atropa belladonna)",
    "f2r": "Diffuse Knapweed (Centaurea diffusa)",
    "f2v": "Nymphoides (Nymphoides aquatica)",
    "f3r": "Feathery Amaranth (Celosia argentea)",
    "f3v": "Monkshood (Aconitum columbianum)",
    "f4r": "Alpine Saxifrage (Saxifraga cespitosa)",
    "f4v": "Rampion (Campanula rapunculus)",
    "f5r": "Wolf’s Bane, European Arnica (Arnica montana)",
    "f5v": "Mallow (Malva sylvestris)",
    "f6r": "Acanthus, Bear Breeches (Acanthus mollis)",
    "f6v": "Castor (Ricinus communis)",
    "f7r": "Starflower (Trientalis europaea)",
    "f7v": "Bog Myrtle (Myrica gale)",
    "f8r": "Green Pea (Pisum sativum)",
    "f8v": "Comfrey (Symphytum officinale)",
    "f9r": "Curly Dock (Rumex crispus)",
    "f9v": "Violet, Pansy (Viola bertolonii)",
    "f10r": "Chicory, Endive (Cichorium pumilum)",
    "f10v": "Twinflower (Linnaea borealis)",
    "f11r": "Rosemary (Rosmarinus officinalis)",
    "f11v": "Turmeric (Curcuma longa)",
    "f12r": "Dandelion (Taraxacum officinale) Missing Folio?",
    "f12v": "Marigold (Calendula officinalis) Missing Folio?",
    "f13r": "Banana (Musa acuminata)(3)",
    "f13v": "Honeysuckles, Woodbines (Lonicera periclymenum)",
    "f14r": "Black Salsify, Viper’s Grass (Scorzonera hispanica)",
    "f14v": "Wood Betony, Heal-All, Self-heal (Stachys monnieri)",
    "f15r": "Sow Thistles (Sonchus oleraceus)",
    "f15v": "Herb Paris (Paris quadrifolia)",
    "f16r": "Cannabis, Marijuana (Cannabis sativa)",
    "f16v": "Safflower Thistle (Carthamus lanatus)",
    "f17r": "Cupid’s Dart (Catananche caerulea)",
    "f17v": "Wild Buckwheat, Black Buckwheat (Fallopia convolvulvus)",
    "f18r": "Aster (Aster alpinus)(1)",
    "f18v": "Fluted Pumpkin (Telfairia pedata)(3)",
    "f19r": "Greek Valerian (Polemonium caeruleum)(3)",
    "f19v": "Nailwort (Draba nivalis)(3)",
    "f20r": "Milk Vetch (Astragalus hypoglottis)(3)",
    "f20v": "Cardoon, Artichoke (Cynara cardunculus)(3)",
    "f21r": "Pimpernel (Anagallis arvensis)(3)",
    "f21v": "Burning Bush, White Dittany (Dictamnus albus)(3)",
    "f22r": "Vervain, Holy Herb (Verbena officinalis)(3)",
    "f22v": "Tulips (Tulipa gesneriana x suaveolens)(3)",
    "f23r": "Pasque flower (Pulsatilla vulgaris)(3)",
    "f23v": "Borage, Star Flower (Borago officinalis)(3)",
    "f24r": "Cucumber (Cucumis sativus)(3)",
    "f24v": "Kudzu (Pueraria lobata)(4)",
    "f25r": "Wild Thyme (Thymus capitata)(3)",
    "f25v": "Woad (Isatis tinctoria)(3)",
    "f26r": "Self-heal (Prunella vulgaris)(3)",
    "f26v": "Lentil (Lens culinaris)(3)",
    "f27r": "Spinach (Spinacia oleracea)(3)",
    "f27v": "Dianthus (Dianthus superbus)(3)",
    "f28r": "Birthwort, Smearwort, Pipevine (Aristolochia species)(3)",
    "f28v": "White Rhododendron, Snow Flower (Rhododendron caucasicum)(3,4)",
    "f29r": "Romaine, Cos lettuce (Lactuca sativa v. longifolia)(3)",
    "f29v": "Roman Coriander, Black Cumin (Nigella sativa)(3)",
    "f30r": "Healall (Prunella vulgaris)(3)",
    "f30v": "Dodder, Witch’s Hair (Cuscuta europaea)(3)",
    "f31r": "Fleabane, Blue Fleabane (Erigeron acris)(3)",
    "f31v": "Valerian (Valeriana officinalis)",
    "f32r": "Speedwell, Veronica (Veronica triphyllos)(3)",
    "f32v": "Harebell, Bluebell (Campanula rotundifolia)(3)",
    "f33r": "Bladder Campion (Silene vulgaris)(3)",
    "f33v": "Feverfew (Tanacetum parthenium)(3)",
    "f34r": "Canadian Thistle (Cirsium arvense)(4)",
    "f34v": "Honesty, Money plant (Lunaria annua)(93)",
    "f35r": "Radicchio (Cichorium intybus)(3)",
    "f35v": "Black Currant (Ribes nigrum)(3)",
    "f36r": "Delphinium (Delphinium staphisagria)(3)",
    "f36v": "Henbit, Deadnettle (Lamium amplexicaule)(3)",
    "f37r": "Mint, Peppermint (Mentha longifolia)(3)",
    "f37v": "Tassel Flower (Emilia fosbergii)(3)",
    "f38r": "Horsetail (Equesetum arvense)(4)",
    "f38v": "Purple Loosestrife (Lythrum salicaria)(4)",
    "f39r": "Crocus, Saffron (Crocus sativus v. Aquila)(1,4)",
    "f39v": "French Marigold, Striped Marigold (Tagetes patula)(4)",
    "f40r": "Stork’s Bill, Filaree (Erodium malacoides)(3)",
    "f40v": "Crocus, Giant Crocus (Crocus vernus)(3)",
    "f41r": "Wild Marjoram (Origanum vulgare)(3)",
    "f41v": "Coriander, Cilantro (Coriandrum sativum)(3)",
    "f42r": "Rodent Tuber (Typhonium flagelliforme)(4); Fragrant Sumac (Rhus aromatica)(4)",
    "f42v": "European Columbine, Culverwort (Aquilegia vulgaris)(3)",
    "f43r": "Chickweed (Stellaria media)(3)",
    "f43v": "Buckwheat (Fagopyrum esculentum)(4)",
    "f44r": "Mandrake (Mandragora officinarum)(3)",
    "f44v": "Celery (Apium graveolens)(3)",
    "f45r": "Orach, Saltbush (Atriplex hortensis)(3)",
    "f45v": "Lavender (Lavandula angustifolia)(3)",
    "f46r": "Oxeye Daisy (Leucanthemum vulgare)(3)",
    "f46v": "Ploughman’s Spikenard (Inula conyza)(3)",
    "f47r": "Houseleek (Sempervivum tectorum)(3)",
    "f47v": "Lungwort (Pulmonaria officinalis)(3)",
    "f48r": "Henbane (Hyoscyamus niger)(4)",
    "f48v": "Rue, Herb of Grace (Ruta graveolens)(3)",
    "f49r": "Blue Nile Lotus (Nymphaea caerulea)(3)",
    "f49v": "Gotu Kola (Centella asiatica)(4)",
    "f50r": "Masterwort (Astrantia major)(3)",
    "f50v": "Stiff Gentain (Gentiana frigida)(3)",
    "f51r": "European Searocket (Cakile maritima)(3)",
    "f51v": "Sage (Salvia officinalis)(3)",
    "f52r": "Poppy Anemone (Anemone coronaria)(3)",
    "f52v": "Fern, Fiddle Head, Lady Fern (Anthyrium filix femina)(3)",
    "f53r": "Sneezewort (Achillea ptarmica)(3)",
    "f53v": "Hawkweed (Hieracium aurantiacum)(3)",
    "f54r": "Cabbage Thistle (Cirsium oleraceum)(3)",
    "f54v": "Russian Sage (Perovskia atriplicifolia)(3)",
    "f55r": "Fumitory (Fumaria officinalis)(3)",
    "f55v": "Broccoli (Brassica oleracea)(3)",
    "f56r": "Sundew (Drosera intermedia)(3)",
    "f56v": "Sago Palm (Cycas revoluta)(3)",
    "f57r": "Blue Field Madder (Sherardia arvensis)(3)",
    "f65r": "Ladies Mantle (Alchemilla vulgaris)(3)",
    "f65v": "Cornflower (Centaurea cyanus)(3)",
    "f66v": "Winter Savory (Satureja montana)(3)",
    "f87r": "Summer Savory (Satureja hortensis)(3)",
    "f87v": "Primrose (Primula vulgaris)(3); Lousewort, Wood Betony (Pedicularis flammea)(3)",
    "f89v": "Calla Lily (Zantedeschia species)(1)",
    "f90r1": "Opium Poppy (Papaver somniferum)(1)",
    "f90r2": "Creeping Bluebell (Campanula rapunculoides)(4)",
    "f90v1": "Arugula, Rocket (Eruca vesicaria)(3)",
    "f90v2": "Fleabane (Conyza bonariensis)(3)",
    "f93r": "Tansy (Tanacetum vulgare)(4)",
    "f93v": "Baneberry, Red (Actaea rubra)(4)",
    "f94r": "Moonwort, Moonfern (Botrychium lunaria)(2)",
    "f94v": "Corncockle, Red Campion (Agrostemma githago)(3)",
    "f95r1": "Liquorice (Glycyrrhiza glabra)(3)",
    "f95r2": "Plantain, Ribwort, Kemps (Plantago lanceolata)(3)",
    "f95v1": "Hollyhock (Althaea rosea)(3)",
    "f95v2": "Elderberry (Sambucus nigra)(3)",
    "f96r": "Hellebore, Dungwort (Helleborus foetidus)(4)",
    "f96v": "Black Bryony (Tamus communis)(3)",
    "f99v": "Venus Fly Trap (Dionaea muscipula)(4)",
    "f101v1": "Ginger (Zingiber officinale)(4)",
}

def main():
    out_dir = Path("docs") if Path("docs").exists() else Path(".")
    (out_dir / "voynich_botany_index.json").write_text(
        json.dumps(BOTANY_TABLE, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lex_path = out_dir / "voynich_nomenclator_lexicon.json"
    lexicon = json.loads(lex_path.read_text(encoding="utf-8"))

    # Часть 3: Обогащение сектора R1 = 7 и кластеризация глаголов R1 = 3
    enriched_count = 0
    for addr, entry in lexicon.items():
        if entry.get("r1") != 7:
            continue
        candidates = []
        for fol in entry.get("herbal_folios", {}):
            if fol in BOTANY_TABLE:
                candidates.append(f"{fol}: {BOTANY_TABLE[fol]}")
        for lbl in entry.get("pharma_labels", []):
            fol_part = lbl.split(".")[0]
            if fol_part in BOTANY_TABLE:
                candidates.append(f"{fol_part}: {BOTANY_TABLE[fol_part]}")
        if candidates:
            uniq = list(dict.fromkeys(candidates))
            entry["botanical_candidates"] = uniq
            entry["description"] += f" | Ботаника: {'; '.join(uniq[:2])}"
            enriched_count += 1

    lex_path.write_text(json.dumps(lexicon, ensure_ascii=False, indent=2), encoding="utf-8")

    corpus_jsonl = out_dir / "voynich_decoded_corpus.jsonl"
    verb_cnt = Counter()
    verb_forms = defaultdict(Counter)
    verb_herbs = defaultdict(Counter)
    verb_forms_r2 = defaultdict(Counter)

    with corpus_jsonl.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            toks = rec["tokens"]
            for i, t in enumerate(toks):
                addr = t["addr"]
                if not addr.startswith("3."):
                    continue
                verb_cnt[addr] += 1
                verb_forms[addr][t["eva"].lower()] += 1
                for j in range(max(0, i - 2), min(len(toks), i + 3)):
                    if i == j:
                        continue
                    nb = toks[j]["addr"]
                    if nb.startswith("7."):
                        verb_herbs[addr][nb] += 1
                    elif nb.startswith("2."):
                        verb_forms_r2[addr][nb] += 1

    print(f"Ботанический индекс сохранён. Обогащено узлов R1=7: {enriched_count}")
    print("\n=== ТОП-25 ГЛАГОЛОВ ОБРАБОТКИ (R1=3) И ИХ ОКРУЖЕНИЕ (R1=7, R1=2) ===")
    for addr, cnt in verb_cnt.most_common(25):
        top_w = verb_forms[addr].most_common(1)[0][0]
        h_list = []
        for h_addr, h_c in verb_herbs[addr].most_common(2):
            bot = lexicon.get(h_addr, {}).get("botanical_candidates", [])
            b_tag = f" ({bot[0].split(': ')[1].split(' (')[0]})" if bot else ""
            h_list.append(f"{h_addr}{b_tag}x{h_c}")
        v_list = [f"{v_addr}x{v_c}" for v_addr, v_c in verb_forms_r2[addr].most_common(2)]
        print(f"  {addr:7s} ({top_w:8s}) | {cnt:3d}x | Травы: {', '.join(h_list) or '-':35s} | Сосуды/формы: {', '.join(v_list) or '-'}")

if __name__ == "__main__":
    main()
