from __future__ import annotations

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from marine_zones.aoi import aoi_display_name, load_areas
from marine_zones.classify import classify_access_class
from marine_zones.config import Paths

STONY_POINT_LONLAT = (19.272, -34.374)  # approximate colony / Betty's Bay coast


def normalize_kogelberg_marine_enclosures(gdf: gpd.GeoDataFrame, source_name: str, source_label: str) -> gpd.GeoDataFrame:
    """Normalize Kogelberg marine biosphere polygons into marine zone schema."""
    if "ECOSYSTEM" in gdf.columns:
        work = gdf[gdf["ECOSYSTEM"].astype(str).str.lower() == "marine"].copy()
    else:
        work = gdf.copy()
    if work.empty:
        return gpd.GeoDataFrame(
            columns=[
                "source",
                "source_date",
                "dataset_name",
                "zone_name",
                "mpa_name",
                "legal_status",
                "activity_summary",
                "access_class",
                "confidence",
                "notes",
                "geometry",
            ],
            geometry="geometry",
            crs=gdf.crs,
        )

    work["zone_name"] = "Kogelberg marine " + work["BIOKG_ZONE"].astype(str)
    work["mpa_name"] = "Kogelberg Biosphere Reserve"
    work["legal_status"] = work["BIOKG_ZONE"].astype(str) + " (marine biosphere)"
    work["activity_summary"] = (
        "Kogelberg marine biosphere " + work["BIOKG_ZONE"].astype(str) + "; verify against fisheries gazettes"
    )

    def _classify_row(row: pd.Series) -> tuple[str, str, str]:
        zone = str(row.get("BIOKG_ZONE", "")).lower()
        if zone == "core":
            return (
                "restricted_no_take",
                "medium",
                "Kogelberg marine core zone; confirm overlap with species-specific fishing closures.",
            )
        if zone in {"buffer", "transition"}:
            return (
                "controlled_permit_required",
                "medium",
                "Kogelberg marine buffer/transition; not a substitute for MPA or colony closure polygons.",
            )
        return classify_access_class(row.get("activity_summary"))

    classified = work.apply(_classify_row, axis=1, result_type="expand")
    work["access_class"] = classified[0]
    work["confidence"] = classified[1]
    work["notes"] = classified[2]
    work["source"] = source_label
    work["source_date"] = None
    work["dataset_name"] = source_name
    cols = [
        "source",
        "source_date",
        "dataset_name",
        "zone_name",
        "mpa_name",
        "legal_status",
        "activity_summary",
        "access_class",
        "confidence",
        "notes",
        "geometry",
    ]
    return gpd.GeoDataFrame(work[cols], geometry="geometry", crs=gdf.crs)


def normalize_biosphere_overlay(gdf: gpd.GeoDataFrame, source_label: str) -> gpd.GeoDataFrame:
    out = gdf.copy()
    out["zone_name"] = (
        "Kogelberg "
        + out["BIOKG_ZONE"].astype(str)
        + " ("
        + out["ECOSYSTEM"].astype(str)
        + ")"
    )
    out["zone_type"] = out["BIOKG_ZONE"].astype(str)
    out["ecosystem"] = out["ECOSYSTEM"].astype(str)
    out["source"] = source_label
    out["notes"] = "Biosphere reserve zonation; marine features used for fishing restriction context."
    cols = ["source", "zone_name", "zone_type", "ecosystem", "notes", "geometry"]
    return gpd.GeoDataFrame(out[cols], geometry="geometry", crs=gdf.crs)


