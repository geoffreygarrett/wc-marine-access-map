import geopandas as gpd
from shapely.geometry import box

from marine_zones.marine_display import (
    assign_marine_display_fields,
    drop_bettys_bay_sampaz,
    extract_bettys_bay_sampaz,
    legend_entries_from_marine,
)


def test_extract_bettys_bay_sampaz_returns_only_sampaz_mpa():
    marine = gpd.GeoDataFrame(
        {
            "source": ["DFFE EGIS / SAMPAZ", "SANBI / Kogelberg Biosphere Reserve"],
            "dataset_name": ["SAMPAZ April 2022", "Kogelberg marine"],
            "zone_name": ["Betty's Bay Controlled Zone", "Kogelberg marine Core"],
            "mpa_name": ["Betty's Bay Marine Protected Area", "Kogelberg Biosphere Reserve"],
            "legal_status": ["Controlled", "Core"],
            "activity_summary": ["Controlled", "Core"],
            "access_class": ["controlled_permit_required", "restricted_no_take"],
            "confidence": ["medium", "medium"],
            "notes": ["", ""],
        },
        geometry=[box(0, 0, 1, 1), box(2, 2, 3, 3)],
        crs="EPSG:4326",
    )
    extracted = extract_bettys_bay_sampaz(marine)
    assert len(extracted) == 1
    assert "Betty" in extracted.iloc[0]["mpa_name"]


def test_drop_bettys_bay_sampaz_keeps_kogelberg():
    marine = gpd.GeoDataFrame(
        {
            "source": ["DFFE EGIS / SAMPAZ", "SANBI / Kogelberg Biosphere Reserve"],
            "dataset_name": ["SAMPAZ April 2022", "Kogelberg marine biosphere restriction enclosures"],
            "zone_name": ["Betty's Bay Controlled Zone", "Kogelberg marine Core"],
            "mpa_name": ["Betty's Bay Marine Protected Area", "Kogelberg Biosphere Reserve"],
            "legal_status": ["Controlled", "Core (marine biosphere)"],
            "activity_summary": ["Controlled", "Core"],
            "access_class": ["controlled_permit_required", "restricted_no_take"],
            "confidence": ["medium", "medium"],
            "notes": ["", ""],
        },
        geometry=[box(0, 0, 1, 1), box(0, 0, 1, 1)],
        crs="EPSG:4326",
    )
    out = drop_bettys_bay_sampaz(marine)
    assert len(out) == 1
    assert "Kogelberg" in out.iloc[0]["mpa_name"]


def test_assign_marine_display_fields_kogelberg_core_buffer():
    marine = gpd.GeoDataFrame(
        {
            "source": ["SANBI / Kogelberg Biosphere Reserve", "SANBI / Kogelberg Biosphere Reserve"],
            "dataset_name": ["Kogelberg marine", "Kogelberg marine"],
            "zone_name": ["Kogelberg marine Core", "Kogelberg marine Buffer"],
            "mpa_name": ["Kogelberg Biosphere Reserve", "Kogelberg Biosphere Reserve"],
            "legal_status": ["Core (marine biosphere)", "Buffer (marine biosphere)"],
            "activity_summary": ["Core", "Buffer"],
            "access_class": ["restricted_no_take", "controlled_permit_required"],
            "confidence": ["medium", "medium"],
            "notes": ["", ""],
        },
        geometry=[box(0, 0, 1, 1), box(2, 2, 3, 3)],
        crs="EPSG:4326",
    )
    out = assign_marine_display_fields(marine)
    assert "Core" in out.iloc[0]["legend_label"]
    assert "Buffer" in out.iloc[1]["legend_label"]
    entries = legend_entries_from_marine(out, show_all=False)
    assert len(entries) == 2
