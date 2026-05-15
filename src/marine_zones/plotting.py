from __future__ import annotations

import argparse
import csv
from pathlib import Path

import geopandas as gpd
import matplotlib as mpl
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Patch
from pyproj import Transformer
from shapely.geometry import LineString, Point

from marine_zones.aoi import AOI_PLACE_LABELS, aoi_display_name, load_areas
from marine_zones.config import Paths, load_yaml
from marine_zones.marine_display import ACCESS_CLASS_ORDER, legend_entries_from_marine
from marine_zones.place_labels import choose_label_placement
from marine_zones.render_semantics import (
    LEGEND_GROUP_BIOSPHERE,
    LEGEND_GROUP_MARINE,
    LEGEND_GROUP_POINTS,
    LEGEND_GROUP_REFERENCE,
    MARINE_ACCESS_LEGEND_LABELS,
    STYLE_KOGELBERG_BUFFER,
    STYLE_KOGELBERG_CORE,
    STYLE_LEGAL_CLOSURE,
    STYLE_MPA_BOUNDARY,
    prepare_aoi_plot_layers,
)
from marine_zones.utils import WGS84

mpl.rcParams["svg.fonttype"] = "none"
mpl.rcParams["pdf.fonttype"] = 42
mpl.rcParams["ps.fonttype"] = 42
mpl.rcParams["font.family"] = "DejaVu Sans"

try:
    import contextily as ctx
except Exception:  # pragma: no cover
    ctx = None

WEB_MERCATOR = "EPSG:3857"
EXPORT_DPI = 600

MARINE_COLORS = {
    "restricted_no_take": "#D55E00",
    "controlled_permit_required": "#009E73",
    "seasonal_restriction": "#CC79A7",
    "unrestricted_or_outside_mpa": "#0072B2",
    "unknown_verify": "#999999",
}
MARINE_HATCHES = {
    "restricted_no_take": "////",
    "controlled_permit_required": "\\\\\\\\",
    "seasonal_restriction": "xx",
    "unrestricted_or_outside_mpa": "..",
    "unknown_verify": "",
}
LEGEND_LABELS = {
    "restricted_no_take": "Restricted / no-take",
    "controlled_permit_required": "Controlled / permit",
    "seasonal_restriction": "Seasonal restriction",
    "unrestricted_or_outside_mpa": "Outside MPA / verify",
    "unknown_verify": "Unknown / verify",
}

FOOTER_LINE_1 = (
    "Sources: DFFE SAMPAZ; Western Cape GIS; SANBI BGIS/CapeNature where configured; "
    "Stats SA/MDB where configured; public enforcement reports where configured. Not legal fishing advice."
)
FOOTER_LINE_2 = (
    "Fishing legality depends on current gazettes, permits, species, seasons, bag limits, gear restrictions, "
    "and local notices. Incident data reflects detected public incidents only."
)

REPORT_TITLE_AX = [0.045, 0.895, 0.91, 0.070]
REPORT_MAP_AX = [0.045, 0.125, 0.91, 0.745]
REPORT_FOOTER_AX = [0.045, 0.040, 0.91, 0.065]
MAP_ONLY_AX = [0.015, 0.015, 0.970, 0.970]
OVERVIEW_TITLE_AX = [0.045, 0.910, 0.91, 0.055]
OVERVIEW_MAP_AX = [0.030, 0.115, 0.940, 0.775]
OVERVIEW_FOOTER_AX = [0.045, 0.035, 0.91, 0.060]
OVERVIEW_MAP_ONLY_AX = [0.010, 0.010, 0.980, 0.980]

# Top-center legend keeps the map clear of corner graticule labels.
LEGEND_LOCS: dict[str, str] = {
    "false_bay": "upper center",
    "pringle_to_hawston": "upper center",
    "hawston_to_quoin_point": "center right",
}
DEFAULT_LEGEND_LOC = "upper center"

MPA_BOUNDARY_COLOR = "#2C5A85"
LEGAL_CLOSURE_COLOR = "#222222"
AOI_BOUNDARY_COLOR = "#2C3E50"

REFERENCE_LINE_STYLES = {
    STYLE_MPA_BOUNDARY: {"color": MPA_BOUNDARY_COLOR, "linestyle": (0, (6, 4)), "linewidth": 1.15},
    STYLE_LEGAL_CLOSURE: {"color": LEGAL_CLOSURE_COLOR, "linestyle": (0, (6, 2, 1, 2)), "linewidth": 1.2},
}

BIOSPHERE_STYLES = {
    STYLE_KOGELBERG_CORE: {
        "facecolor": "#A8D5BA",
        "edgecolor": "#1F5A42",
        "alpha": 0.14,
        "linewidth": 1.35,
        "linestyle": "-",
        "hatch": "",
    },
    STYLE_KOGELBERG_BUFFER: {
        "facecolor": "#C8E6D0",
        "edgecolor": "#1F5A42",
        "alpha": 0.10,
        "linewidth": 1.15,
        "linestyle": (0, (4, 3)),
        "hatch": "",
    },
}

OVERVIEW_AOI_STYLE = {
    "false_bay": {"edgecolor": "#2E6F57", "facecolor": "#A8D5BA", "hatch": "///"},
    "pringle_to_hawston": {"edgecolor": "#2C5A85", "facecolor": "#8FB6D9", "hatch": "\\\\\\\\"},
    "hawston_to_quoin_point": {"edgecolor": "#8A5A12", "facecolor": "#E3C07A", "hatch": "xx"},
}

OVERVIEW_CALLOUTS = {
    "false_bay": {"number": "1", "label": "False Bay", "badge_lon": 18.56, "badge_lat": -34.30, "target_lon": 18.60, "target_lat": -34.20},
    "pringle_to_hawston": {
        "number": "2",
        "label": "Pringle Bay to Hawston",
        "badge_lon": 19.02,
        "badge_lat": -34.25,
        "target_lon": 19.05,
        "target_lat": -34.36,
    },
    "hawston_to_quoin_point": {
        "number": "3",
        "label": "Hawston to Quoin Point",
        "badge_lon": 19.78,
        "badge_lat": -34.66,
        "target_lon": 19.72,
        "target_lat": -34.72,
    },
}

OVERVIEW_TOWN_LABELS = [
    ("Cape Town", 18.424, -33.924, "town"),
    ("Somerset West", 18.84, -34.08, "town"),
    ("False Bay", 18.63, -34.25, "water"),
    ("Pringle Bay", 18.83, -34.35, "town"),
    ("Betty's Bay", 18.91, -34.36, "town"),
    ("Kleinmond", 19.04, -34.34, "town"),
    ("Hermanus", 19.23, -34.42, "town"),
    ("Gansbaai", 19.35, -34.58, "town"),
    ("Bredasdorp", 20.04, -34.53, "town"),
    ("Struisbaai", 20.05, -34.80, "town"),
    ("Quoin Point", 19.657, -34.778, "landmark"),
]
OVERVIEW_PRIORITY_LABELS = {"False Bay", "Hermanus", "Gansbaai", "Struisbaai"}


def _read_geojson(path: Path) -> gpd.GeoDataFrame:
    if not path.exists():
        return gpd.GeoDataFrame(geometry=[], crs=WGS84)
    return gpd.read_file(path)


