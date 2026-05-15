from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import geopandas as gpd
import pandas as pd
import requests

from marine_zones.config import Paths, load_yaml, resolve_path
from marine_zones.utils import ensure_parent


@dataclass
class SourceDefinition:
    name: str
    kind: str
    source_type: str
    enabled: bool = True
    path: str | None = None
    url: str | None = None
    source: str | None = None
    source_date: str | None = None
    dataset_name: str | None = None
    notes: str | None = None
    field_hints: dict[str, list[str]] = field(default_factory=dict)
    join_key_table: str | None = None
    metric_candidates: list[str] = field(default_factory=list)
    metric_unit: str | None = None
    source_year: str | None = None
    confidence_default: str | None = None


def load_sources(config_path: str | Path) -> list[SourceDefinition]:
    config = load_yaml(config_path)
    rows = config.get("sources", [])
    return [SourceDefinition(**row) for row in rows]


def build_arcgis_query_url(
    base_url: str,
    offset: int = 0,
    limit: int = 2000,
    where: str = "1=1",
    out_fields: str = "*",
) -> str:
    query_url = base_url.rstrip("/")
    if not query_url.endswith("/query"):
        query_url = f"{query_url}/query"

    params = {
        "where": where,
        "outFields": out_fields,
        "f": "geojson",
        "resultOffset": offset,
        "resultRecordCount": limit,
        "outSR": 4326,
    }
    return f"{query_url}?{urlencode(params)}"


def _feature_count(payload: dict[str, Any]) -> int:
    features = payload.get("features", [])
    return len(features) if isinstance(features, list) else 0


def _is_transfer_limited(payload: dict[str, Any]) -> bool:
    if bool(payload.get("exceededTransferLimit")):
        return True
    properties = payload.get("properties", {})
    return bool(isinstance(properties, dict) and properties.get("exceededTransferLimit"))


def fetch_arcgis_geojson(source: SourceDefinition, output_path: Path, page_size: int = 2000) -> Path:
    if not source.url:
        raise ValueError(f"Source '{source.name}' is missing URL.")

    ensure_parent(output_path)
    session = requests.Session()

    frames: list[gpd.GeoDataFrame] = []
    offset = 0

    while True:
        url = build_arcgis_query_url(source.url, offset=offset, limit=page_size)
        response = session.get(url, timeout=90)
        response.raise_for_status()
        payload = response.json()

        if payload.get("error"):
            raise RuntimeError(f"ArcGIS error for '{source.name}': {payload['error']}")

        features = payload.get("features", [])
        if not isinstance(features, list):
            raise RuntimeError(f"Unexpected ArcGIS payload for '{source.name}'.")
        if not features:
            break
        page_gdf = gpd.read_file(url)
        if not page_gdf.empty:
            frames.append(page_gdf)

        if not _is_transfer_limited(payload):
            break
        offset += len(features)

    if frames:
        gdf = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), geometry="geometry", crs=frames[0].crs)
    else:
        gdf = gpd.GeoDataFrame(geometry=[], crs="EPSG:4326")
    gdf.to_file(output_path, driver="GeoJSON")
    return output_path


def ingest_local_vector(source: SourceDefinition, output_path: Path) -> Path:
    if not source.path:
        raise ValueError(f"Source '{source.name}' is missing local path.")
    input_path = resolve_path(source.path)
    if input_path is None or not input_path.exists():
        raise FileNotFoundError(f"Local vector source missing: {source.path}")
    ensure_parent(output_path)
    gdf = gpd.read_file(input_path)
    gdf.to_file(output_path, driver="GeoJSON")
    return output_path


def ingest_local_table(source: SourceDefinition, output_path: Path) -> Path:
    if not source.path:
        raise ValueError(f"Source '{source.name}' is missing table path.")
    input_path = resolve_path(source.path)
    if input_path is None or not input_path.exists():
        raise FileNotFoundError(f"Local table source missing: {source.path}")
    ensure_parent(output_path)
    suffix = input_path.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(input_path)
    elif suffix in {".xls", ".xlsx"}:
        df = pd.read_excel(input_path)
    else:
        raise ValueError(f"Unsupported local table format: {suffix}")
    df.to_csv(output_path, index=False)
    return output_path


def output_path_for_source(source: SourceDefinition, paths: Paths | None = None) -> Path:
    base = (paths or Paths()).data_raw
    if source.source_type == "local_table":
        return base / f"{source.name}.csv"
    return base / f"{source.name}.geojson"
