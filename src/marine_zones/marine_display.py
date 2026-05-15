from __future__ import annotations

import re

import geopandas as gpd
import pandas as pd

ACCESS_CLASS_ORDER = [
    "restricted_no_take",
    "controlled_permit_required",
    "seasonal_restriction",
    "unrestricted_or_outside_mpa",
    "unknown_verify",
]

BETTYS_BAY_MPA_PATTERN = re.compile(r"betty['\u2019]?s\s+bay", re.IGNORECASE)


def is_sampaz_row(row: pd.Series) -> bool:
    source = str(row.get("source") or "").lower()
    dataset = str(row.get("dataset_name") or "").lower()
    return "sampaz" in source or "sampaz" in dataset


def is_bettys_bay_mpa_row(row: pd.Series) -> bool:
    mpa = str(row.get("mpa_name") or "")
    zone = str(row.get("zone_name") or "")
    return bool(BETTYS_BAY_MPA_PATTERN.search(mpa) or BETTYS_BAY_MPA_PATTERN.search(zone))


def bettys_bay_sampaz_mask(marine: gpd.GeoDataFrame) -> pd.Series:
    if marine.empty:
        return pd.Series(dtype=bool)
    return marine.apply(lambda r: is_sampaz_row(r) and is_bettys_bay_mpa_row(r), axis=1)


def extract_bettys_bay_sampaz(marine: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Return SAMPAZ Betty's Bay polygons for dashed reference display (not filled zones)."""
    mask = bettys_bay_sampaz_mask(marine)
    if not mask.any():
        return marine.iloc[0:0].copy()
    return marine.loc[mask].copy()


def drop_bettys_bay_sampaz(marine: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Remove SAMPAZ Betty's Bay MPA polygons from filled marine zones; Kogelberg biosphere remains."""
    mask = bettys_bay_sampaz_mask(marine)
    if not mask.any():
        return marine
    return marine.loc[~mask].copy()


def assign_sampaz_reference_display(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    out = gdf.copy()
    out["zone_tier"] = "Controlled"
    out["legend_label"] = "Betty's Bay MPA outline (SAMPAZ)"
    out["legend_note"] = (
        "DFFE SAMPAZ April 2022 boundary for context only; filled tiers are Kogelberg biosphere Core/Buffer."
    )
    out["access_class"] = "controlled_permit_required"
    return out


def _biosphere_tier(zone_name: str) -> str | None:
    lower = zone_name.lower()
    for tier in ("core", "buffer", "transition"):
        if tier in lower:
            return tier.title()
    return None


def _sampaz_tier(zone_name: str, legal_status: str, access_class: str) -> str:
    text = f"{zone_name} {legal_status}".lower()
    if "restricted" in text or access_class == "restricted_no_take":
        return "Restricted"
    if "sanctuary" in text or access_class == "seasonal_restriction":
        return "Sanctuary"
    if "controlled" in text or access_class == "controlled_permit_required":
        return "Controlled"
    return "Zone"


def assign_marine_display_fields(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    out = gdf.copy()

    def _row_fields(row: pd.Series) -> tuple[str, str, str]:
        zone_name = str(row.get("zone_name") or "").strip()
        mpa_name = str(row.get("mpa_name") or "").strip()
        legal_status = str(row.get("legal_status") or "").strip()
        access_class = str(row.get("access_class") or "unknown_verify")
        source = str(row.get("source") or "")

        if "Kogelberg" in mpa_name or "biosphere" in source.lower():
            tier = _biosphere_tier(zone_name) or "Marine"
            if tier == "Core":
                legend = "Kogelberg marine · Core (strict biosphere)"
                explain = "UNESCO biosphere core; map shows no-take class — verify fisheries gazettes."
            elif tier == "Buffer":
                legend = "Kogelberg marine · Buffer (biosphere)"
                explain = "UNESCO biosphere buffer; controlled class on map — not a substitute for MPA rules."
            else:
                legend = f"Kogelberg marine · {tier} (biosphere)"
                explain = "Kogelberg biosphere marine zonation; verify against national regulations."
            return tier, legend, explain

        if is_sampaz_row(row):
            tier = _sampaz_tier(zone_name, legal_status, access_class)
            short_mpa = mpa_name.replace(" Marine Protected Area", " MPA") if mpa_name else "MPA"
            legend = f"{short_mpa} · {tier} (SAMPAZ)"
            explain = "DFFE SAMPAZ April 2022 gazetted MPA sub-zone."
            return tier, legend, explain

        tier = _sampaz_tier(zone_name, legal_status, access_class)
        legend = zone_name or f"{tier} ({access_class})"
        explain = str(row.get("notes") or "")
        return tier, legend, explain

    fields = out.apply(_row_fields, axis=1, result_type="expand")
    out["zone_tier"] = fields[0]
    out["legend_label"] = fields[1]
    out["legend_note"] = fields[2]
    return out


def legend_entries_from_marine(marine: gpd.GeoDataFrame, show_all: bool) -> list[dict[str, str]]:
    if marine.empty or "legend_label" not in marine.columns:
        return []

    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for access_class in ACCESS_CLASS_ORDER:
        subset = marine[marine["access_class"] == access_class]
        if subset.empty:
            continue
        for label in subset["legend_label"].dropna().unique():
            if label in seen:
                continue
            seen.add(label)
            note = (
                subset.loc[subset["legend_label"] == label, "legend_note"].dropna().iloc[0]
                if subset.loc[subset["legend_label"] == label, "legend_note"].notna().any()
                else ""
            )
            rows.append({"legend_label": label, "access_class": access_class, "legend_note": str(note)})

    if show_all:
        for label in marine["legend_label"].dropna().unique():
            if label not in seen:
                row = marine.loc[marine["legend_label"] == label].iloc[0]
                rows.append(
                    {
                        "legend_label": label,
                        "access_class": str(row["access_class"]),
                        "legend_note": str(row.get("legend_note") or ""),
                    }
                )
    return rows