def _read_poaching_incidents(paths: Paths) -> gpd.GeoDataFrame:
    candidates = [
        paths.data_raw / "marine_poaching_incidents.geojson",
        paths.data_raw / "source_drop" / "marine_poaching_incidents.geojson",
        paths.data_raw / "marine_poaching_incidents.csv",
        paths.data_raw / "source_drop" / "marine_poaching_incidents.csv",
    ]
    for path in candidates:
        if not path.exists():
            continue
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
            lat_col = next((c for c in df.columns if c.lower() in {"lat", "latitude", "y"}), None)
            lon_col = next((c for c in df.columns if c.lower() in {"lon", "longitude", "x"}), None)
            if not lat_col or not lon_col:
                continue
            geometry = [Point(xy) for xy in zip(df[lon_col], df[lat_col])]
            return gpd.GeoDataFrame(df, geometry=geometry, crs=WGS84)
        gdf = gpd.read_file(path)
        if not gdf.empty:
            return gdf
    return gpd.GeoDataFrame(geometry=[], crs=WGS84)


def _load_place_labels(paths: Paths) -> dict[str, list[dict]]:
    csv_path = paths.project_root / "data" / "manual" / "place_labels.csv"
    if not csv_path.exists():
        fallback: dict[str, list[dict]] = {}
        for aoi, labels in AOI_PLACE_LABELS.items():
            fallback[aoi] = []
            for name, lon, lat in labels:
                fallback[aoi].append(
                    {
                        "name": name,
                        "lon": lon,
                        "lat": lat,
                        "priority": "1",
                        "dx": "4",
                        "dy": "4",
                        "align": "left",
                    }
                )
        return fallback
    out: dict[str, list[dict]] = {}
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            out.setdefault(row["aoi"], []).append(row)
    return out


def _get_basemap_source(basemap: str):
    if ctx is None:
        return None
    if basemap == "carto-positron-nolabels":
        try:
            return ctx.providers.CartoDB.PositronNoLabels
        except Exception:
            return "https://{s}.basemaps.cartocdn.com/light_nolabels/{z}/{x}/{y}{r}.png"
    if basemap == "carto-positron":
        return ctx.providers.CartoDB.Positron
    return basemap


def _add_basemap(ax: plt.Axes, use_basemap: bool, basemap: str) -> tuple[str, bool]:
    if not use_basemap:
        return ("disabled", False)
    if ctx is None:
        return ("contextily-unavailable", basemap == "carto-positron-nolabels")
    source = _get_basemap_source(basemap)
    try:
        ctx.add_basemap(ax, source=source, attribution_size=4.2, zorder=0)
        return (basemap, False)
    except Exception:
        if basemap == "carto-positron-nolabels":
            fallback_name = "carto-positron"
            fallback_source = _get_basemap_source(fallback_name)
            ctx.add_basemap(ax, source=fallback_source, attribution_size=4.2, zorder=0)
            return (fallback_name, True)
        raise


def compute_map_extent(
    layers: list[gpd.GeoDataFrame],
    fallback: gpd.GeoDataFrame,
    pad_ratio: float = 0.06,
    target_aspect: float | None = None,
) -> tuple[float, float, float, float]:
    frames = [g for g in layers if g is not None and not g.empty]
    if frames:
        merged = pd.concat(frames, ignore_index=True)
        bounds = gpd.GeoDataFrame(merged, geometry="geometry", crs=frames[0].crs).to_crs(WEB_MERCATOR)
    else:
        bounds = fallback.to_crs(WEB_MERCATOR)
    minx, miny, maxx, maxy = bounds.total_bounds
    if not np.isfinite([minx, miny, maxx, maxy]).all():
        minx, miny, maxx, maxy = fallback.to_crs(WEB_MERCATOR).total_bounds
    dx = (maxx - minx) * pad_ratio
    dy = (maxy - miny) * pad_ratio
    minx, miny, maxx, maxy = minx - dx, miny - dy, maxx + dx, maxy + dy
    if target_aspect:
        width = maxx - minx
        height = maxy - miny
        current = width / height if height > 0 else target_aspect
        if current < target_aspect:
            extra = (target_aspect * height - width) / 2
            minx -= extra
            maxx += extra
        elif current > target_aspect:
            extra = (width / target_aspect - height) / 2
            miny -= extra
            maxy += extra
    return (minx, miny, maxx, maxy)


def legend_classes_present(marine: gpd.GeoDataFrame, show_all: bool) -> list[str]:
    if show_all:
        return list(MARINE_COLORS.keys())
    if marine.empty or "access_class" not in marine.columns:
        return []
    present = marine["access_class"].dropna().unique().tolist()
    return [cls for cls in MARINE_COLORS if cls in present]


def _legend_group_header(label: str) -> Line2D:
    return Line2D([], [], linestyle="None", marker="None", alpha=0.0, label=label)


def build_aoi_legend_handles(
    marine: gpd.GeoDataFrame,
    biosphere: gpd.GeoDataFrame,
    reference: gpd.GeoDataFrame,
    *,
    classes: list[str],
    show_all_legend_classes: bool,
    include_access: bool,
    include_poaching: bool,
    include_aoi_boundary: bool,
) -> list:
    """Grouped AOI legend: marine access, biosphere context, reference overlays, points."""
    handles: list = []

    marine_entries: list[tuple[str, str]] = []
    if not marine.empty and "legend_label" in marine.columns and "legend_note" in marine.columns:
        for entry in legend_entries_from_marine(marine, show_all=show_all_legend_classes):
            marine_entries.append((entry["access_class"], entry["legend_label"]))
    elif not marine.empty and "legend_label" in marine.columns:
        seen_labels: set[str] = set()
        for label in marine["legend_label"].dropna().unique():
            if label in seen_labels:
                continue
            seen_labels.add(label)
            subset = marine[marine["legend_label"] == label]
            cls = str(subset["access_class"].iloc[0]) if "access_class" in subset.columns else "unknown_verify"
            marine_entries.append((cls, str(label)))
    else:
        for cls in classes:
            marine_entries.append((cls, MARINE_ACCESS_LEGEND_LABELS.get(cls, LEGEND_LABELS.get(cls, cls))))

    if marine_entries:
        handles.append(_legend_group_header(LEGEND_GROUP_MARINE))
        seen: set[str] = set()
        for cls, label in marine_entries:
            if label in seen:
                continue
            seen.add(label)
            handles.append(
                Patch(
                    facecolor=MARINE_COLORS.get(cls, MARINE_COLORS["unknown_verify"]),
                    edgecolor="#3A3A3A",
                    hatch=MARINE_HATCHES.get(cls, ""),
                    label=label,
                    alpha=0.85,
                )
            )

    bio_styles: list[tuple[str, str]] = []
    if not biosphere.empty and "style_key" in biosphere.columns:
        for style_key in (STYLE_KOGELBERG_CORE, STYLE_KOGELBERG_BUFFER):
            part = biosphere[biosphere["style_key"] == style_key]
            if part.empty:
                continue
            bio_styles.append((style_key, str(part["legend_label"].iloc[0])))
    if bio_styles:
        handles.append(_legend_group_header(LEGEND_GROUP_BIOSPHERE))
        for style_key, label in bio_styles:
            style = BIOSPHERE_STYLES[style_key]
            handles.append(
                Patch(
                    facecolor=style["facecolor"],
                    edgecolor=style["edgecolor"],
                    linestyle=style["linestyle"],
                    linewidth=style["linewidth"],
                    hatch=style.get("hatch", ""),
                    label=label,
                    alpha=0.85,
                )
            )

    ref_entries: list[tuple[str, str]] = []
    if not reference.empty and "style_key" in reference.columns:
        for style_key in (STYLE_MPA_BOUNDARY, STYLE_LEGAL_CLOSURE):
            part = reference[reference["style_key"] == style_key]
            if part.empty:
                continue
            ref_entries.append((style_key, str(part["legend_label"].iloc[0])))
    if ref_entries:
        handles.append(_legend_group_header(LEGEND_GROUP_REFERENCE))
        for style_key, label in ref_entries:
            line_style = REFERENCE_LINE_STYLES[style_key]
            handles.append(
                Line2D(
                    [0],
                    [0],
                    color=line_style["color"],
                    linestyle=line_style["linestyle"],
                    linewidth=line_style["linewidth"],
                    label=label,
                )
            )

    if include_access or include_poaching or include_aoi_boundary:
        handles.append(_legend_group_header(LEGEND_GROUP_POINTS))
    if include_aoi_boundary:
        handles.append(
            Line2D(
                [0],
                [0],
                color=AOI_BOUNDARY_COLOR,
                linestyle="-",
                linewidth=1.2,
                label="AOI extent (study area box)",
            )
        )
    if include_access:
        handles.append(
            Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                markerfacecolor="#111111",
                markeredgecolor="white",
                markeredgewidth=0.35,
                markersize=5.0,
                label="Access point",
                linestyle="None",
            )
        )
    if include_poaching:
        handles.append(
            Line2D(
                [0],
                [0],
                marker="X",
                color="#d35400",
                markerfacecolor="#d35400",
                markeredgecolor="white",
                markeredgewidth=0.35,
                markersize=5.0,
                label="Incident",
                linestyle="None",
            )
        )
    return handles


