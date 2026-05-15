from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from marine_zones.aoi import adjacent_buffer, load_areas
from marine_zones.classify import classify_access_class, classify_access_point_type
from marine_zones.config import Paths
from marine_zones.restricted_areas import (
    normalize_biosphere_overlay,
    normalize_kogelberg_marine_enclosures,
    write_restricted_areas_audit,
)
from marine_zones.socioeconomic import (
    SOCIO_COLUMNS,
    blank_socioeconomic_from_geometry,
    build_socioeconomic_gdf,
    infer_geo_columns,
    summarize_socio_confidence,
)
from marine_zones.sources import SourceDefinition, load_sources, output_path_for_source
from marine_zones.utils import safe_to_file

MARINE_COLUMNS = [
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
]

ACCESS_COLUMNS = ["source", "name", "type", "municipality", "status", "notes"]
REFERENCE_COLUMNS = ["source", "dataset_name", "reference_type", "notes"]


def _first_value(row: pd.Series, candidates: list[str]) -> Any:
    for c in candidates:
        if c in row and pd.notna(row[c]):
            return row[c]
    return None


def _read_raw_source(source: SourceDefinition) -> gpd.GeoDataFrame | pd.DataFrame:
    path = output_path_for_source(source)
    if not path.exists():
        raise FileNotFoundError(f"Raw source not ingested yet: {path}")
    if source.source_type == "local_table":
        return pd.read_csv(path)
    return gpd.read_file(path)


def normalize_marine_zones(gdf: gpd.GeoDataFrame, source: SourceDefinition) -> gpd.GeoDataFrame:
    hints = source.field_hints or {}
    zone_cols = hints.get("zone_name", ["zone_name", "ZONE_NAME", "name", "NAME"])
    mpa_cols = hints.get("mpa_name", ["mpa_name", "MPA_NAME", "MPA", "area_name"])
    legal_cols = hints.get("legal_status", ["legal_status", "STATUS", "LEGAL_STAT", "status"])
    activity_cols = hints.get("activity_summary", ["activity_summary", "ACTIVITY", "DESCRIPTION", "desc"])

    out = gdf.copy()
    out["zone_name"] = out.apply(lambda r: _first_value(r, zone_cols), axis=1)
    out["mpa_name"] = out.apply(lambda r: _first_value(r, mpa_cols), axis=1)
    out["legal_status"] = out.apply(lambda r: _first_value(r, legal_cols), axis=1)
    out["activity_summary"] = out.apply(lambda r: _first_value(r, activity_cols), axis=1)
    raw_text = (
        out["zone_name"].fillna("").astype(str)
        + " "
        + out["legal_status"].fillna("").astype(str)
        + " "
        + out["activity_summary"].fillna("").astype(str)
    )
    classes = raw_text.apply(classify_access_class)
    out["access_class"] = classes.apply(lambda t: t[0])
    out["confidence"] = classes.apply(lambda t: t[1])
    out["notes"] = classes.apply(lambda t: t[2])
    outside_mask = out["access_class"].eq("unrestricted_or_outside_mpa")
    out.loc[
        outside_mask,
        "notes",
    ] = "outside known MPA layer; still subject to national fisheries regulations"

    out["source"] = source.source or source.name
    out["source_date"] = source.source_date
    out["dataset_name"] = source.dataset_name or source.name
    cols = MARINE_COLUMNS + ["geometry"]
    return gpd.GeoDataFrame(out[cols], geometry="geometry", crs=gdf.crs)


