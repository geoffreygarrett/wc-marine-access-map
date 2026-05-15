# Restricted fishing areas — data audit

This audit tracks enclosures and restriction layers relevant to penguin colonies,
biosphere reserves, and gazetted marine zones. It does **not** provide legal advice.

## Currently integrated

### DFFE SAMPAZ (April 2022)
- **Betty's Bay Marine Protected Area** (includes Stony Point African penguin colony coastline).
- Classified from SAMPAZ zone text as `controlled_permit_required` unless rules indicate no-take.
- Clips into AOI `pringle_to_hawston`.

### Kogelberg Biosphere Reserve (`kobio_zones_final.shp`)
- Source: user-provided SANBI/Kogelberg biosphere zonation.
- **2 marine polygons** (Core + Buffer) ingested as `restricted_enclosure` layers merged into marine zones.
- Full biosphere zonation (terrestrial + marine) exported as map overlay.
- CRS assumed EPSG:4326 from geographic bounds when .prj is absent.

### Stony Point and Dyer Island court-ordered closures (March 2025) — digitized references
- Source geometry digitized by project team from published visual communication.
- Rendered as black dashed reference boundaries in maps and legend.
- Intended for orientation and reporting context, not legal boundary determinations.

## Stony Point / penguin colony context

- Stony Point lies within the **Betty's Bay MPA** SAMPAZ polygon (verify on map for `pringle_to_hawston`).
- **2025 court-ordered purse-seine closures** (sardine/anchovy) around key penguin colonies, including
  Stony Point (Hangklip to Kerries Bay), are **not yet mapped** as vector enclosures in this repo.
- Action: obtain official closure polygon or service from DFFE/CapeNature/DAFF and register in
  `config/sources.yaml` as `restricted_enclosure`.

## Per-AOI coverage

### False Bay (`false_bay`)
- Marine/restriction polygons: **9**
  - Table Mountain National Park Marine Protected Area: 7
  - Helderberg Marine Protected Area: 1
  - Kogelberg Biosphere Reserve: 1
- Access classes: {'restricted_no_take': 7, 'controlled_permit_required': 2}
- Stony Point reference point inside AOI bbox: **False**
- Kogelberg biosphere features (all): 10 | marine: 1

### Pringle Bay to Hawston (`pringle_to_hawston`)
- Marine/restriction polygons: **5**
  - Walker Bay Whale Sanctuary Marine Protected Area: 2
  - Kogelberg Biosphere Reserve: 2
  - Betty's Bay Marine Protected Area: 1
- Access classes: {'restricted_no_take': 2, 'controlled_permit_required': 2, 'seasonal_restriction': 1}
- Stony Point reference point inside AOI bbox: **True**
- Kogelberg biosphere features (all): 24 | marine: 2

### Hawston to Quoin Point (`hawston_to_quoin_point`)
- Marine/restriction polygons: **2**
  - Walker Bay Whale Sanctuary Marine Protected Area: 2
- Access classes: {'restricted_no_take': 1, 'seasonal_restriction': 1}
- Stony Point reference point inside AOI bbox: **True**
- Kogelberg biosphere features (all): 0 | marine: 0

## Recommended additional sources (not yet configured)

1. **Penguin colony purse-seine / small-pelagic closure polygons** (2025 court order) — vector from authority.
2. **CapeNature / SANBI colony buffer distances** if published as GIS (not just policy PDFs).
3. **Whale sanctuary / seasonal shore restrictions** along Overberg coast (if separate from SAMPAZ).
4. **Harbour exclusion zones** around operational fishing harbours (Hawston, Gansbaai) if needed for access analysis.
5. **Provincial coastal management lines** (WCGIS DEADP services) for land-sea interface checks.

## Manual verification checklist

- [ ] Confirm Betty's Bay MPA boundary matches latest gazette.
- [ ] Add Stony Point–specific closure polygon when vector is available.
- [ ] Cross-check Kogelberg marine biosphere rules vs national fisheries regulations.
- [ ] Validate overlap between SAMPAZ and biosphere layers (avoid double-counting in reporting).
- [ ] Review seasonal restrictions not captured in SAMPAZ April 2022 snapshot.