def build_legend_handles(
    classes: list[str],
    include_access: bool = False,
    include_poaching: bool = False,
    marine: gpd.GeoDataFrame | None = None,
    *,
    include_aoi_boundary: bool = False,
    include_sampaz_reference: bool = False,
    include_court_ordered_closure: bool = False,
) -> list:
    """Legacy flat legend builder (tests/backward compatibility)."""
    handles: list = []
    if marine is not None and not marine.empty and "legend_label" in marine.columns:
        for entry in legend_entries_from_marine(marine, show_all=False):
            cls = entry["access_class"]
            handles.append(
                Patch(
                    facecolor=MARINE_COLORS.get(cls, MARINE_COLORS["unknown_verify"]),
                    edgecolor="#3A3A3A",
                    hatch=MARINE_HATCHES.get(cls, ""),
                    label=entry["legend_label"],
                    alpha=0.85,
                )
            )
    else:
        for cls in classes:
            handles.append(
                Patch(
                    facecolor=MARINE_COLORS[cls],
                    edgecolor="#3A3A3A",
                    hatch=MARINE_HATCHES.get(cls, ""),
                    label=LEGEND_LABELS[cls],
                    alpha=0.85,
                )
            )
    if include_sampaz_reference:
        line_style = REFERENCE_LINE_STYLES[STYLE_MPA_BOUNDARY]
        handles.append(
            Line2D(
                [0],
                [0],
                color=line_style["color"],
                linestyle=line_style["linestyle"],
                linewidth=line_style["linewidth"],
                label="Betty's Bay MPA boundary (SAMPAZ)",
            )
        )
    if include_court_ordered_closure:
        line_style = REFERENCE_LINE_STYLES[STYLE_LEGAL_CLOSURE]
        handles.append(
            Line2D(
                [0],
                [0],
                color=line_style["color"],
                linestyle=line_style["linestyle"],
                linewidth=line_style["linewidth"],
                label="Legal closure reference (digitized)",
            )
        )
    if include_aoi_boundary:
        handles.append(
            Line2D(
                [0],
                [0],
                color=AOI_BOUNDARY_COLOR,
                linestyle="-",
                linewidth=1.2,
                label="AOI extent (study area box)",
            )
        )
    if include_access:
        handles.append(
            Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                markerfacecolor="#111111",
                markeredgecolor="white",
                markeredgewidth=0.35,
                markersize=5.0,
                label="Access point",
                linestyle="None",
            )
        )
    if include_poaching:
        handles.append(
            Line2D(
                [0],
                [0],
                marker="X",
                color="#d35400",
                markerfacecolor="#d35400",
                markeredgecolor="white",
                markeredgewidth=0.35,
                markersize=5.0,
                label="Incident",
                linestyle="None",
            )
        )
    return handles


def format_lon(value: float) -> str:
    return f"{abs(value):.2f}°{'E' if value >= 0 else 'W'}"


def format_lat(value: float) -> str:
    return f"{abs(value):.2f}°{'N' if value >= 0 else 'S'}"


def choose_graticule_spacing(span_degrees: float) -> float:
    if span_degrees <= 0.35:
        return 0.05
    if span_degrees <= 0.8:
        return 0.10
    if span_degrees <= 1.5:
        return 0.20
    return 0.50


def _graticule_values(min_v: float, max_v: float, spacing: float) -> list[float]:
    start = np.floor(min_v / spacing) * spacing
    end = np.ceil(max_v / spacing) * spacing
    values = np.arange(start, end + spacing * 0.5, spacing).tolist()
    values = [v for v in values if min_v - 1e-9 <= v <= max_v + 1e-9]
    if len(values) <= 6:
        return values
    step = int(np.ceil(len(values) / 6))
    return values[::step][:6]


def add_graticule(
    ax: plt.Axes,
    extent_3857: tuple[float, float, float, float],
    lon_spacing_override: float | None = None,
    lat_spacing_override: float | None = None,
    line_color: str = "#5F6B70",
    line_width: float = 0.28,
    line_alpha: float = 0.22,
    label_color: str = "#4F5B60",
    label_size: float = 6.2,
    label_bottom_frac: float = 0.045,
) -> None:
    minx, miny, maxx, maxy = extent_3857
    to_geo = Transformer.from_crs(WEB_MERCATOR, WGS84, always_xy=True)
    to_web = Transformer.from_crs(WGS84, WEB_MERCATOR, always_xy=True)
    lon1, lat1 = to_geo.transform(minx, miny)
    lon2, lat2 = to_geo.transform(maxx, maxy)
    lon_min, lon_max = min(lon1, lon2), max(lon1, lon2)
    lat_min, lat_max = min(lat1, lat2), max(lat1, lat2)
    lon_spacing = lon_spacing_override or choose_graticule_spacing(lon_max - lon_min)
    lat_spacing = lat_spacing_override or choose_graticule_spacing(lat_max - lat_min)
    lon_decimals = 1 if lon_spacing >= 0.25 else 2
    lat_decimals = 1 if lat_spacing >= 0.25 else 2
    lon_vals = _graticule_values(lon_min, lon_max, lon_spacing)
    lat_vals = _graticule_values(lat_min, lat_max, lat_spacing)
    lon_lines = [LineString([(lon, lat_min), (lon, lat_max)]) for lon in lon_vals]
    lat_lines = [LineString([(lon_min, lat), (lon_max, lat)]) for lat in lat_vals]
    gpd.GeoSeries(lon_lines + lat_lines, crs=WGS84).to_crs(WEB_MERCATOR).plot(
        ax=ax,
        color=line_color,
        linewidth=line_width,
        alpha=line_alpha,
        zorder=5,
    )
    width = maxx - minx
    height = maxy - miny
    for lon in lon_vals:
        x, _ = to_web.transform(lon, lat_min)
        ax.text(
            x,
            miny + label_bottom_frac * height,
            f"{abs(lon):.{lon_decimals}f}°{'E' if lon >= 0 else 'W'}",
            fontsize=label_size,
            color=label_color,
            alpha=0.8,
            ha="center",
            va="bottom",
            zorder=12,
            bbox={"facecolor": "white", "alpha": 0.55, "edgecolor": "none", "pad": 0.5},
        )
    for lat in lat_vals:
        _, y = to_web.transform(lon_min, lat)
        ax.text(
            minx + 0.008 * width,
            y,
            f"{abs(lat):.{lat_decimals}f}°{'N' if lat >= 0 else 'S'}",
            fontsize=label_size,
            color=label_color,
            alpha=0.8,
            ha="left",
            va="center",
            zorder=12,
            bbox={"facecolor": "white", "alpha": 0.55, "edgecolor": "none", "pad": 0.5},
        )