def normalize_access_points(gdf: gpd.GeoDataFrame, source: SourceDefinition) -> gpd.GeoDataFrame:
    out = gdf.copy()
    name_col = next(
        (c for c in ["name", "NAME", "site_name", "HARBOUR", "GAZETTE_NA", "ENTITY_NAME"] if c in out.columns),
        None,
    )
    status_col = next((c for c in ["status", "STATUS", "operational"] if c in out.columns), None)
    municipality_col = next(
        (c for c in ["municipality", "MUNICIPALITY", "mun_name", "LOCAL", "DISTRICT"] if c in out.columns),
        None,
    )

    out["name"] = out[name_col].astype(str) if name_col else source.name
    combined_type_text = out.apply(
        lambda r: " ".join(
            [
                str(r[name_col]) if name_col else "",
                str(source.dataset_name or ""),
                str(r.get("type", "")),
            ]
        ),
        axis=1,
    )
    out["type"] = combined_type_text.apply(classify_access_point_type)
    out["municipality"] = out[municipality_col].astype(str) if municipality_col else None
    out["status"] = out[status_col].astype(str) if status_col else None
    out["notes"] = source.notes
    out["source"] = source.source or source.name
    cols = ACCESS_COLUMNS + ["geometry"]
    return gpd.GeoDataFrame(out[cols], geometry="geometry", crs=gdf.crs)


def validate_schema(gdf: gpd.GeoDataFrame, required_columns: list[str], label: str) -> None:
    missing = [c for c in required_columns if c not in gdf.columns]
    if missing:
        raise ValueError(f"{label} schema missing columns: {missing}")


def normalize_reference_overlay(gdf: gpd.GeoDataFrame, source: SourceDefinition) -> gpd.GeoDataFrame:
    out = gdf.copy()
    out["source"] = source.source or source.name
    out["dataset_name"] = source.dataset_name or source.name
    out["reference_type"] = source.kind
    out["notes"] = source.notes or ""
    cols = REFERENCE_COLUMNS + ["geometry"]
    return gpd.GeoDataFrame(out[cols], geometry="geometry", crs=gdf.crs)


