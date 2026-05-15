import geopandas as gpd
from shapely.geometry import box

from marine_zones.aoi import aoi_display_name
from marine_zones.plotting import (
    build_legend_handles,
    compute_map_extent,
    legend_classes_present,
    north_arrow_axes_coords,
)


def test_aoi_display_name_mapping():
    assert aoi_display_name("false_bay") == "False Bay"
    assert aoi_display_name("pringle_to_hawston") == "Pringle Bay to Hawston"


def test_legend_classes_present_only_includes_existing():
    marine = gpd.GeoDataFrame(
        {"access_class": ["restricted_no_take", "controlled_permit_required"]},
        geometry=[box(0, 0, 1, 1), box(2, 2, 3, 3)],
        crs="EPSG:4326",
    )
    classes = legend_classes_present(marine, show_all=False)
    assert classes == ["restricted_no_take", "controlled_permit_required"]


def test_build_legend_handles_includes_access_marker():
    handles = build_legend_handles(["restricted_no_take"], include_access=True, include_poaching=False)
    assert len(handles) == 2


def test_build_legend_handles_includes_aoi_and_sampaz_reference():
    handles = build_legend_handles(
        [],
        marine=None,
        include_aoi_boundary=True,
        include_sampaz_reference=True,
    )
    labels = [h.get_label() for h in handles]
    assert any("AOI" in label for label in labels)
    assert any("SAMPAZ" in label for label in labels)


def test_build_legend_handles_granular_from_marine():
    marine = gpd.GeoDataFrame(
        {
            "access_class": ["restricted_no_take", "controlled_permit_required"],
            "legend_label": [
                "Kogelberg marine · Core (strict biosphere)",
                "Kogelberg marine · Buffer (biosphere)",
            ],
            "legend_note": ["note a", "note b"],
        },
        geometry=[box(0, 0, 1, 1), box(2, 2, 3, 3)],
        crs="EPSG:4326",
    )
    handles = build_legend_handles([], marine=marine)
    labels = [h.get_label() for h in handles]
    assert any("Core" in label for label in labels)
    assert any("Buffer" in label for label in labels)


def test_north_arrow_moves_when_legend_is_upper_right():
    x, y_tail, y_head, _ = north_arrow_axes_coords("upper right")
    assert y_tail < 0.25
    _, y_tail_default, _, _ = north_arrow_axes_coords("upper left")
    assert y_tail_default > 0.8
    assert x == 0.94


def test_compute_map_extent_applies_padding():
    layer = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs="EPSG:3857")
    fallback = gpd.GeoDataFrame(geometry=[box(0, 0, 1, 1)], crs="EPSG:3857")
    extent = compute_map_extent([layer], fallback=fallback, pad_ratio=0.1)
    assert extent[0] < 0
    assert extent[2] > 10
