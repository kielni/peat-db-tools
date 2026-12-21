"""Tests for points.py on small in-memory feature tables."""

import geopandas as gpd
import numpy as np
import pyarrow as pa
import shapely

import points

# Around Surgut, inside the test bounding box
BOUNDING_BOX = (73.0, 61.0, 74.0, 62.0)
CENTER = shapely.Point(73.5, 61.5)


def projected_center() -> shapely.Point:
    """Return CENTER in the projected CRS, in meters."""
    series = gpd.GeoSeries([CENTER], crs=points.LONLAT_CRS)
    return series.to_crs(points.PROJECTED_CRS).iloc[0]


def east_line(length_m: float) -> shapely.LineString:
    """Return a straight line of ``length_m`` meters from CENTER, in lon/lat."""
    start = projected_center()
    line = shapely.LineString([(start.x, start.y), (start.x + length_m, start.y)])
    series = gpd.GeoSeries([line], crs=points.PROJECTED_CRS)
    return series.to_crs(points.LONLAT_CRS).iloc[0]


def feature_table(geometries: list, categories: list[str]) -> pa.Table:
    """Build a features table with the columns points.py reads."""
    rows = len(geometries)
    return pa.table(
        {
            "id": [f"id{n}" for n in range(rows)],
            "sources": [[{"dataset": "OpenStreetMap"}]] * rows,
            "names": [{"primary": f"name{n}"} for n in range(rows)],
            "category": categories,
            "geometry": shapely.to_wkb(geometries).tolist(),
        }
    )


def spacing_m(table: pa.Table) -> np.ndarray:
    """Return the distances in meters between consecutive points."""
    geometries = shapely.from_wkb(table["geometry"].to_numpy())
    series = gpd.GeoSeries(geometries, crs=points.LONLAT_CRS)
    projected = series.to_crs(points.PROJECTED_CRS).to_numpy()
    return shapely.distance(projected[:-1], projected[1:])


def test_25_km_line_gives_three_points() -> None:
    features = feature_table([east_line(25_000)], ["road"])
    result = points.build_points(features, BOUNDING_BOX)
    assert result.num_rows == 3
    np.testing.assert_allclose(spacing_m(result), 25_000 / 3, rtol=1e-6)
    assert result["geometry_type"].to_pylist() == ["line"] * 3


def test_3_km_line_gives_one_point_at_middle() -> None:
    line = east_line(3_000)
    features = feature_table([line], ["road"])
    result = points.build_points(features, BOUNDING_BOX)
    assert result.num_rows == 1
    point = shapely.from_wkb(result["geometry"][0].as_py())
    middle = gpd.GeoSeries([line], crs=points.LONLAT_CRS).to_crs(points.PROJECTED_CRS)
    expected = shapely.line_interpolate_point(middle.iloc[0], 0.5, normalized=True)
    actual = (
        gpd.GeoSeries([point], crs=points.LONLAT_CRS)
        .to_crs(points.PROJECTED_CRS)
        .iloc[0]
    )
    assert actual.distance(expected) < 1


def test_c_shaped_polygon_point_lies_inside() -> None:
    # A C shape whose centroid falls in the open middle
    c_shape = shapely.Polygon(
        [
            (73.1, 61.1),
            (73.9, 61.1),
            (73.9, 61.3),
            (73.3, 61.3),
            (73.3, 61.7),
            (73.9, 61.7),
            (73.9, 61.9),
            (73.1, 61.9),
        ]
    )
    assert not c_shape.contains(c_shape.centroid)
    result = points.build_points(feature_table([c_shape], ["water"]), BOUNDING_BOX)
    point = shapely.from_wkb(result["geometry"][0].as_py())
    assert c_shape.contains(point)
    assert result["geometry_type"].to_pylist() == ["polygon"]


def test_point_kept_and_outside_point_dropped() -> None:
    outside = shapely.Point(80.0, 61.5)
    features = feature_table([CENTER, outside], ["water", "water"])
    result = points.build_points(features, BOUNDING_BOX)
    assert result["id"].to_pylist() == ["id0"]
    assert shapely.from_wkb(result["geometry"][0].as_py()).equals(CENTER)


def test_points_keep_feature_order_and_columns() -> None:
    features = feature_table(
        [east_line(25_000), CENTER, shapely.box(73.1, 61.1, 73.2, 61.2)],
        ["road", "water", "building"],
    )
    result = points.build_points(features, BOUNDING_BOX)
    assert result["id"].to_pylist() == ["id0"] * 3 + ["id1", "id2"]
    assert result.column_names == [
        "id",
        "sources",
        "geometry_type",
        "category",
        "name",
        "geometry",
    ]
    assert result["name"].to_pylist()[3:] == ["name1", "name2"]


def test_polygon_point_is_farthest_from_edge() -> None:
    # A square with a long thin arm: the deepest point is the square's center
    square = gpd.GeoSeries([shapely.box(0, 0, 1_000, 1_000)], crs=points.PROJECTED_CRS)
    arm = gpd.GeoSeries([shapely.box(1_000, 450, 5_000, 550)], crs=points.PROJECTED_CRS)
    shape_m = square.union(arm).translate(*projected_center().coords[0])
    shape = shape_m.to_crs(points.LONLAT_CRS)
    result = points.deepest_points(shape).to_crs(points.PROJECTED_CRS)
    center = square.translate(*projected_center().coords[0]).centroid
    assert result.distance(center).iloc[0] < 10


def test_multipolygon_point_lies_in_larger_part() -> None:
    small = shapely.box(73.10, 61.10, 73.11, 61.11)
    large = shapely.box(73.50, 61.50, 73.60, 61.60)
    result = points.build_points(
        feature_table([shapely.MultiPolygon([small, large])], ["water"]),
        BOUNDING_BOX,
    )
    assert large.contains(shapely.from_wkb(result["geometry"][0].as_py()))