def _clip_points(points: gpd.GeoDataFrame, polygon: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    mask_geom = polygon.geometry.union_all()
    return points[points.geometry.within(mask_geom)]


def _clip_polygons(polygons: gpd.GeoDataFrame, polygon: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    return gpd.overlay(polygons, polygon, how="intersection")


def _write_column_mapping_report(report: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")


def _build_socioeconomic(
    geometry_source: SourceDefinition | None,
    table_source: SourceDefinition | None,
) -> gpd.GeoDataFrame:
    if geometry_source is None:
        return gpd.GeoDataFrame(columns=SOCIO_COLUMNS + ["geometry"], geometry="geometry", crs="EPSG:4326")
    geo = _read_raw_source(geometry_source)
    if not isinstance(geo, gpd.GeoDataFrame):
        raise ValueError("Socio-economic geometry source must be a vector layer.")

    code_col, name_col = infer_geo_columns(geo)
    if table_source is None:
        return blank_socioeconomic_from_geometry(
            geometry_gdf=geo,
            geo_code_col=code_col,
            geo_name_col=name_col,
            geo_level="ward",
            metric_name="unemployment_rate",
            source=geometry_source.source or geometry_source.name,
            source_year=geometry_source.source_date,
        )

    table = _read_raw_source(table_source)
    if not isinstance(table, pd.DataFrame):
        raise ValueError("Socio-economic table source must be a table.")
    join_key_table = table_source.join_key_table or "geo_code"
    metric_candidates = table_source.metric_candidates or ["unemployment_rate"]
    return build_socioeconomic_gdf(
        geometry_gdf=geo,
        table_df=table,
        join_key_geo=code_col,
        join_key_table=join_key_table,
        metric_candidates=metric_candidates,
        metric_unit=table_source.metric_unit or "percent",
        source=table_source.source or table_source.name,
        source_year=table_source.source_year,
        confidence_default=table_source.confidence_default or "low",
    )


def run_normalization(sources_config: str, areas_config: str) -> None:
    paths = Paths()
    areas = load_areas(areas_config)
    area_buffers = adjacent_buffer(areas, distance_m=10000)
    sources = [s for s in load_sources(sources_config) if s.enabled]

    marine_frames: list[gpd.GeoDataFrame] = []
    access_frames: list[gpd.GeoDataFrame] = []
    biosphere_frames: list[gpd.GeoDataFrame] = []
    reference_frames: list[gpd.GeoDataFrame] = []
    col_report: dict[str, Any] = {}
    socioeconomic_geometry_source: SourceDefinition | None = None
    socioeconomic_table_source: SourceDefinition | None = None

    for source in sources:
        raw = _read_raw_source(source)
        if source.kind == "marine_zone":
            if not isinstance(raw, gpd.GeoDataFrame):
                raise ValueError(f"Marine source '{source.name}' must be vector data.")
            normalized = normalize_marine_zones(raw, source)
            marine_frames.append(normalized)
            col_report[source.name] = {"input_columns": list(raw.columns), "output_columns": MARINE_COLUMNS}
        elif source.kind == "access_point":
            if not isinstance(raw, gpd.GeoDataFrame):
                raise ValueError(f"Access source '{source.name}' must be vector data.")
            normalized = normalize_access_points(raw, source)
            access_frames.append(normalized)
            col_report[source.name] = {"input_columns": list(raw.columns), "output_columns": ACCESS_COLUMNS}
        elif source.kind == "biosphere_overlay":
            if not isinstance(raw, gpd.GeoDataFrame):
                raise ValueError(f"Biosphere source '{source.name}' must be vector data.")
            if raw.crs is None:
                raw = raw.set_crs("EPSG:4326")
            normalized = normalize_biosphere_overlay(raw, source.source or source.name)
            biosphere_frames.append(normalized)
            col_report[source.name] = {
                "input_columns": list(raw.columns),
                "output_columns": list(normalized.columns),
            }
        elif source.kind == "restricted_enclosure":
            if not isinstance(raw, gpd.GeoDataFrame):
                raise ValueError(f"Restricted enclosure source '{source.name}' must be vector data.")
            if raw.crs is None:
                raw = raw.set_crs("EPSG:4326")
            normalized = normalize_kogelberg_marine_enclosures(
                raw,
                source_name=source.dataset_name or source.name,
                source_label=source.source or source.name,
            )
            if not normalized.empty:
                marine_frames.append(normalized)
            col_report[source.name] = {
                "input_columns": list(raw.columns),
                "output_columns": MARINE_COLUMNS,
                "marine_rows": len(normalized),
            }
        elif source.kind in {"sampaz_reference", "court_ordered_closure"}:
            if not isinstance(raw, gpd.GeoDataFrame):
                raise ValueError(f"Reference source '{source.name}' must be vector data.")
            if raw.crs is None:
                raw = raw.set_crs("EPSG:4326")
            normalized = normalize_reference_overlay(raw, source)
            reference_frames.append(normalized)
            col_report[source.name] = {
                "input_columns": list(raw.columns),
                "output_columns": REFERENCE_COLUMNS,
                "rows": len(normalized),
            }
        elif source.kind == "socioeconomic_geometry":
            socioeconomic_geometry_source = source
        elif source.kind == "socioeconomic_table":
            socioeconomic_table_source = source

    marine_all = (
        gpd.GeoDataFrame(pd.concat(marine_frames, ignore_index=True), geometry="geometry", crs="EPSG:4326")
        if marine_frames
        else gpd.GeoDataFrame(columns=MARINE_COLUMNS + ["geometry"], geometry="geometry", crs="EPSG:4326")
    )
    access_all = (
        gpd.GeoDataFrame(pd.concat(access_frames, ignore_index=True), geometry="geometry", crs="EPSG:4326")
        if access_frames
        else gpd.GeoDataFrame(columns=ACCESS_COLUMNS + ["geometry"], geometry="geometry", crs="EPSG:4326")
    )
    socio_all = _build_socioeconomic(socioeconomic_geometry_source, socioeconomic_table_source)
    biosphere_all = (
        gpd.GeoDataFrame(pd.concat(biosphere_frames, ignore_index=True), geometry="geometry", crs="EPSG:4326")
        if biosphere_frames
        else None
    )
    reference_all = (
        gpd.GeoDataFrame(pd.concat(reference_frames, ignore_index=True), geometry="geometry", crs="EPSG:4326")
        if reference_frames
        else gpd.GeoDataFrame(columns=REFERENCE_COLUMNS + ["geometry"], geometry="geometry", crs="EPSG:4326")
    )

    validate_schema(marine_all, MARINE_COLUMNS, "Marine")
    validate_schema(access_all, ACCESS_COLUMNS, "Access")
    if not socio_all.empty:
        validate_schema(socio_all, SOCIO_COLUMNS, "Socioeconomic")

    for idx, area in areas.iterrows():
        name = area["aoi_name"]
        area_poly = gpd.GeoDataFrame([area], geometry="geometry", crs=areas.crs)
        buffer_poly = gpd.GeoDataFrame([area_buffers.iloc[idx]], geometry="geometry", crs=area_buffers.crs)

        marine_clip = _clip_polygons(marine_all, area_poly) if not marine_all.empty else marine_all
        access_clip = _clip_points(access_all, area_poly) if not access_all.empty else access_all
        socio_clip = _clip_polygons(socio_all, buffer_poly) if not socio_all.empty else socio_all
        biosphere_clip = (
            _clip_polygons(biosphere_all, area_poly)
            if biosphere_all is not None and not biosphere_all.empty
            else gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
        )
        reference_clip = _clip_polygons(reference_all, area_poly) if not reference_all.empty else reference_all

        safe_to_file(marine_clip, paths.outputs_geojson / f"{name}_marine_zones.geojson")
        safe_to_file(access_clip, paths.outputs_geojson / f"{name}_access_points.geojson")
        safe_to_file(socio_clip, paths.outputs_geojson / f"{name}_socioeconomic.geojson")
        if biosphere_all is not None:
            safe_to_file(biosphere_clip, paths.outputs_geojson / f"{name}_biosphere_overlay.geojson")
        safe_to_file(reference_clip, paths.outputs_geojson / f"{name}_sampaz_reference.geojson")

    confidence, socio_note = summarize_socio_confidence(socio_all)
    summary = [
        "# Western Cape Marine Access Summary",
        "",
        "## Data Sources Used",
        *[f"- `{s.name}` ({s.kind}) - {s.source or 'unknown source'}" for s in sources],
        "",
        "## Source Quality Notes",
        "- Census 2022 labour module has documented quality caveats; unemployment is handled as configurable and nullable.",
        "- This project does not infer unemployment over marine polygons.",
        "",
        "## Per-AOI Marine Classification Counts",
    ]
    for area_name in areas["aoi_name"]:
        marine_path = paths.outputs_geojson / f"{area_name}_marine_zones.geojson"
        gdf = gpd.read_file(marine_path) if marine_path.exists() else gpd.GeoDataFrame()
        counts = gdf["access_class"].value_counts(dropna=False).to_dict() if not gdf.empty else {}
        summary.append(f"- `{area_name}`: {counts}")
    summary.extend(
        [
            "",
            "## Access Points Found",
            f"- Total access points normalized: {len(access_all)}",
            "",
            "## Socio-economic Metric",
            f"- Confidence: `{confidence}`",
            f"- Notes: {socio_note}",
            "",
            "## TODO Manual Verification",
            "- Validate ArcGIS source URLs and field mappings against current DFFE/WCGIS services.",
            "- Replace AOI bounding boxes with coastline-following polygons.",
            "- Review unknown zone classifications (`unknown_verify`) manually.",
        ]
    )
    paths.outputs_reports.mkdir(parents=True, exist_ok=True)
    (paths.outputs_reports / "summary.md").write_text("\n".join(summary), encoding="utf-8")
    _write_column_mapping_report(col_report, paths.outputs_reports / "column_mapping_report.json")
    write_restricted_areas_audit(paths, areas_config, marine_all, biosphere_all)
    print("[ok] Normalization complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Normalize marine/access/socioeconomic layers.")
    parser.add_argument("--config", default="config/sources.yaml", help="Path to source config.")
    parser.add_argument("--areas", default="config/areas.yaml", help="Path to AOI config.")
    args = parser.parse_args()
    run_normalization(sources_config=args.config, areas_config=args.areas)


if __name__ == "__main__":
    main()