def _add_scale_bar(
    ax: plt.Axes,
    extent: tuple[float, float, float, float],
    km_override: int | None = None,
    linewidth: float = 2.0,
    x_frac: float = 0.05,
    y_frac: float = 0.15,
) -> None:
    minx, miny, maxx, maxy = extent
    width = maxx - minx
    height = maxy - miny
    if km_override is not None:
        km = km_override
    else:
        km = min([2, 5, 10, 20], key=lambda x: abs(x - max(width * 0.14 / 1000, 2)))
    x0 = minx + x_frac * width
    y0 = miny + y_frac * height
    ax.plot([x0, x0 + km * 1000], [y0, y0], color="#222222", linewidth=linewidth, zorder=20)
    ax.text(x0 + km * 500, y0 + 0.01 * height, f"{km} km", fontsize=6.2, ha="center", va="bottom", color="#222222", zorder=20, bbox={"facecolor": "white", "alpha": 0.7, "edgecolor": "none", "pad": 0.4})


def north_arrow_axes_coords(legend_loc: str) -> tuple[float, float, float, float]:
    """
    Return (x, y_tail, y_head, y_label) in axes coordinates for the north arrow.
    Keeps the arrow out of the corner used by the legend.
    """
    loc = legend_loc.lower()
    if loc in {"center", "upper center", "lower center"}:
        return 0.94, 0.90, 0.94, 0.948
    if loc in {"center right", "right center"}:
        return 0.06, 0.90, 0.06, 0.948
    if loc in {"upper right", "right"}:
        return 0.94, 0.12, 0.16, 0.168
    if loc in {"lower right"}:
        return 0.94, 0.90, 0.94, 0.948
    if loc in {"lower left", "upper left", "left"}:
        return 0.94, 0.90, 0.94, 0.948
    return 0.94, 0.90, 0.94, 0.948


def _add_north_arrow(ax: plt.Axes, legend_loc: str = "upper left") -> None:
    x, y_tail, y_head, y_label = north_arrow_axes_coords(legend_loc)
    arrow = FancyArrowPatch(
        (x, y_tail),
        (x, y_head),
        transform=ax.transAxes,
        arrowstyle="-|>",
        mutation_scale=7,
        linewidth=0.85,
        color="#222222",
        zorder=25,
    )
    ax.add_patch(arrow)
    ax.text(
        x,
        y_label,
        "N",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=7.5,
        fontweight="bold",
        zorder=25,
    )


def _save_figure_all_formats(fig: plt.Figure, base_path: Path, formats: tuple[str, ...], dpi: int = EXPORT_DPI) -> None:
    base_path.parent.mkdir(parents=True, exist_ok=True)
    for fmt in formats:
        out = base_path.with_suffix(f".{fmt}")
        if fmt == "png":
            fig.savefig(out, dpi=dpi, bbox_inches="tight", pad_inches=0.03, facecolor="white")
        else:
            fig.savefig(out, bbox_inches="tight", pad_inches=0.03, facecolor="white")


def _load_plot_extent_override(area_row: pd.Series) -> tuple[float, float, float, float] | None:
    ext = area_row.get("plot_extent")
    if isinstance(ext, (list, tuple)) and len(ext) == 4:
        return float(ext[0]), float(ext[1]), float(ext[2]), float(ext[3])
    return None


