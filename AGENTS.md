# Agent guide — Western Cape Marine Access Map

Reproducible geospatial pipeline: ingest sources → normalize to GeoJSON per AOI → render publication maps.

## AOIs (`config/areas.yaml`)

| Slug | Display name |
|------|----------------|
| `false_bay` | False Bay |
| `pringle_to_hawston` | Pringle Bay to Hawston |
| `hawston_to_quoin_point` | Hawston to Quoin Point |

AOIs are **bounding boxes** today (not coastline-following polygons).

## Commands (run in order after source changes)

```bash
python3 -m marine_zones.ingest --config config/sources.yaml
python3 -m marine_zones.normalize --config config/sources.yaml --areas config/areas.yaml
python3 -m marine_zones.plotting --areas config/areas.yaml --layout both
```

Single AOI: `--aoi false_bay`. Tests: `python3 -m pytest -q`.

## Source of truth vs generated

| Edit here | Generated (do not hand-edit) |
|-----------|------------------------------|
| `config/sources.yaml`, `config/areas.yaml` | `data/raw/*.geojson` |
| `data/manual/**`, `data/raw/source_drop/**` | `outputs/geojson/*` |
| `src/marine_zones/**` | `outputs/maps/*`, `outputs/reports/*` |

## Module map (`src/marine_zones/`)

| Module | Role |
|--------|------|
| `sources.py` / `ingest.py` | Load `config/sources.yaml`; fetch ArcGIS or copy local vectors to `data/raw/` |
| `normalize.py` | Classify zones, clip per AOI, write `outputs/geojson/{aoi}_*.geojson` |
| `classify.py` | Text → `access_class` for SAMPAZ rows |
| `marine_display.py` | Betty's Bay SAMPAZ extract/drop; display field helpers |
| `render_semantics.py` | **Plot-time** split: marine fills vs biosphere context vs reference lines; legend groups |
| `restricted_areas.py` | Kogelberg normalization; `restricted_areas_audit.md` |
| `plotting.py` | Map figures (`*_figure_landscape`, `*_map_only`, overview) |
| `place_labels.py` | Town labels kept inside map extent |
| `aoi.py` | AOI load, place-label fallbacks |

## Marine zone design (important)

1. **SAMPAZ** (`kind: marine_zone`) — national MPA sub-zones; classified via `classify.py`.
2. **Kogelberg** — same shapefile feeds `biosphere_overlay` (context) and `restricted_enclosure` (marine merge). At **plot** time, Kogelberg is moved to biosphere styling via `prepare_aoi_plot_layers()` in `render_semantics.py`, not drawn as generic SAMPAZ fills.
3. **Betty's Bay SAMPAZ** — removed from filled marine zones; exported as `{aoi}_sampaz_reference.geojson` and drawn as **dashed MPA boundary** only.
4. **Court-ordered closures** (`kind: court_ordered_closure`) — digitized references in `data/manual/closures/`; dashed black reference lines, not legal advice.

## Plotting conventions

- CRS: WGS84 in GeoJSON; maps use Web Mercator (`EPSG:3857`) in `plotting.py`.
- Legend: grouped (Marine / Biosphere / Reference / Points) via `build_legend_handles` + `render_semantics` constants.
- Legend position: `LEGEND_LOCS` per AOI (default `upper center`); north arrow position follows legend (`north_arrow_axes_coords`).
- Town labels: `place_labels.choose_label_placement()` — never use blind `offset points` without fit check.
- Defaults: AOI boundary on; graticule on; basemap CartoDB Positron (no labels) when `contextily` installed.

## Config: adding a source

Add a block to `config/sources.yaml` with `name`, `enabled`, `kind`, `source_type` (`arcgis_rest` | `local_vector` | `local_table`), then wire handling in `normalize.py` if `kind` is new.

Kinds in use: `marine_zone`, `access_point`, `biosphere_overlay`, `restricted_enclosure`, `sampaz_reference`, `court_ordered_closure`, `socioeconomic_geometry`, `socioeconomic_table`.

## Quality / legal

- Not legal fishing advice. Prefer `unknown_verify` over guessing classifications.
- Do not invent ward unemployment; socio sources often disabled.
- After normalize, check `outputs/reports/summary.md`, `restricted_areas_audit.md`, `{aoi}_map_quality.md`.

## Tests to run when touching…

| Area | Tests |
|------|--------|
| Classification | `tests/test_classify.py` |
| Kogelberg / Betty's Bay | `tests/test_restricted_areas.py`, `tests/test_marine_display.py` |
| Plot layers / legend | `tests/test_render_semantics.py`, `tests/test_plotting_legend_groups.py` |
| Labels / layout | `tests/test_place_labels.py`, `tests/test_plotting.py` |

## Commits

Only commit when the user asks. Do not commit `outputs/` unless they request a release package update.
