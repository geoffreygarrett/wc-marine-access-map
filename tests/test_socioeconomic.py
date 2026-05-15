import geopandas as gpd
import pandas as pd
from shapely.geometry import Polygon

from marine_zones.socioeconomic import build_socioeconomic_gdf


def test_socioeconomic_fallback_metric_null_when_missing():
    geom = gpd.GeoDataFrame(
        {"WARD_ID": ["1"], "WARD_NAME": ["Ward One"]},
        geometry=[Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])],
        crs="EPSG:4326",
    )
    table = pd.DataFrame({"geo_code": ["1"], "working_age_share": [62.0]})
    out = build_socioeconomic_gdf(
        geometry_gdf=geom,
        table_df=table,
        join_key_geo="WARD_ID",
        join_key_table="geo_code",
        metric_candidates=["unemployment_rate", "municipality_unemployment_rate"],
        metric_unit="percent",
        source="test_source",
        source_year=None,
    )
    assert out.iloc[0]["metric_name"] == "unemployment_rate"
    assert pd.isna(out.iloc[0]["metric_value"])
    assert "fallback" in out.iloc[0]["notes"].lower() or "no unemployment" in out.iloc[0]["notes"].lower()