def _lonlat_extent_to_web(extent_lonlat: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    p1 = gpd.GeoSeries([Point(extent_lonlat[0], extent_lonlat[1])], crs=WGS84).to_crs(WEB_MERCATOR).iloc[0]
    p2 = gpd.GeoSeries([Point(extent_lonlat[2], extent_lonlat[3])], crs=WGS84).to_crs(WEB_MERCATOR).iloc[0]
    return (min(p1.x, p2.x), min(p1.y, p2.y), max(p1.x, p2.x), max(p1.y, p2.y))


def _annotate_place_label(
    ax: plt.Axes,
    *,
    name: str,
    x: float,
    y: float,
    extent: tuple[float, float, float, float],
    prefer_ha: str = "left",
    prefer_va: str = "bottom",
    fontsize: float = 7.0,
    fontweight: str = "normal",
    halo_width: float = 1.2,
    halo_alpha: float = 0.75,
    zorder: int = 12,
) -> None:
    placement = choose_label_placement(
        x,
        y,
        name,
        extent,
        fontsize=fontsize,
        prefer_ha=prefer_ha,
        prefer_va=prefer_va,
    )
    if placement is None:
        return
    txt = ax.annotate(
        name,
        xy=(x, y),
        xytext=(placement.text_x, placement.text_y),
        textcoords=ax.transData,
        fontsize=fontsize,
        color="#33424A",
        alpha=0.85,
        ha=placement.ha,
        va=placement.va,
        fontweight=fontweight,
        clip_on=True,
        zorder=zorder,
    )
    txt.set_path_effects([pe.withStroke(linewidth=halo_width, foreground="white", alpha=halo_alpha)])


def _normalize_label_text(value: str) -> str:
    return value.replace("’", "'").strip()


def _collect_overview_labels(labels_by_aoi: dict[str, list[dict]]) -> list[tuple[str, float, float]]:
    labels: dict[str, tuple[float, float]] = {}
    for rows in labels_by_aoi.values():
        for row in rows:
            name = _normalize_label_text(str(row.get("name", "")))
            if not name:
                continue
            try:
                lon = float(row["lon"])
                lat = float(row["lat"])
            except Exception:
                continue
            labels.setdefault(name, (lon, lat))
    for name, lon, lat, _kind in OVERVIEW_TOWN_LABELS:
        labels.setdefault(name, (lon, lat))
    return [(name, coords[0], coords[1]) for name, coords in labels.items()]


def _plot_overview_place_labels(
    ax: plt.Axes,
    extent: tuple[float, float, float, float],
    labels_by_aoi: dict[str, list[dict]],
) -> None:
    for name, lon, lat in _collect_overview_labels(labels_by_aoi):
        pt = gpd.GeoSeries([Point(lon, lat)], crs=WGS84).to_crs(WEB_MERCATOR).iloc[0]
        if not (extent[0] <= pt.x <= extent[2] and extent[1] <= pt.y <= extent[3]):
            continue
        _annotate_place_label(
            ax,
            name=name,
            x=pt.x,
            y=pt.y,
            extent=extent,
            fontsize=7.1 if name in OVERVIEW_PRIORITY_LABELS else 6.7,
            fontweight="medium" if name in OVERVIEW_PRIORITY_LABELS else "normal",
            halo_width=1.25,
            halo_alpha=0.85,
            zorder=13,
        )


def _draw_overview_callout(
    ax: plt.Axes,
    number: str,
    label: str,
    color: str,
    badge_xy: tuple[float, float],
    target_xy: tuple[float, float],
) -> None:
    width = ax.get_xlim()[1] - ax.get_xlim()[0]
    badge_x, badge_y = badge_xy
    ax.plot(
        [badge_x, target_xy[0]],
        [badge_y, target_xy[1]],
        color=color,
        linewidth=0.65,
        alpha=0.75,
        zorder=14,
    )
    ax.scatter(
        [badge_x],
        [badge_y],
        s=125,
        c=[color],
        edgecolors="white",
        linewidths=0.6,
        zorder=16,
    )
    ax.text(
        badge_x,
        badge_y,
        number,
        fontsize=7.8,
        fontweight="bold",
        color="white",
        ha="center",
        va="center",
        zorder=17,
    )
    label_text = ax.text(
        badge_x + 0.010 * width,
        badge_y,
        label,
        fontsize=8.0,
        color="#222222",
        ha="left",
        va="center",
        zorder=16,
    )
    label_text.set_path_effects([pe.withStroke(linewidth=1.15, foreground="white", alpha=0.85)])


def _add_overview_index_box(ax: plt.Axes) -> None:
    x0 = 0.045
    y_title = 0.19
    line_gap = 0.035
    title = ax.text(
        x0,
        y_title,
        "Study areas",
        transform=ax.transAxes,
        fontsize=7.2,
        fontweight="bold",
        color="#202020",
        ha="left",
        va="bottom",
        zorder=23,
        bbox={
            "facecolor": "white",
            "alpha": 0.82,
            "edgecolor": "#C8C8C8",
            "linewidth": 0.5,
            "boxstyle": "round,pad=0.25",
        },
    )
    title.set_path_effects([pe.withStroke(linewidth=0.9, foreground="white", alpha=0.7)])
    rows = [
        ("1", "False Bay", OVERVIEW_AOI_STYLE["false_bay"]["edgecolor"]),
        ("2", "Pringle Bay to Hawston", OVERVIEW_AOI_STYLE["pringle_to_hawston"]["edgecolor"]),
        ("3", "Hawston to Quoin Point", OVERVIEW_AOI_STYLE["hawston_to_quoin_point"]["edgecolor"]),
    ]
    for idx, (num, label, color) in enumerate(rows):
        y = y_title - (idx + 1) * line_gap
        ax.text(
            x0 + 0.002,
            y,
            num,
            transform=ax.transAxes,
            fontsize=6.8,
            fontweight="bold",
            color=color,
            ha="left",
            va="center",
            zorder=24,
            bbox={"facecolor": "white", "alpha": 0.82, "edgecolor": "none", "pad": 0.05},
        )
        ax.text(
            x0 + 0.020,
            y,
            label,
            transform=ax.transAxes,
            fontsize=6.8,
            color="#222222",
            ha="left",
            va="center",
            zorder=24,
            bbox={"facecolor": "white", "alpha": 0.82, "edgecolor": "none", "pad": 0.05},
        )


def _plot_marine_zone_fills(ax: plt.Axes, marine: gpd.GeoDataFrame) -> None:
    if marine.empty or "access_class" not in marine.columns:
        return
    if "legend_label" in marine.columns:
        for entry in legend_entries_from_marine(marine, show_all=False):
            label = entry["legend_label"]
            part = marine[marine["legend_label"] == label]
            if part.empty:
                continue
            cls = entry["access_class"]
            part.plot(
                ax=ax,
                color=MARINE_COLORS.get(cls, MARINE_COLORS["unknown_verify"]),
                alpha=0.62,
                edgecolor="#3A3A3A",
                linewidth=0.35,
                hatch=MARINE_HATCHES.get(cls, ""),
                zorder=4,
            )
        return
    for cls in ACCESS_CLASS_ORDER:
        part = marine[marine["access_class"] == cls]
        if not part.empty:
            part.plot(
                ax=ax,
                color=MARINE_COLORS[cls],
                alpha=0.62,
                edgecolor="#3A3A3A",
                linewidth=0.35,
                hatch=MARINE_HATCHES.get(cls, ""),
                zorder=4,
            )


def _plot_aoi_boundary(ax: plt.Axes, aoi: gpd.GeoDataFrame) -> None:
    aoi.plot(ax=ax, facecolor="none", edgecolor=AOI_BOUNDARY_COLOR, linewidth=1.05, linestyle="-", alpha=0.9, zorder=11)


def _plot_biosphere_context(ax: plt.Axes, biosphere: gpd.GeoDataFrame) -> None:
    if biosphere.empty:
        return
    work = biosphere
    if "style_key" not in work.columns:
        return
    for style_key in (STYLE_KOGELBERG_CORE, STYLE_KOGELBERG_BUFFER):
        frame = work[work["style_key"] == style_key]
        if frame.empty:
            continue
        style = BIOSPHERE_STYLES[style_key]
        frame.plot(
            ax=ax,
            facecolor=style["facecolor"],
            edgecolor=style["edgecolor"],
            alpha=style["alpha"],
            linewidth=style["linewidth"],
            linestyle=style["linestyle"],
            hatch=style.get("hatch", ""),
            zorder=5,
        )


def _plot_reference_overlays(ax: plt.Axes, reference_overlay: gpd.GeoDataFrame) -> None:
    if reference_overlay.empty:
        return
    work = reference_overlay.copy()
    if "style_key" not in work.columns:
        if "reference_type" not in work.columns:
            work["reference_type"] = "sampaz_reference"
        ref_type = work["reference_type"].iloc[0]
        style_key = STYLE_LEGAL_CLOSURE if ref_type == "court_ordered_closure" else STYLE_MPA_BOUNDARY
        work["style_key"] = style_key
    for style_key, frame in work.groupby("style_key"):
        if frame.empty:
            continue
        line_style = REFERENCE_LINE_STYLES.get(style_key, REFERENCE_LINE_STYLES[STYLE_MPA_BOUNDARY])
        frame.boundary.plot(
            ax=ax,
            color=line_style["color"],
            linewidth=line_style["linewidth"],
            linestyle=line_style["linestyle"],
            alpha=0.95,
            zorder=7,
        )


def _reference_footnote(reference: gpd.GeoDataFrame) -> str:
    if reference.empty:
        return ""
    parts: list[str] = []
    if not reference[reference["style_key"] == STYLE_MPA_BOUNDARY].empty:
        parts.append("Blue dashed: Betty's Bay MPA boundary (SAMPAZ reference)")
    if not reference[reference["style_key"] == STYLE_LEGAL_CLOSURE].empty:
        label = str(reference.loc[reference["style_key"] == STYLE_LEGAL_CLOSURE, "legend_label"].iloc[0])
        parts.append(f"Dark dash-dot: {label}")
    return " ".join(parts)


def _plot_place_labels(ax: plt.Axes, aoi_slug: str, labels_by_aoi: dict[str, list[dict]], extent: tuple[float, float, float, float]) -> None:
    rows = labels_by_aoi.get(aoi_slug, [])
    if not rows:
        return
    points = gpd.GeoSeries([Point(float(r["lon"]), float(r["lat"])) for r in rows], crs=WGS84).to_crs(WEB_MERCATOR)
    for row, pt in zip(rows, points):
        if not (extent[0] <= pt.x <= extent[2] and extent[1] <= pt.y <= extent[3]):
            continue
        _annotate_place_label(
            ax,
            name=str(row["name"]),
            x=pt.x,
            y=pt.y,
            extent=extent,
            prefer_ha=str(row.get("align", "left")),
            prefer_va="bottom",
        )


def _plot_common_map(
    ax: plt.Axes,
    marine: gpd.GeoDataFrame,
    access: gpd.GeoDataFrame,
    socio: gpd.GeoDataFrame,
    biosphere: gpd.GeoDataFrame,
    poaching: gpd.GeoDataFrame,
    aoi: gpd.GeoDataFrame,
    sampaz_reference: gpd.GeoDataFrame,
    extent: tuple[float, float, float, float],
    use_basemap: bool,
    basemap: str,
    show_graticule: bool,
    show_biosphere_boundaries: bool,
    biosphere_terrestrial: gpd.GeoDataFrame,
    show_aoi_boundary: bool,
    show_place_labels: bool,
    labels_by_aoi: dict[str, list[dict]],
    aoi_slug: str,
    show_all_legend_classes: bool,
) -> None:
    ax.set_facecolor("#dbeaf6")
    ax.set_xlim(extent[0], extent[2])
    ax.set_ylim(extent[1], extent[3])
    _add_basemap(ax, use_basemap, basemap)
    if show_graticule:
        add_graticule(ax, extent)
    if not socio.empty:
        if "metric_value" in socio.columns and socio["metric_value"].notna().any():
            socio.plot(column="metric_value", cmap="Blues", alpha=0.18, ax=ax, legend=False, zorder=2)
        else:
            socio.plot(color="#ececec", alpha=0.18, ax=ax, edgecolor="#c3c3c3", linewidth=0.2, zorder=2)
    _plot_marine_zone_fills(ax, marine)
    _plot_biosphere_context(ax, biosphere)
    _plot_reference_overlays(ax, sampaz_reference)
    if show_biosphere_boundaries and not biosphere_terrestrial.empty:
        biosphere_terrestrial.plot(
            ax=ax,
            facecolor="none",
            edgecolor="#7A9E7E",
            linestyle=":",
            linewidth=0.55,
            alpha=0.55,
            zorder=4,
        )
    if not access.empty:
        access.plot(ax=ax, color="#111111", markersize=18, marker="o", edgecolor="white", linewidth=0.35, zorder=8)
    if not poaching.empty:
        poaching.plot(ax=ax, color="#d35400", marker="X", markersize=18, edgecolor="white", linewidth=0.35, zorder=9)
    if show_aoi_boundary:
        _plot_aoi_boundary(ax, aoi)
    if show_place_labels:
        _plot_place_labels(ax, aoi_slug, labels_by_aoi, extent)
    handles = build_aoi_legend_handles(
        marine,
        biosphere,
        sampaz_reference,
        classes=legend_classes_present(marine, show_all_legend_classes),
        show_all_legend_classes=show_all_legend_classes,
        include_access=not access.empty,
        include_poaching=not poaching.empty,
        include_aoi_boundary=show_aoi_boundary,
    )
    legend_loc = LEGEND_LOCS.get(aoi_slug, DEFAULT_LEGEND_LOC)
    legend = ax.legend(
        handles=handles,
        title="Map layers",
        loc=legend_loc,
        frameon=True,
        framealpha=0.9,
        facecolor="white",
        edgecolor="#C8C8C8",
        fontsize=6.8,
        title_fontsize=7.6,
        borderpad=0.35,
        labelspacing=0.32,
        handlelength=1.2,
        handletextpad=0.5,
    )
    legend.get_frame().set_linewidth(0.5)
    legend.set_zorder(20)
    group_titles = {LEGEND_GROUP_MARINE, LEGEND_GROUP_BIOSPHERE, LEGEND_GROUP_REFERENCE, LEGEND_GROUP_POINTS}
    for text in legend.get_texts():
        if text.get_text() in group_titles:
            text.set_fontweight("bold")
            text.set_fontsize(6.9)
    footnote = _reference_footnote(sampaz_reference)
    if footnote:
        ax.text(
            0.01,
            0.01,
            footnote,
            transform=ax.transAxes,
            fontsize=5.8,
            color="#4a4a4a",
            ha="left",
            va="bottom",
            bbox={"facecolor": "white", "alpha": 0.65, "edgecolor": "none", "pad": 0.35},
            zorder=25,
        )
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(True)
        s.set_color("#666666")
        s.set_linewidth(0.6)
    _add_scale_bar(ax, extent)
    _add_north_arrow(ax, legend_loc)


def _plot_report_figure(
    area: pd.Series,
    paths: Paths,
    marine: gpd.GeoDataFrame,
    access: gpd.GeoDataFrame,
    socio: gpd.GeoDataFrame,
    biosphere: gpd.GeoDataFrame,
    poaching: gpd.GeoDataFrame,
    aoi_geom: gpd.GeoDataFrame,
    sampaz_reference: gpd.GeoDataFrame,
    extent: tuple[float, float, float, float],
    formats: tuple[str, ...],
    use_basemap: bool,
    basemap: str,
    show_graticule: bool,
    show_biosphere_boundaries: bool,
    biosphere_terrestrial: gpd.GeoDataFrame,
    show_aoi_boundary: bool,
    show_place_labels: bool,
    labels_by_aoi: dict[str, list[dict]],
    show_all_legend_classes: bool,
) -> None:
    fig = plt.figure(figsize=(11.69, 8.27), dpi=EXPORT_DPI)
    title_ax = fig.add_axes(REPORT_TITLE_AX)
    map_ax = fig.add_axes(REPORT_MAP_AX)
    footer_ax = fig.add_axes(REPORT_FOOTER_AX)
    title_ax.axis("off")
    footer_ax.axis("off")
    display = area.get("display_name", aoi_display_name(area["aoi_name"]))
    title_ax.text(0.0, 0.82, "Marine Access & Coastal Pressure", fontsize=17, fontweight="bold", ha="left", va="top")
    title_ax.text(0.0, 0.30, f"{display} · Restricted zones, access points, and coastal pressure indicators", fontsize=9.8, color="#444444", ha="left", va="top")
    footer_ax.text(0.0, 0.70, FOOTER_LINE_1, fontsize=7.0, color="#3a3a3a", ha="left", va="top")
    footer_ax.text(0.0, 0.25, FOOTER_LINE_2, fontsize=6.6, color="#555555", ha="left", va="top")
    _plot_common_map(
        map_ax,
        marine,
        access,
        socio,
        biosphere,
        poaching,
        aoi_geom,
        sampaz_reference,
        extent,
        use_basemap,
        basemap,
        show_graticule,
        show_biosphere_boundaries,
        biosphere_terrestrial,
        show_aoi_boundary,
        show_place_labels,
        labels_by_aoi,
        area["aoi_name"],
        show_all_legend_classes,
    )
    _save_figure_all_formats(fig, paths.outputs_maps / f"{area['aoi_name']}_figure_landscape", formats)
    plt.close(fig)


def _plot_map_only(
    area: pd.Series,
    paths: Paths,
    marine: gpd.GeoDataFrame,
    access: gpd.GeoDataFrame,
    socio: gpd.GeoDataFrame,
    biosphere: gpd.GeoDataFrame,
    poaching: gpd.GeoDataFrame,
    aoi_geom: gpd.GeoDataFrame,
    sampaz_reference: gpd.GeoDataFrame,
    extent: tuple[float, float, float, float],
    formats: tuple[str, ...],
    use_basemap: bool,
    basemap: str,
    show_graticule: bool,
    show_biosphere_boundaries: bool,
    biosphere_terrestrial: gpd.GeoDataFrame,
    show_aoi_boundary: bool,
    show_place_labels: bool,
    labels_by_aoi: dict[str, list[dict]],
    show_all_legend_classes: bool,
    map_only_attribution: bool,
) -> None:
    fig = plt.figure(figsize=(10.5, 7.0), dpi=EXPORT_DPI)
    map_ax = fig.add_axes(MAP_ONLY_AX)
    _plot_common_map(
        map_ax,
        marine,
        access,
        socio,
        biosphere,
        poaching,
        aoi_geom,
        sampaz_reference,
        extent,
        use_basemap,
        basemap,
        show_graticule,
        show_biosphere_boundaries,
        biosphere_terrestrial,
        show_aoi_boundary,
        show_place_labels,
        labels_by_aoi,
        area["aoi_name"],
        show_all_legend_classes,
    )
    if map_only_attribution:
        map_ax.text(0.01, 0.02, "DFFE SAMPAZ; Western Cape GIS; SANBI BGIS/CapeNature where configured", transform=map_ax.transAxes, fontsize=5.8, color="#4a4a4a", ha="left", va="bottom", bbox={"facecolor": "white", "alpha": 0.55, "edgecolor": "none", "pad": 0.4})
    _save_figure_all_formats(fig, paths.outputs_maps / f"{area['aoi_name']}_map_only", formats)
    plt.close(fig)


def _plot_overview_map_content(
    map_ax: plt.Axes,
    areas: gpd.GeoDataFrame,
    extent: tuple[float, float, float, float],
    use_basemap: bool,
    basemap: str,
    show_graticule: bool,
    labels_by_aoi: dict[str, list[dict]],
) -> tuple[str, bool]:
    areas_w = areas.to_crs(WEB_MERCATOR)
    map_ax.set_xlim(extent[0], extent[2])
    map_ax.set_ylim(extent[1], extent[3])
    basemap_used, no_label_fallback = _add_basemap(map_ax, use_basemap, basemap)
    if show_graticule:
        add_graticule(
            map_ax,
            extent,
            lon_spacing_override=0.5,
            lat_spacing_override=0.5,
            line_color="#6F7F88",
            line_width=0.25,
            line_alpha=0.20,
            label_color="#59666C",
            label_size=6.0,
            label_bottom_frac=0.04,
        )

    for slug in ["false_bay", "pringle_to_hawston", "hawston_to_quoin_point"]:
        row = areas_w[areas_w["aoi_name"] == slug]
        if row.empty:
            continue
        style = OVERVIEW_AOI_STYLE[slug]
        row.plot(
            ax=map_ax,
            facecolor=style["facecolor"],
            alpha=0.16,
            edgecolor=style["edgecolor"],
            linewidth=0.2,
            hatch=style.get("hatch", ""),
            zorder=8,
        )
        row.boundary.plot(
            ax=map_ax,
            color=style["edgecolor"],
            alpha=0.95,
            linewidth=1.25,
            linestyle="-",
            zorder=9,
        )

    for slug, cfg in OVERVIEW_CALLOUTS.items():
        style = OVERVIEW_AOI_STYLE[slug]
        badge_pt = gpd.GeoSeries([Point(cfg["badge_lon"], cfg["badge_lat"])], crs=WGS84).to_crs(WEB_MERCATOR).iloc[0]
        target_pt = gpd.GeoSeries([Point(cfg["target_lon"], cfg["target_lat"])], crs=WGS84).to_crs(WEB_MERCATOR).iloc[0]
        _draw_overview_callout(
            map_ax,
            number=cfg["number"],
            label=cfg["label"],
            color=style["edgecolor"],
            badge_xy=(badge_pt.x, badge_pt.y),
            target_xy=(target_pt.x, target_pt.y),
        )

    _plot_overview_place_labels(map_ax, extent, labels_by_aoi)
    _add_overview_index_box(map_ax)

    map_ax.set_xticks([])
    map_ax.set_yticks([])
    for s in map_ax.spines.values():
        s.set_visible(True)
        s.set_color("#777777")
        s.set_linewidth(0.55)
    _add_scale_bar(map_ax, extent, km_override=20, linewidth=1.5, x_frac=0.05, y_frac=0.085)
    _add_north_arrow(map_ax, "upper left")
    return (basemap_used, no_label_fallback)


def _plot_overview(
    areas: gpd.GeoDataFrame,
    paths: Paths,
    formats: tuple[str, ...],
    use_basemap: bool,
    basemap: str,
    show_graticule: bool,
    overview_extent_override: tuple[float, float, float, float] | None,
    labels_source: str,
    labels_by_aoi: dict[str, list[dict]],
) -> None:
    areas_w = areas.to_crs(WEB_MERCATOR)
    if overview_extent_override:
        extent = _lonlat_extent_to_web(overview_extent_override)
    else:
        extent = compute_map_extent(
            [areas_w],
            fallback=areas_w,
            pad_ratio=0.06,
            target_aspect=OVERVIEW_MAP_AX[2] / OVERVIEW_MAP_AX[3],
        )

    fig = plt.figure(figsize=(11.69, 8.27), dpi=EXPORT_DPI)
    fig.patch.set_facecolor("white")
    title_ax = fig.add_axes(OVERVIEW_TITLE_AX)
    map_ax = fig.add_axes(OVERVIEW_MAP_AX)
    footer_ax = fig.add_axes(OVERVIEW_FOOTER_AX)
    title_ax.axis("off")
    footer_ax.axis("off")
    title_ax.text(0.0, 0.84, "Western Cape Marine Access Overview", fontsize=18, fontweight="bold", color="#111111", ha="left", va="top")
    title_ax.text(
        0.0,
        0.28,
        "Study areas for marine access restrictions, access points, and coastal pressure indicators",
        fontsize=9.5,
        color="#444444",
        ha="left",
        va="top",
    )
    footer_ax.text(0.0, 0.70, FOOTER_LINE_1, fontsize=6.8, color="#333333", ha="left", va="top")
    footer_ax.text(0.0, 0.23, FOOTER_LINE_2, fontsize=6.4, color="#555555", ha="left", va="top")
    basemap_used, no_label_fallback = _plot_overview_map_content(
        map_ax,
        areas,
        extent,
        use_basemap,
        basemap,
        show_graticule,
        labels_by_aoi,
    )
    _save_figure_all_formats(fig, paths.outputs_maps / "western_cape_marine_access_overview_figure_landscape", formats)
    plt.close(fig)

    fig_map_only = plt.figure(figsize=(11.0, 7.2), dpi=EXPORT_DPI)
    fig_map_only.patch.set_facecolor("white")
    map_only_ax = fig_map_only.add_axes(OVERVIEW_MAP_ONLY_AX)
    _plot_overview_map_content(
        map_only_ax,
        areas,
        extent,
        use_basemap,
        basemap,
        show_graticule,
        labels_by_aoi,
    )
    map_only_ax.text(
        0.012,
        0.012,
        "Basemap: CARTO Positron family where available",
        transform=map_only_ax.transAxes,
        fontsize=5.8,
        color="#4a4a4a",
        ha="left",
        va="bottom",
        bbox={"facecolor": "white", "alpha": 0.55, "edgecolor": "none", "pad": 0.4},
    )
    _save_figure_all_formats(fig_map_only, paths.outputs_maps / "western_cape_marine_access_overview_map_only", formats)
    plt.close(fig_map_only)

    overlap = False
    areas_w = areas.to_crs(WEB_MERCATOR)
    for i in range(len(areas_w)):
        for j in range(i + 1, len(areas_w)):
            if areas_w.geometry.iloc[i].intersects(areas_w.geometry.iloc[j]):
                overlap = True
                break
        if overlap:
            break
    no_label_warning = ""
    if basemap == "carto-positron-nolabels" and no_label_fallback:
        no_label_warning = "- Warning: no-label basemap failed; fallback labeled basemap was used."
    elif basemap != "carto-positron-nolabels":
        no_label_warning = "- Warning: no-label basemap was not requested; labels may come from fallback labeled tiles."
    elif basemap_used == "contextily-unavailable":
        no_label_warning = "- Warning: contextily is unavailable; no-label basemap could not be loaded."

    report_lines = [
        "# Western Cape overview map quality",
        "",
        f"- Extent used (lon/lat): {overview_extent_override if overview_extent_override else 'auto-computed'}",
        f"- Basemap provider used: {basemap_used}",
        f"- Labels source: {labels_source}",
        f"- AOI overlap detected: {'yes' if overlap else 'no'}",
        f"- Export formats written: {', '.join(formats)}",
    ]
    if no_label_warning:
        report_lines.append(no_label_warning)
    report_path = paths.outputs_reports / "western_cape_overview_map_quality.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")


