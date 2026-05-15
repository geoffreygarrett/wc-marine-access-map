from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from marine_zones.config import load_yaml
from marine_zones.utils import WGS84, to_projected

AOI_DISPLAY_NAMES: dict[str, str] = {
    "false_bay": "False Bay",
    "pringle_to_hawston": "Pringle Bay to Hawston",
    "hawston_to_quoin_point": "Hawston to Quoin Point",
}

AOI_PLACE_LABELS: dict[str, list[tuple[str, float, float]]] = {
    "false_bay": [
        ("Simon's Town", 18.432, -34.192),
        ("Muizenberg", 18.470, -34.108),
        ("Gordon's Bay", 18.833, -34.161),
    ],
    "pringle_to_hawston": [
        ("Pringle Bay", 18.827, -34.345),
        ("Betty's Bay", 18.887, -34.365),
        ("Stony Point", 19.272, -34.374),
        ("Kleinmond", 19.028, -34.340),
        ("Hermanus", 19.234, -34.419),
        ("Hawston", 19.110, -34.410),
    ],
    "hawston_to_quoin_point": [
        ("Hawston", 19.110, -34.410),
        ("Hermanus", 19.234, -34.419),
        ("Gansbaai", 19.350, -34.580),
        ("Quoin Point", 19.870, -34.770),
        ("Struisbaai", 20.050, -34.805),
    ],
}


def aoi_display_name(slug: str) -> str:
    return AOI_DISPLAY_NAMES.get(slug, slug.replace("_", " ").title())


def load_areas(areas_path: str | Path) -> gpd.GeoDataFrame:
    config = load_yaml(areas_path)
    crs = config.get("crs", WGS84)
    areas = config.get("areas", {})
    if not areas:
        raise ValueError("No areas found in areas config.")

    rows: list[dict] = []
    for name, spec in areas.items():
        bbox = spec.get("bbox")
        if not bbox or len(bbox) != 4:
            raise ValueError(f"AOI '{name}' is missing bbox[minx,miny,maxx,maxy].")
        rows.append(
            {
                "aoi_name": name,
                "display_name": spec.get("display_name") or aoi_display_name(name),
                "description": spec.get("description"),
                "plot_extent": spec.get("plot_extent"),
                "geometry": box(*bbox),
            }
        )

    gdf = gpd.GeoDataFrame(pd.DataFrame(rows), geometry="geometry", crs=crs)
    return gdf.to_crs(WGS84)


def adjacent_buffer(aoi_gdf: gpd.GeoDataFrame, distance_m: float = 10000) -> gpd.GeoDataFrame:
    projected = to_projected(aoi_gdf)
    projected = projected.copy()
    projected["geometry"] = projected.buffer(distance_m)
    return projected.to_crs(WGS84)
