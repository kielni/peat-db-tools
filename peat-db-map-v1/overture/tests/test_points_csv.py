"""Tests for points_csv.py."""

import geopandas as gpd
import numpy as np
import shapely

import points_csv


def test_table_has_plain_columns_and_coordinates() -> None:
    points = gpd.GeoDataFrame(
        {
            "id": ["id0"],
            "sources": [np.array([{"property": "", "dataset": "OpenStreetMap"}])],
            "geometry_type": ["polygon"],
            "category": ["water"],
            "name": ["Lake"],
        },
        geometry=[shapely.Point(73.5, 61.5)],
        crs="EPSG:4326",
    )
    table = points_csv.points_table(points)
    assert table.to_dict("records") == [
        {
            "id": "id0",
            "category": "water",
            "geometry_type": "polygon",
            "name": "Lake",
            "dataset": "OpenStreetMap",
            "lon": 73.5,
            "lat": 61.5,
        }
    ]
