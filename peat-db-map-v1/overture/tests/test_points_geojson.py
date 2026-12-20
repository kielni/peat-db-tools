"""Tests for points_geojson.py."""

import json
from pathlib import Path

import geopandas as gpd
import pyarrow as pa
import pyarrow.parquet as pq
import shapely

import points_geojson


def test_features_carry_the_map_properties(tmp_path: Path) -> None:
    # Write a points file the way points.py does, with nested sources
    table = pa.table(
        {
            "id": ["id0"],
            "sources": [[{"property": "", "dataset": "OpenStreetMap"}]],
            "geometry_type": ["line"],
            "category": ["road"],
            "name": ["Main"],
            "geometry": [shapely.to_wkb(shapely.Point(73.5, 61.5))],
        }
    )
    geo = {
        "version": "1.1.0",
        "primary_column": "geometry",
        "columns": {"geometry": {"encoding": "WKB", "geometry_types": ["Point"]}},
    }
    path = tmp_path / "points.parquet"
    pq.write_table(table.replace_schema_metadata({b"geo": json.dumps(geo)}), path)

    collection = json.loads(points_geojson.points_geojson(gpd.read_parquet(path)))
    feature = collection["features"][0]
    assert feature["geometry"] == {"type": "Point", "coordinates": [73.5, 61.5]}
    assert feature["properties"] == {
        "name": "Main",
        "id": "id0",
        "dataset": "OpenStreetMap",
        "category": "road",
    }
