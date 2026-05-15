from __future__ import annotations

import geopandas as gpd
import pandas as pd

from marine_zones.classify import classify_access_class

SOCIO_COLUMNS = [
    "geo_code",
    "geo_name",
    "geo_level",
    "metric_name",
    "metric_value",
    "metric_unit",
    "source",
    "source_year",
    "confidence",
    "notes",
]


def choose_metric_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for col in candidates:
        if col in df.columns:
            return col
    return None


def build_socioeconomic_gdf(
    geometry_gdf: gpd.GeoDataFrame,
    table_df: pd.DataFrame,
    join_key_geo: str,
    join_key_table: str,
    metric_candidates: list[str],
    metric_unit: str,
    source: str,
    source_year: str | None,
    confidence_default: str = "low",
) -> gpd.GeoDataFrame:
    if join_key_geo not in geometry_gdf.columns:
        raise KeyError(f"Geometry join key not found: {join_key_geo}")
    if join_key_table not in table_df.columns:
        raise KeyError(f"Table join key not found: {join_key_table}")

    metric_col = choose_metric_column(table_df, metric_candidates)
    merged = geometry_gdf.merge(
        table_df,
        how="left",
        left_on=join_key_geo,
        right_on=join_key_table,
        suffixes=("", "_tab"),
    )

    if metric_col is None:
        metric_name = metric_candidates[0] if metric_candidates else "unemployment_rate"
        merged["metric_value"] = None
        missing_note = (
            "Requested unemployment/proxy metric unavailable in supplied table; "
            "value left null for verification."
        )
    else:
        metric_name = metric_col
        merged["metric_value"] = pd.to_numeric(merged[metric_col], errors="coerce")
        missing_note = "Metric available from provided table."

    geo_name_col = next((c for c in ["WARD_NAME", "ward_name", "NAME", "municipality"] if c in merged), None)
    geo_level = "ward" if "ward" in join_key_geo.lower() else "municipality"

    normalized = gpd.GeoDataFrame(
        {
            "geo_code": merged[join_key_geo].astype(str),
            "geo_name": merged[geo_name_col].astype(str) if geo_name_col else merged[join_key_geo].astype(str),
            "geo_level": geo_level,
            "metric_name": metric_name,
            "metric_value": merged["metric_value"],
            "metric_unit": metric_unit,
            "source": source,
            "source_year": source_year,
            "confidence": confidence_default,
            "notes": merged["metric_value"].apply(
                lambda v: missing_note
                if pd.notna(v)
                else (
                    "No unemployment value available at this geography; "
                    "fallback metric required or leave null."
                )
            ),
            "geometry": merged.geometry,
        },
        geometry="geometry",
        crs=geometry_gdf.crs,
    )
    return normalized


def blank_socioeconomic_from_geometry(
    geometry_gdf: gpd.GeoDataFrame,
    geo_code_col: str,
    geo_name_col: str | None = None,
    geo_level: str = "unknown",
    metric_name: str = "unemployment_rate",
    source: str = "unknown",
    source_year: str | None = None,
) -> gpd.GeoDataFrame:
    if geo_code_col not in geometry_gdf.columns:
        raise KeyError(f"Missing geo code column: {geo_code_col}")
    if geo_name_col and geo_name_col not in geometry_gdf.columns:
        raise KeyError(f"Missing geo name column: {geo_name_col}")
    geo_name_series = (
        geometry_gdf[geo_name_col].astype(str) if geo_name_col else geometry_gdf[geo_code_col].astype(str)
    )
    return gpd.GeoDataFrame(
        {
            "geo_code": geometry_gdf[geo_code_col].astype(str),
            "geo_name": geo_name_series,
            "geo_level": geo_level,
            "metric_name": metric_name,
            "metric_value": None,
            "metric_unit": "percent",
            "source": source,
            "source_year": source_year,
            "confidence": "low",
            "notes": (
                "Ward-level unemployment unavailable in this configured source; "
                "Census 2022 labour module quality caveat applies."
            ),
            "geometry": geometry_gdf.geometry,
        },
        geometry="geometry",
        crs=geometry_gdf.crs,
    )


def infer_geo_columns(gdf: gpd.GeoDataFrame) -> tuple[str, str | None]:
    code = next((c for c in ["WARD_ID", "ward_id", "WARDCODE", "geo_code", "MUNICODE"] if c in gdf.columns), None)
    name = next((c for c in ["WARD_NAME", "ward_name", "NAME", "MUNNAME", "geo_name"] if c in gdf.columns), None)
    if not code:
        raise KeyError("Could not infer a geo code column from geometry file.")
    return code, name


def summarize_socio_confidence(gdf: gpd.GeoDataFrame) -> tuple[str, str]:
    if gdf.empty:
        return ("unknown", "No socio-economic geometry/metric records selected.")
    non_null = gdf["metric_value"].notna().sum()
    if non_null == 0:
        return ("low", "No numeric unemployment/proxy values available; null fallback output.")
    _, confidence, notes = classify_access_class("controlled permit")
    return (confidence, f"Metric available for {non_null}/{len(gdf)} polygons. {notes}")
