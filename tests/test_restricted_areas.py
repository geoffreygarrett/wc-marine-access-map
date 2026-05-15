import geopandas as gpd
from shapely.geometry import box

from marine_zones.restricted_areas import normalize_kogelberg_marine_enclosures


def test_kogelberg_marine_core_classified_restricted():
    gdf = gpd.GeoDataFrame(
        {
            "BIOKG_ZONE": ["Core", "Buffer"],
            "ECOSYSTEM": ["Marine", "Marine"],
        },
        geometry=[box(0, 0, 1, 1), box(2, 2, 3, 3)],
        crs="EPSG:4326",
    )
    out = normalize_kogelberg_marine_enclosures(gdf, "test", "Kogelberg")
    assert len(out) == 2
    core = out[out["zone_name"].str.contains("Core")]
    assert core.iloc[0]["access_class"] == "restricted_no_take"
