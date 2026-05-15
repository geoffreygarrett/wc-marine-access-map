import geopandas as gpd
from shapely.geometry import Point

from marine_zones.normalize import ACCESS_COLUMNS, MARINE_COLUMNS, validate_schema


def test_validate_marine_schema_passes():
    gdf = gpd.GeoDataFrame(
        {
            "source": ["x"],
            "source_date": [None],
            "dataset_name": ["y"],
            "zone_name": [None],
            "mpa_name": [None],
            "legal_status": [None],
            "activity_summary": [None],
            "access_class": ["unknown_verify"],
            "confidence": ["low"],
            "notes": [None],
            "zone_tier": ["Zone"],
            "legend_label": ["Test zone"],
            "legend_note": [None],
        },
        geometry=[Point(0, 0)],
        crs="EPSG:4326",
    )
    validate_schema(gdf, MARINE_COLUMNS, "Marine")


def test_validate_access_schema_passes():
    gdf = gpd.GeoDataFrame(
        {
            "source": ["x"],
            "name": ["n"],
            "type": ["unknown"],
            "municipality": [None],
            "status": [None],
            "notes": [None],
        },
        geometry=[Point(0, 0)],
        crs="EPSG:4326",
    )
    validate_schema(gdf, ACCESS_COLUMNS, "Access")
