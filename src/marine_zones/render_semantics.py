"""Normalize map layer semantics for consistent AOI plotting and legends."""

from __future__ import annotations

from dataclasses import dataclass

import geopandas as gpd
import pandas as pd

from marine_zones.marine_display import (
    assign_marine_display_fields,
    drop_bettys_bay_sampaz,
    extract_bettys_bay_sampaz,
    is_bettys_bay_mpa_row,
)

RENDER_GROUP_MARINE = "marine_access"
RENDER_GROUP_BIOSPHERE = "kogelberg_biosphere"
RENDER_GROUP_REFERENCE = "reference_overlay"

LEGEND_GROUP_MARINE = "Marine access / restrictions"
LEGEND_GROUP_BIOSPHERE = "Biosphere context"
LEGEND_GROUP_REFERENCE = "Reference overlays"
LEGEND_GROUP_POINTS = "Points"

STYLE_MPA_BOUNDARY = "sampaz_mpa_boundary"
STYLE_LEGAL_CLOSURE = "legal_closure_reference"
STYLE_KOGELBERG_CORE = "kogelberg_core"
STYLE_KOGELBERG_BUFFER = "kogelberg_buffer"

MARINE_ACCESS_LEGEND_LABELS = {
    "restricted_no_take": "Restricted / no-take",
    "controlled_permit_required": "Controlled / permit required",
    "seasonal_restriction": "Seasonal restriction",
    "unrestricted_or_outside_mpa": "Outside MPA / verify",
    "unknown_verify": "Unknown / verify",
}


@dataclass(frozen=True)
class RenderSemantics:
    render_group: str
    render_class: str
    legend_label: str
    legend_group: str
    style_key: str
    inferred: bool = False


def _text(*parts: object) -> str:
    return " ".join(str(p) for p in parts if p is not None and str(p).strip())


def _is_kogelberg_row(row: pd.Series) -> bool:
    blob = _text(row.get("source"), row.get("dataset_name"), row.get("zone_name"), row.get("mpa_name")).lower()
    return "kogelberg" in blob or "biosphere" in blob


def _kogelberg_tier(row: pd.Series) -> str | None:
    zone_type = str(row.get("zone_type") or "").lower()
    zone_name = str(row.get("zone_name") or "").lower()
    for tier in ("core", "buffer", "transition"):
        if tier in zone_type or tier in zone_name:
            return tier
    return None


def _is_marine_biosphere_feature(row: pd.Series) -> bool:
    ecosystem = str(row.get("ecosystem") or "").lower()
    zone_name = str(row.get("zone_name") or "").lower()
    return ecosystem == "marine" or "(marine)" in zone_name


def _closure_legend_label(row: pd.Series) -> str:
    dataset = str(row.get("dataset_name") or "")
    notes = str(row.get("notes") or "")
    blob = f"{dataset} {notes}".lower()
    if "court-ordered" in blob or "court ordered" in blob:
        return "Court-ordered closure (digitized reference)"
    if "court" in blob:
        return "Legal closure reference (digitized)"
    return "Temporary closure reference (digitized)"


def classify_render_semantics(row: pd.Series, *, layer_kind: str = "marine") -> RenderSemantics:
    """
    Classify one feature row into render/legend semantics.

    layer_kind: marine | biosphere | reference
    """
    if layer_kind == "reference":
        ref_type = str(row.get("reference_type") or "sampaz_reference")
        if ref_type == "court_ordered_closure":
            return RenderSemantics(
                render_group=RENDER_GROUP_REFERENCE,
                render_class="legal_closure_reference",
                legend_label=_closure_legend_label(row),
                legend_group=LEGEND_GROUP_REFERENCE,
                style_key=STYLE_LEGAL_CLOSURE,
            )
        dataset = str(row.get("dataset_name") or "Betty's Bay MPA boundary")
        return RenderSemantics(
            render_group=RENDER_GROUP_REFERENCE,
            render_class="sampaz_mpa_boundary",
            legend_label=f"{dataset} (SAMPAZ boundary)",
            legend_group=LEGEND_GROUP_REFERENCE,
            style_key=STYLE_MPA_BOUNDARY,
        )

    if layer_kind == "biosphere" or (layer_kind == "marine" and _is_kogelberg_row(row)):
        tier = _kogelberg_tier(row)
        if tier == "core":
            return RenderSemantics(
                render_group=RENDER_GROUP_BIOSPHERE,
                render_class="kogelberg_core",
                legend_label="Kogelberg Core Zone",
                legend_group=LEGEND_GROUP_BIOSPHERE,
                style_key=STYLE_KOGELBERG_CORE,
            )
        if tier == "buffer":
            return RenderSemantics(
                render_group=RENDER_GROUP_BIOSPHERE,
                render_class="kogelberg_buffer",
                legend_label="Kogelberg Buffer Zone",
                legend_group=LEGEND_GROUP_BIOSPHERE,
                style_key=STYLE_KOGELBERG_BUFFER,
            )
        return RenderSemantics(
            render_group=RENDER_GROUP_BIOSPHERE,
            render_class="kogelberg_other",
            legend_label="Kogelberg biosphere zone",
            legend_group=LEGEND_GROUP_BIOSPHERE,
            style_key=STYLE_KOGELBERG_BUFFER,
            inferred=True,
        )

    if layer_kind == "marine" and is_bettys_bay_mpa_row(row):
        dataset = str(row.get("dataset_name") or "Betty's Bay MPA")
        return RenderSemantics(
            render_group=RENDER_GROUP_REFERENCE,
            render_class="sampaz_mpa_boundary",
            legend_label=f"{dataset} (SAMPAZ boundary)",
            legend_group=LEGEND_GROUP_REFERENCE,
            style_key=STYLE_MPA_BOUNDARY,
            inferred=True,
        )

    access_class = str(row.get("access_class") or "unknown_verify")
    return RenderSemantics(
        render_group=RENDER_GROUP_MARINE,
        render_class=access_class,
        legend_label=MARINE_ACCESS_LEGEND_LABELS.get(access_class, access_class),
        legend_group=LEGEND_GROUP_MARINE,
        style_key=access_class,
    )


