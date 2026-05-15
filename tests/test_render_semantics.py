import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from marine_zones.render_semantics import (
    STYLE_KOGELBERG_BUFFER,
    STYLE_KOGELBERG_CORE,
    STYLE_LEGAL_CLOSURE,
    STYLE_MPA_BOUNDARY,
    classify_render_semantics,
    prepare_aoi_plot_layers,
)


def test_classify_kogelberg_buffer_as_biosphere_context():
    row = pd.Series(
        {
            "source": "SANBI / Kogelberg Biosphere Reserve",
            "zone_name": "Kogelberg marine Buffer",
            "access_class": "controlled_permit_required",
        }
    )
    sem = classify_render_semantics(row, layer_kind="marine")
    assert sem.render_group == "kogelberg_biosphere"
    assert sem.render_class == "kogelberg_buffer"
    assert sem.legend_label == "Kogelberg Buffer Zone"
    assert sem.style_key == STYLE_KOGELBERG_BUFFER


def test_classify_court_closure_label_when_court_ordered_in_dataset():
    row = pd.Series(
        {
            "reference_type": "court_ordered_closure",
            "dataset_name": "Stony Point March 2025 court-ordered closure (digitized reference)",
            "notes": "",
        }
    )
    sem = classify_render_semantics(row, layer_kind="reference")
    assert sem.style_key == STYLE_LEGAL_CLOSURE
    assert "Court-ordered" in sem.legend_label


def test_prepare_aoi_plot_layers_splits_marine_biosphere_and_reference():
    marine = gpd.GeoDataFrame(
        {
            "source": [
                "DFFE EGIS / SAMPAZ",
                "DFFE EGIS / SAMPAZ",
                "SANBI / Kogelberg Biosphere Reserve",
                "SANBI / Kogelberg Biosphere Reserve",
            ],
            "dataset_name": ["SAMPAZ", "SAMPAZ", "Kogelberg", "Kogelberg"],
            "zone_name": [
                "Betty's Bay Controlled Zone",
                "Walker Bay Restricted Zone",
                "Kogelberg marine Core",
                "Kogelberg marine Buffer",
            ],
            "mpa_name": ["Betty's Bay MPA", "Walker Bay MPA", "", ""],
            "access_class": [
                "controlled_permit_required",
                "restricted_no_take",
                "restricted_no_take",
                "controlled_permit_required",
            ],
        },
        geometry=[box(0, 0, 1, 1)] * 4,
        crs="EPSG:4326",
    )
    biosphere = gpd.GeoDataFrame(
        {
            "zone_name": ["Kogelberg Core (Marine)", "Kogelberg Buffer (Marine)"],
            "zone_type": ["Core", "Buffer"],
            "ecosystem": ["marine", "marine"],
        },
        geometry=[box(2, 2, 3, 3), box(4, 4, 5, 5)],
        crs="EPSG:4326",
    )
    reference = gpd.GeoDataFrame(
        {
            "reference_type": ["court_ordered_closure"],
            "dataset_name": ["Legal closure reference"],
            "notes": [""],
        },
        geometry=[box(6, 6, 7, 7)],
        crs="EPSG:4326",
    )
    marine_access, biosphere_ctx, reference_out = prepare_aoi_plot_layers(marine, biosphere, reference)

    assert len(marine_access) == 1
    assert marine_access.iloc[0]["zone_name"] == "Walker Bay Restricted Zone"
    assert not biosphere_ctx.empty
    assert STYLE_KOGELBERG_CORE in biosphere_ctx["style_key"].values
    assert STYLE_KOGELBERG_BUFFER in biosphere_ctx["style_key"].values
    assert STYLE_MPA_BOUNDARY in reference_out["style_key"].values
    assert STYLE_LEGAL_CLOSURE in reference_out["style_key"].values
    assert "Betty" not in marine_access["zone_name"].astype(str).values
