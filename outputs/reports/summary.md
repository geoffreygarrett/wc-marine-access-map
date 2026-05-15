# Western Cape Marine Access Summary

## Data Sources Used
- `sampaz_apr2022` (marine_zone) - DFFE EGIS / SAMPAZ
- `wc_ports_harbours` (access_point) - Western Cape GIS
- `wc_cape_town_launch_sites` (access_point) - Western Cape GIS
- `wc_overberg_launch_sites` (access_point) - Western Cape GIS
- `kogelberg_biosphere_zones` (biosphere_overlay) - SANBI / Kogelberg Biosphere Reserve
- `kogelberg_marine_restrictions` (restricted_enclosure) - SANBI / Kogelberg Biosphere Reserve
- `stony_point_court_closure_2025` (court_ordered_closure) - Project digitization from BBRA visual representation
- `dyer_island_court_closure_2025` (court_ordered_closure) - Project digitization from website visual representation

## Source Quality Notes
- Census 2022 labour module has documented quality caveats; unemployment is handled as configurable and nullable.
- This project does not infer unemployment over marine polygons.

## Per-AOI Marine Classification Counts
- `false_bay`: {'restricted_no_take': 7, 'controlled_permit_required': 2}
- `pringle_to_hawston`: {'restricted_no_take': 2, 'controlled_permit_required': 2, 'seasonal_restriction': 1}
- `hawston_to_quoin_point`: {'restricted_no_take': 1, 'seasonal_restriction': 1}

## Access Points Found
- Total access points normalized: 116

## Socio-economic Metric
- Confidence: `unknown`
- Notes: No socio-economic geometry/metric records selected.

## TODO Manual Verification
- Validate ArcGIS source URLs and field mappings against current DFFE/WCGIS services.
- Replace AOI bounding boxes with coastline-following polygons.
- Review unknown zone classifications (`unknown_verify`) manually.