def annotate_semantics(gdf: gpd.GeoDataFrame, layer_kind: str) -> gpd.GeoDataFrame:
    if gdf.empty:
        out = gdf.copy()
        for col in ("render_group", "render_class", "legend_label", "legend_group", "style_key", "semantics_inferred"):
            out[col] = pd.Series(dtype=object)
        return out
    out = gdf.copy()
    semantics = out.apply(lambda r: classify_render_semantics(r, layer_kind=layer_kind), axis=1)
    out["render_group"] = [s.render_group for s in semantics]
    out["render_class"] = [s.render_class for s in semantics]
    out["legend_label"] = [s.legend_label for s in semantics]
    out["legend_group"] = [s.legend_group for s in semantics]
    out["style_key"] = [s.style_key for s in semantics]
    out["semantics_inferred"] = [s.inferred for s in semantics]
    return out


def prepare_aoi_plot_layers(
    marine: gpd.GeoDataFrame,
    biosphere: gpd.GeoDataFrame,
    reference: gpd.GeoDataFrame,
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Split raw AOI layers into marine-access fills, biosphere context, and reference boundaries.
    """
    bettys_ref = extract_bettys_bay_sampaz(marine)
    marine_access = drop_bettys_bay_sampaz(marine)
    if not marine_access.empty:
        kogelberg_mask = marine_access.apply(_is_kogelberg_row, axis=1)
        marine_access = marine_access.loc[~kogelberg_mask].copy()
        marine_access = assign_marine_display_fields(marine_access)

    biosphere_ctx = gpd.GeoDataFrame(geometry=[], crs=marine.crs if not marine.empty else biosphere.crs)
    frames: list[gpd.GeoDataFrame] = []
    if not biosphere.empty:
        marine_bio = biosphere[biosphere.apply(_is_marine_biosphere_feature, axis=1)].copy()
        if not marine_bio.empty:
            frames.append(marine_bio)
    kogelberg_from_marine = marine.loc[marine.apply(_is_kogelberg_row, axis=1)] if not marine.empty else marine.iloc[0:0]
    if not kogelberg_from_marine.empty:
        frames.append(kogelberg_from_marine)
    if frames:
        biosphere_ctx = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), geometry="geometry", crs=frames[0].crs)
        biosphere_ctx = biosphere_ctx.drop_duplicates(subset=["zone_name"], keep="first")
        biosphere_ctx = annotate_semantics(biosphere_ctx, "biosphere")

    crs = marine.crs if not marine.empty else (biosphere.crs if not biosphere.empty else reference.crs)
    reference_all = reference.copy() if not reference.empty else gpd.GeoDataFrame(geometry=[], crs=crs)
    if not bettys_ref.empty:
        ref_rows = bettys_ref.copy()
        ref_rows["reference_type"] = "sampaz_reference"
        if "dataset_name" not in ref_rows.columns or ref_rows["dataset_name"].isna().all():
            ref_rows["dataset_name"] = "Betty's Bay MPA (SAMPAZ April 2022)"
        reference_all = gpd.GeoDataFrame(
            pd.concat([reference_all, ref_rows], ignore_index=True),
            geometry="geometry",
            crs=crs,
        )
    if not reference_all.empty:
        reference_all = annotate_semantics(reference_all, "reference")

    return marine_access, biosphere_ctx, reference_all