def write_restricted_areas_audit(
    paths: Paths,
    areas_config: str,
    marine_all: gpd.GeoDataFrame,
    biosphere_all: gpd.GeoDataFrame | None,
) -> None:
    areas = load_areas(areas_config)
    lines = [
        "# Restricted fishing areas — data audit",
        "",
        "This audit tracks enclosures and restriction layers relevant to penguin colonies,",
        "biosphere reserves, and gazetted marine zones. It does **not** provide legal advice.",
        "",
        "## Currently integrated",
        "",
        "### DFFE SAMPAZ (April 2022)",
        "- **Betty's Bay Marine Protected Area** (includes Stony Point African penguin colony coastline).",
        "- Classified from SAMPAZ zone text as `controlled_permit_required` unless rules indicate no-take.",
        "- Clips into AOI `pringle_to_hawston`.",
        "",
        "### Kogelberg Biosphere Reserve (`kobio_zones_final.shp`)",
        "- Source: user-provided SANBI/Kogelberg biosphere zonation.",
        "- **2 marine polygons** (Core + Buffer) ingested as `restricted_enclosure` layers merged into marine zones.",
        "- Full biosphere zonation (terrestrial + marine) exported as map overlay.",
        "- CRS assumed EPSG:4326 from geographic bounds when .prj is absent.",
        "",
        "### Stony Point and Dyer Island court-ordered closures (March 2025) — digitized references",
        "- Source geometry digitized by project team from published visual communication.",
        "- Rendered as black dashed reference boundaries in maps and legend.",
        "- Intended for orientation and reporting context, not legal boundary determinations.",
        "",
        "## Stony Point / penguin colony context",
        "",
        "- Stony Point lies within the **Betty's Bay MPA** SAMPAZ polygon (verify on map for `pringle_to_hawston`).",
        "- **2025 court-ordered purse-seine closures** (sardine/anchovy) around key penguin colonies, including",
        "  Stony Point (Hangklip to Kerries Bay), are **not yet mapped** as vector enclosures in this repo.",
        "- Action: obtain official closure polygon or service from DFFE/CapeNature/DAFF and register in",
        "  `config/sources.yaml` as `restricted_enclosure`.",
        "",
        "## Per-AOI coverage",
        "",
    ]

    for _, area in areas.iterrows():
        slug = area["aoi_name"]
        display = area.get("display_name", aoi_display_name(slug))
        aoi_poly = gpd.GeoDataFrame([area], geometry="geometry", crs=areas.crs)
        marine_clip = (
            gpd.overlay(marine_all.to_crs(areas.crs), aoi_poly, how="intersection")
            if not marine_all.empty
            else gpd.GeoDataFrame()
        )
        lines.append(f"### {display} (`{slug}`)")
        lines.append(f"- Marine/restriction polygons: **{len(marine_clip)}**")
        if not marine_clip.empty and "mpa_name" in marine_clip.columns:
            for mpa, count in marine_clip["mpa_name"].value_counts().items():
                lines.append(f"  - {mpa}: {count}")
        if not marine_clip.empty and "access_class" in marine_clip.columns:
            lines.append(f"- Access classes: {marine_clip['access_class'].value_counts().to_dict()}")
        stony_pt = gpd.GeoSeries([Point(STONY_POINT_LONLAT)], crs="EPSG:4326")
        inside = aoi_poly.to_crs("EPSG:4326").contains(stony_pt.iloc[0]).any()
        lines.append(f"- Stony Point reference point inside AOI bbox: **{inside}**")
        if biosphere_all is not None and not biosphere_all.empty:
            bio_clip = gpd.overlay(biosphere_all.to_crs(areas.crs), aoi_poly, how="intersection")
            if "ecosystem" in bio_clip.columns:
                marine_bio = bio_clip[bio_clip["ecosystem"].astype(str).str.lower() == "marine"]
            else:
                marine_bio = bio_clip
            lines.append(f"- Kogelberg biosphere features (all): {len(bio_clip)} | marine: {len(marine_bio)}")
        lines.append("")

    lines.extend(
        [
            "## Recommended additional sources (not yet configured)",
            "",
            "1. **Penguin colony purse-seine / small-pelagic closure polygons** (2025 court order) — vector from authority.",
            "2. **CapeNature / SANBI colony buffer distances** if published as GIS (not just policy PDFs).",
            "3. **Whale sanctuary / seasonal shore restrictions** along Overberg coast (if separate from SAMPAZ).",
            "4. **Harbour exclusion zones** around operational fishing harbours (Hawston, Gansbaai) if needed for access analysis.",
            "5. **Provincial coastal management lines** (WCGIS DEADP services) for land-sea interface checks.",
            "",
            "## Manual verification checklist",
            "",
            "- [ ] Confirm Betty's Bay MPA boundary matches latest gazette.",
            "- [ ] Add Stony Point–specific closure polygon when vector is available.",
            "- [ ] Cross-check Kogelberg marine biosphere rules vs national fisheries regulations.",
            "- [ ] Validate overlap between SAMPAZ and biosphere layers (avoid double-counting in reporting).",
            "- [ ] Review seasonal restrictions not captured in SAMPAZ April 2022 snapshot.",
        ]
    )
    paths.outputs_reports.mkdir(parents=True, exist_ok=True)
    (paths.outputs_reports / "restricted_areas_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
