from marine_zones.sources import build_arcgis_query_url


def test_arcgis_query_url_builds_query_endpoint():
    url = build_arcgis_query_url("https://example.com/arcgis/rest/services/Test/MapServer/0", offset=4000, limit=2000)
    assert "/query?" in url
    assert "where=1%3D1" in url
    assert "resultOffset=4000" in url
    assert "resultRecordCount=2000" in url
    assert "f=geojson" in url
