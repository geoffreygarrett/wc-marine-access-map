from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LabelPlacement:
    text_x: float
    text_y: float
    ha: str
    va: str


def estimate_label_box_data(
    extent: tuple[float, float, float, float],
    text: str,
    fontsize: float = 7.0,
) -> tuple[float, float]:
    """Approximate label width/height in the map's data coordinates (e.g. Web Mercator metres)."""
    minx, miny, maxx, maxy = extent
    width = max(maxx - minx, 1.0)
    height = max(maxy - miny, 1.0)
    char_w = width * min(0.24, 0.0024 * len(text) + 0.0055)
    text_h = height * (0.018 + fontsize * 0.0014)
    return char_w, text_h


def label_box_bounds(
    text_x: float,
    text_y: float,
    box_w: float,
    box_h: float,
    ha: str,
    va: str,
) -> tuple[float, float, float, float]:
    ha = ha if ha in {"left", "center", "right"} else "left"
    va = va if va in {"bottom", "center", "top"} else "bottom"
    if ha == "left":
        x0, x1 = text_x, text_x + box_w
    elif ha == "right":
        x0, x1 = text_x - box_w, text_x
    else:
        x0, x1 = text_x - box_w / 2, text_x + box_w / 2
    if va == "bottom":
        y0, y1 = text_y, text_y + box_h
    elif va == "top":
        y0, y1 = text_y - box_h, text_y
    else:
        y0, y1 = text_y - box_h / 2, text_y + box_h / 2
    return x0, y0, x1, y1


def label_fits_extent(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    extent: tuple[float, float, float, float],
    margin_frac: float = 0.012,
) -> bool:
    minx, miny, maxx, maxy = extent
    width = maxx - minx
    height = maxy - miny
    pad_x = width * margin_frac
    pad_y = height * margin_frac
    return (
        minx + pad_x <= x0
        and x1 <= maxx - pad_x
        and miny + pad_y <= y0
        and y1 <= maxy - pad_y
    )


def choose_label_placement(
    x: float,
    y: float,
    text: str,
    extent: tuple[float, float, float, float],
    *,
    fontsize: float = 7.0,
    prefer_ha: str = "left",
    prefer_va: str = "bottom",
) -> LabelPlacement | None:
    """
    Pick text anchor/alignment so the full label stays inside the map extent.
    Returns None when no placement fits (label is skipped).
    """
    if not text.strip():
        return None

    box_w, box_h = estimate_label_box_data(extent, text, fontsize)
    minx, miny, maxx, maxy = extent
    width = maxx - minx
    height = maxy - miny
    off_x = width * 0.010
    off_y = height * 0.012

    near_right = (maxx - x) < width * 0.20
    near_left = (x - minx) < width * 0.18
    near_top = (maxy - y) < height * 0.18
    near_bottom = (y - miny) < height * 0.18

    candidates: list[tuple[float, LabelPlacement]] = []
    for ha, va, tx, ty in (
        ("left", "bottom", x + off_x, y + off_y),
        ("right", "bottom", x - off_x, y + off_y),
        ("left", "top", x + off_x, y - off_y),
        ("right", "top", x - off_x, y - off_y),
        ("center", "bottom", x - box_w / 2, y + off_y),
        ("center", "top", x - box_w / 2, y - off_y),
        ("right", "center", x - off_x, y - box_h / 2),
        ("left", "center", x + off_x, y - box_h / 2),
    ):
        x0, y0, x1, y1 = label_box_bounds(tx, ty, box_w, box_h, ha, va)
        if not label_fits_extent(x0, y0, x1, y1, extent):
            continue
        rank = 0.0
        if ha == prefer_ha:
            rank -= 2.0
        if va == prefer_va:
            rank -= 1.0
        if near_right and ha == "right":
            rank -= 4.0
        if near_left and ha == "left":
            rank -= 4.0
        if near_top and va == "bottom":
            rank -= 2.0
        if near_bottom and va == "top":
            rank -= 2.0
        candidates.append((rank, LabelPlacement(text_x=tx, text_y=ty, ha=ha, va=va)))

    if not candidates:
        return None
    return min(candidates, key=lambda item: item[0])[1]
