"""Tests for map_points.py."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely

import map_points


def test_dataset_comes_from_whole_feature_source() -> None:
    # The height came from another dataset; the outline from OSM
    sources = np.array(
        [
            {"property": "/height", "dataset": "Other"},
            {"property": "", "dataset": "OpenStreetMap"},
        ]
    )
    assert map_points.whole_feature_dataset(sources) == "OpenStreetMap"


def test_flatgeobuf_carries_the_map_properties(tmp_path: Path) -> None:
    points = gpd.GeoDataFrame(
        {
            "id": ["id0"],
            "sources": [np.array([{"property": "", "dataset": "OpenStreetMap"}])],
            "geometry_type": ["line"],
            "category": ["road"],
            "name": ["Main"],
        },
        geometry=[shapely.Point(73.5, 61.5)],
        crs="EPSG:4326",
    )
    path = tmp_path / "points.fgb"
    map_points.map_points(points).to_file(
        path, driver="FlatGeobuf", engine="pyogrio", SPATIAL_INDEX="YES"
    )
    result = gpd.read_file(path, engine="pyogrio")
    assert result.drop(columns="geometry").to_dict("records") == [
        {"name": "Main", "id": "id0", "dataset": "OpenStreetMap", "category": "road"}
    ]
    assert result.geometry[0].equals(shapely.Point(73.5, 61.5))
