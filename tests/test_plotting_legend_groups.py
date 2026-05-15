import geopandas as gpd
from shapely.geometry import box

from marine_zones.plotting import build_aoi_legend_handles
from marine_zones.render_semantics import (
    LEGEND_GROUP_BIOSPHERE,
    LEGEND_GROUP_MARINE,
    LEGEND_GROUP_REFERENCE,
    STYLE_KOGELBERG_BUFFER,
    STYLE_KOGELBERG_CORE,
    STYLE_LEGAL_CLOSURE,
    STYLE_MPA_BOUNDARY,
)


def test_build_aoi_legend_handles_groups_marine_biosphere_reference():
    marine = gpd.GeoDataFrame(
        {"access_class": ["restricted_no_take"], "legend_label": ["Restricted / no-take"]},
        geometry=[box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    biosphere = gpd.GeoDataFrame(
        {
            "style_key": [STYLE_KOGELBERG_CORE, STYLE_KOGELBERG_BUFFER],
            "legend_label": ["Kogelberg Core Zone", "Kogelberg Buffer Zone"],
        },
        geometry=[box(2, 2, 3, 3), box(4, 4, 5, 5)],
        crs="EPSG:4326",
    )
    reference = gpd.GeoDataFrame(
        {
            "style_key": [STYLE_MPA_BOUNDARY, STYLE_LEGAL_CLOSURE],
            "legend_label": ["Betty's Bay MPA (SAMPAZ)", "Court-ordered closure (digitized reference)"],
        },
        geometry=[box(6, 6, 7, 7), box(8, 8, 9, 9)],
        crs="EPSG:4326",
    )
    handles = build_aoi_legend_handles(
        marine,
        biosphere,
        reference,
        classes=["restricted_no_take"],
        show_all_legend_classes=False,
        include_access=False,
        include_poaching=False,
        include_aoi_boundary=False,
    )
    labels = [h.get_label() for h in handles]
    assert LEGEND_GROUP_MARINE in labels
    assert LEGEND_GROUP_BIOSPHERE in labels
    assert LEGEND_GROUP_REFERENCE in labels
    assert "Kogelberg Buffer Zone" in labels
    assert "Kogelberg Core Zone" in labels
    assert labels.index(LEGEND_GROUP_BIOSPHERE) > labels.index("Restricted / no-take")
    assert labels.index(LEGEND_GROUP_REFERENCE) > labels.index(LEGEND_GROUP_BIOSPHERE)
