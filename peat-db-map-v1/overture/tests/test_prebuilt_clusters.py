"""Tests for prebuilt_clusters.py."""

import numpy as np

import prebuilt_clusters
from clustering import build_clusters


def test_features_cover_first_zoom_up_to_switch() -> None:
    # A close pair and a far point, around Surgut
    lon = np.array([73.50, 73.501, 73.9])
    lat = np.array([61.50, 61.501, 61.9])
    levels = build_clusters(lon, lat, max_zoom=11, radius_px=50)
    features = prebuilt_clusters.cluster_features("water", levels, first_zoom=8)
    assert sorted({f["properties"]["zoom"] for f in features}) == [8, 9, 10]
    for zoom in (8, 9, 10):
        at_zoom = [f["properties"] for f in features if f["properties"]["zoom"] == zoom]
        assert sum(p["count"] for p in at_zoom) == 3
        assert {p["category"] for p in at_zoom} == {"water"}


def test_only_multi_point_clusters_carry_bounds() -> None:
    lon = np.array([73.50, 73.501, 73.9])
    lat = np.array([61.50, 61.501, 61.9])
    levels = build_clusters(lon, lat, max_zoom=11, radius_px=50)
    features = prebuilt_clusters.cluster_features("road", levels, first_zoom=10)
    by_count = {f["properties"]["count"]: f["properties"] for f in features}
    assert by_count[2]["west"] == 73.5 and by_count[2]["east"] == 73.501
    assert "west" not in by_count[1]
