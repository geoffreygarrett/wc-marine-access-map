import geopandas as gpd
from shapely.geometry import Point

from marine_zones.utils import ensure_wgs84


def test_ensure_wgs84_reprojects():
    gdf = gpd.GeoDataFrame({"id": [1]}, geometry=[Point(0, 0)], crs="EPSG:3857")
    out = ensure_wgs84(gdf)
    assert out.crs.to_string() == "EPSG:4326"