def _parse_formats(value: str) -> tuple[str, ...]:
    formats = tuple(sorted({v.strip().lower() for v in value.split(",") if v.strip()}))
    if not formats:
        return ("png", "pdf", "svg")
    for fmt in formats:
        if fmt not in {"png", "pdf", "svg"}:
            raise ValueError(f"Unsupported format: {fmt}")
    return formats


def run_plotting(
    areas_config: str,
    layout: str,
    *,
    aoi_filter: str | None,
    use_basemap: bool,
    basemap: str,
    show_all_legend_classes: bool,
    label_access: bool,
    show_graticule: bool,
    show_biosphere_boundaries: bool,
    show_aoi_boundary: bool,
    show_place_labels: bool,
    formats: tuple[str, ...],
    map_only_attribution: bool,
    skip_overview: bool = False,
) -> None:
    del label_access
    paths = Paths()
    labels_by_aoi = _load_place_labels(paths)
    labels_source = "data/manual/place_labels.csv" if (paths.project_root / "data" / "manual" / "place_labels.csv").exists() else "built-in fallback labels"
    areas_yaml = load_yaml(areas_config)
    overview_extent_override = None
    overview_cfg = areas_yaml.get("overview", {}) if isinstance(areas_yaml, dict) else {}
    if isinstance(overview_cfg, dict):
        ext = overview_cfg.get("plot_extent")
        if isinstance(ext, (list, tuple)) and len(ext) == 4:
            overview_extent_override = tuple(float(v) for v in ext)
    areas = load_areas(areas_config)
    if aoi_filter:
        areas = areas[areas["aoi_name"] == aoi_filter]
        if areas.empty:
            raise ValueError(f"AOI '{aoi_filter}' not found in areas config.")
    for _, area in areas.iterrows():
        slug = area["aoi_name"]
        aoi_geom = gpd.GeoDataFrame([area], geometry="geometry", crs=areas.crs).to_crs(WEB_MERCATOR)
        marine = _read_geojson(paths.outputs_geojson / f"{slug}_marine_zones.geojson")
        sampaz_reference = _read_geojson(paths.outputs_geojson / f"{slug}_sampaz_reference.geojson")
        access = _read_geojson(paths.outputs_geojson / f"{slug}_access_points.geojson")
        socio = _read_geojson(paths.outputs_geojson / f"{slug}_socioeconomic.geojson")
        biosphere_full = _read_geojson(paths.outputs_geojson / f"{slug}_biosphere_overlay.geojson")
        poaching = _read_poaching_incidents(paths)
        marine_access, biosphere_ctx, reference_prep = prepare_aoi_plot_layers(marine, biosphere_full, sampaz_reference)
        marine_w = marine_access.to_crs(WEB_MERCATOR) if not marine_access.empty else marine_access
        sampaz_w = reference_prep.to_crs(WEB_MERCATOR) if not reference_prep.empty else reference_prep
        biosphere_w = biosphere_ctx.to_crs(WEB_MERCATOR) if not biosphere_ctx.empty else biosphere_ctx
        biosphere_terrestrial_w = gpd.GeoDataFrame(geometry=[], crs=WEB_MERCATOR)
        if show_biosphere_boundaries and not biosphere_full.empty and "ecosystem" in biosphere_full.columns:
            terrestrial = biosphere_full[biosphere_full["ecosystem"].astype(str).str.lower() != "marine"]
            if not terrestrial.empty:
                biosphere_terrestrial_w = terrestrial.to_crs(WEB_MERCATOR)
        access_w = access.to_crs(WEB_MERCATOR) if not access.empty else access
        socio_w = socio.to_crs(WEB_MERCATOR) if not socio.empty else socio
        poaching_w = poaching.to_crs(WEB_MERCATOR) if not poaching.empty else poaching
        if not poaching_w.empty:
            poaching_w = poaching_w[poaching_w.geometry.within(aoi_geom.union_all())]
        override = _load_plot_extent_override(area)
        if override:
            p1 = gpd.GeoSeries([Point(override[0], override[1])], crs=WGS84).to_crs(WEB_MERCATOR).iloc[0]
            p2 = gpd.GeoSeries([Point(override[2], override[3])], crs=WGS84).to_crs(WEB_MERCATOR).iloc[0]
            extent = (min(p1.x, p2.x), min(p1.y, p2.y), max(p1.x, p2.x), max(p1.y, p2.y))
        else:
            extent = compute_map_extent([aoi_geom, marine_w, access_w, poaching_w], fallback=aoi_geom, pad_ratio=0.05, target_aspect=REPORT_MAP_AX[2] / REPORT_MAP_AX[3])
        if layout in {"report-figure", "both"}:
            _plot_report_figure(
                area,
                paths,
                marine_w,
                access_w,
                socio_w,
                biosphere_w,
                poaching_w,
                aoi_geom,
                sampaz_w,
                extent,
                formats,
                use_basemap,
                basemap,
                show_graticule,
                show_biosphere_boundaries,
                biosphere_terrestrial_w,
                show_aoi_boundary,
                show_place_labels,
                labels_by_aoi,
                show_all_legend_classes,
            )
        if layout in {"map-only", "both"}:
            _plot_map_only(
                area,
                paths,
                marine_w,
                access_w,
                socio_w,
                biosphere_w,
                poaching_w,
                aoi_geom,
                sampaz_w,
                extent,
                formats,
                use_basemap,
                basemap,
                show_graticule,
                show_biosphere_boundaries,
                biosphere_terrestrial_w,
                show_aoi_boundary,
                show_place_labels,
                labels_by_aoi,
                show_all_legend_classes,
                map_only_attribution,
            )
    if not aoi_filter and not skip_overview:
        _plot_overview(
            areas,
            paths,
            formats,
            use_basemap,
            basemap,
            show_graticule,
            overview_extent_override,
            labels_source,
            labels_by_aoi,
        )
    print("[ok] Maps rendered.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render publication-quality marine access maps.")
    parser.add_argument("--areas", default="config/areas.yaml")
    parser.add_argument("--layout", choices=["report-figure", "map-only", "both"], default="both")
    parser.add_argument("--formats", default="png,pdf,svg")
    parser.add_argument("--aoi", default=None)
    parser.add_argument("--no-basemap", action="store_true")
    parser.add_argument("--basemap", default="carto-positron-nolabels")
    parser.add_argument("--show-all-legend-classes", action="store_true")
    parser.add_argument("--label-access", action="store_true", help="Legacy compatibility flag.")
    parser.add_argument("--show-graticule", dest="show_graticule", action="store_true", default=True)
    parser.add_argument("--hide-graticule", dest="show_graticule", action="store_false")
    parser.add_argument("--show-biosphere-boundaries", action="store_true", default=False)
    parser.add_argument("--show-aoi-boundary", dest="show_aoi_boundary", action="store_true")
    parser.add_argument("--hide-aoi-boundary", dest="show_aoi_boundary", action="store_false")
    parser.set_defaults(show_aoi_boundary=True)
    parser.add_argument("--show-place-labels", dest="show_place_labels", action="store_true", default=True)
    parser.add_argument("--hide-place-labels", dest="show_place_labels", action="store_false")
    parser.add_argument("--compact-panel", action="store_true", default=True, help="Legacy compatibility flag.")
    parser.add_argument("--map-only-attribution", action="store_true")
    parser.add_argument("--skip-overview", action="store_true", help="Render AOI figures only; do not regenerate overview maps.")
    args = parser.parse_args()
    run_plotting(
        areas_config=args.areas,
        layout=args.layout,
        aoi_filter=args.aoi,
        use_basemap=not args.no_basemap,
        basemap=args.basemap,
        show_all_legend_classes=args.show_all_legend_classes,
        label_access=args.label_access,
        show_graticule=args.show_graticule,
        show_biosphere_boundaries=args.show_biosphere_boundaries,
        show_aoi_boundary=args.show_aoi_boundary,
        show_place_labels=args.show_place_labels,
        formats=_parse_formats(args.formats),
        map_only_attribution=args.map_only_attribution,
        skip_overview=args.skip_overview,
    )


if __name__ == "__main__":
    main()
