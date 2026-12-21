"""Tests for features.py on small in-memory Overture-like tables."""

import json
from pathlib import Path

import geopandas as gpd
import pyarrow as pa
import pyarrow.parquet as pq
import shapely

import features


def overture_table(
    kept: list[str], columns: dict[str, list], geometries: list
) -> pa.Table:
    """Build a table with WKB geometry and GeoParquet metadata, as Overture's.

    Kept columns not given in ``columns`` are all null.
    """
    geometry_types = sorted({geometry.geom_type for geometry in geometries})
    geo = {
        "version": "1.1.0",
        "primary_column": "geometry",
        "columns": {"geometry": {"encoding": "WKB", "geometry_types": geometry_types}},
    }
    rows = len(geometries)
    table = pa.table(
        {
            **{name: [None] * rows for name in kept},
            "id": [f"id{n}" for n in range(rows)],
            "geometry": shapely.to_wkb(geometries).tolist(),
            **columns,
        }
    )
    return table.replace_schema_metadata({b"geo": json.dumps(geo)})


def building_table() -> pa.Table:
    """Return one building, with a column that is not kept."""
    columns = {"subtype": ["residential"], "height": [6.0], "num_floors": [2]}
    return overture_table(features.BUILDING_COLUMNS, columns, [shapely.box(0, 0, 1, 1)])


def segment_table() -> pa.Table:
    """Return a road, a rail and a water (ferry) segment, with a column that is
    not kept.
    """
    columns = {
        "subtype": ["road", "rail", "water"],
        "road_surface": ["paved", None, None],
        "speed_limits": [None, None, None],
    }
    lines = [shapely.LineString([(0, 0), (1, n)]) for n in range(1, 4)]
    return overture_table(features.SEGMENT_COLUMNS, columns, lines)


def water_table() -> pa.Table:
    """Return a lake polygon and a physical (cape) point, with a column that is
    not kept.
    """
    columns = {"subtype": ["lake", "physical"], "wikidata": ["Q1", None]}
    return overture_table(
        features.WATER_COLUMNS, columns, [shapely.box(2, 2, 3, 3), shapely.Point(5, 5)]
    )


def test_segment_categories_follow_subtype() -> None:
    segments = features.select_segments(segment_table())
    assert segments["category"].to_pylist() == ["road", "rail"]


def test_physical_water_dropped() -> None:
    water = features.select_water(water_table())
    assert water["subtype"].to_pylist() == ["lake"]
    assert water["category"].to_pylist() == ["water"]


def test_only_kept_columns_remain() -> None:
    combined = features.combine(
        [
            features.select_buildings(building_table()),
            features.select_segments(segment_table()),
            features.select_water(water_table()),
        ]
    )
    kept = (
        features.BUILDING_COLUMNS
        + features.SEGMENT_COLUMNS
        + features.WATER_COLUMNS
        + ["category"]
    )
    assert set(combined.column_names) == set(kept)


def test_building_row_has_empty_road_surface() -> None:
    combined = features.combine(
        [
            features.select_buildings(building_table()),
            features.select_segments(segment_table()),
        ]
    )
    rows = combined.to_pylist()
    assert rows[0]["category"] == "building"
    assert rows[0]["road_surface"] is None
    assert rows[1]["road_surface"] == "paved"


def test_combined_file_reads_with_geopandas(tmp_path: Path) -> None:
    combined = features.combine(
        [
            features.select_buildings(building_table()),
            features.select_segments(segment_table()),
            features.select_water(water_table()),
        ]
    )
    path = tmp_path / "features.parquet"
    pq.write_table(combined, path)
    frame = gpd.read_parquet(path)
    assert frame.geom_type.tolist() == [
        "Polygon",
        "LineString",
        "LineString",
        "Polygon",
    ]
    geo = json.loads(pq.read_schema(path).metadata[b"geo"])
    assert geo["columns"]["geometry"]["geometry_types"] == [
        "LineString",
        "Point",
        "Polygon",
    ]
