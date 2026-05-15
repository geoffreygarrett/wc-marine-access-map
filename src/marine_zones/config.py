from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Paths:
    project_root: Path = PROJECT_ROOT
    data_raw: Path = PROJECT_ROOT / "data" / "raw"
    data_interim: Path = PROJECT_ROOT / "data" / "interim"
    data_processed: Path = PROJECT_ROOT / "data" / "processed"
    outputs_geojson: Path = PROJECT_ROOT / "outputs" / "geojson"
    outputs_maps: Path = PROJECT_ROOT / "outputs" / "maps"
    outputs_reports: Path = PROJECT_ROOT / "outputs" / "reports"


def resolve_path(path_str: str | None) -> Path | None:
    if not path_str:
        return None
    path = Path(path_str)
    return path if path.is_absolute() else PROJECT_ROOT / path


def load_yaml(path: str | Path) -> dict[str, Any]:
    file_path = resolve_path(str(path))
    if file_path is None or not file_path.exists():
        raise FileNotFoundError(f"YAML config not found: {path}")
    with file_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
