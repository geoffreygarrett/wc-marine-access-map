# Western Cape Marine Access / Coastal Socio-economic Mapping

This repository provides a reproducible geospatial workflow for three Western Cape coastal AOIs:

- `false_bay`
- `pringle_to_hawston`
- `hawston_to_quoin_point`

It ingests authoritative marine/access datasets where available, normalizes them into consistent GeoJSON outputs, clips to AOIs, and renders static maps.

## Project Purpose

- Map marine fishing/access zone classes using configured gazetted/source layers.
- Map ports, fishing harbours, and public launch/slipway access points where data exists.
- Attach unemployment or a labour-market proxy to adjacent coastal land geographies (wards/municipalities), never to marine polygons.

## Repo Structure

```
data/
  raw/
  interim/
  processed/
notebooks/
scripts/
src/marine_zones/
outputs/
  geojson/
  maps/
  reports/
config/
  areas.yaml
  sources.yaml
tests/
```

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Optional interactive map extras:

```bash
pip install -e ".[map]"
```

## Data Source Setup

1. Edit `config/sources.yaml`.
2. Enable and set authoritative ArcGIS layer URLs for DFFE/WCGIS services.
3. For local downloads, place files under `data/raw/source_drop/` and update source `path`.
4. Ensure socio-economic table join keys match ward/municipality geometry IDs.

If auto-download fails, leave source stubs disabled and ingest local files manually.

## Add Raw Files Manually

- Vector files (`.shp`, `.gpkg`, `.geojson`, `.kml`): register as `source_type: local_vector`.
- Tables (`.csv`, `.xlsx`): register as `source_type: local_table`.
- Run ingestion after config update.

## Run Workflow

```bash
python -m marine_zones.ingest --config config/sources.yaml
python -m marine_zones.normalize --config config/sources.yaml --areas config/areas.yaml
python -m marine_zones.plotting --areas config/areas.yaml --layout landscape-a4
```

Outputs are written to:

- `outputs/geojson/`
- `outputs/maps/`
- `outputs/reports/summary.md`
- `outputs/reports/<aoi>_map_quality.md`

Plot outputs use landscape report layouts by default:

- `*_overview_landscape.png` (A4 landscape, 300 DPI)
- `western_cape_marine_access_overview_landscape.png`

Optional layouts and flags:

```bash
python -m marine_zones.plotting --areas config/areas.yaml --layout presentation-16-9
python -m marine_zones.plotting --aoi false_bay --layout landscape-a4 --export-pdf
python -m marine_zones.plotting --areas config/areas.yaml --no-basemap
python -m marine_zones.plotting --areas config/areas.yaml --show-all-legend-classes
```

Basemap tiles (CartoDB Positron) are enabled when `contextily` is installed.

## Source Caveats and Quality Notes

- DFFE/EGIS SAMPAZ or gazetted MPA zonation layers should be treated as marine zone source-of-truth.
- Stats SA noted Census 2022 labour-module release constraints due to reporting/coverage concerns.
- Do not invent ward unemployment values. Where unavailable, values are left null with explicit notes.
- Allowed socio-economic fallback metrics include municipality unemployment, working-age share, or other documented labour-market proxy.
- `unknown_verify` is preferred over guessing for uncertain marine classification.

## Legal Caveat

This repository is **not legal fishing advice**. Fishing legality depends on current permits, target species, seasons, gear, bag limits, local notices, and current gazetted closures/restrictions.
