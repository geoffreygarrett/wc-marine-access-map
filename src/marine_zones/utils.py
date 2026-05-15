from __future__ import annotations

from pathlib import Path

import geopandas as gpd

WGS84 = "EPSG:4326"
PROJECTED_CRS = "EPSG:32734"  # UTM 34S, suitable for Western Cape buffering/distances.


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def ensure_wgs84(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    if gdf.crs is None:
        raise ValueError("Input GeoDataFrame has no CRS; cannot export safe GeoJSON.")
    if gdf.crs.to_string() == WGS84:
        return gdf
    return gdf.to_crs(WGS84)


def to_projected(gdf: gpd.GeoDataFrame, projected_crs: str = PROJECTED_CRS) -> gpd.GeoDataFrame:
    if gdf.crs is None:
        raise ValueError("Input GeoDataFrame has no CRS; cannot project for buffering.")
    if gdf.crs.to_string() == projected_crs:
        return gdf
    return gdf.to_crs(projected_crs)


def safe_to_file(gdf: gpd.GeoDataFrame, path: Path) -> None:
    ensure_parent(path)
    gdf = ensure_wgs84(gdf)
    gdf.to_file(path, driver="GeoJSON")
