"""Turn each selected Overture feature into one or more points.

Reads features.parquet from the data directory and writes points.parquet
next to it (plan step 5):

- point: kept as is
- polygon or multipolygon: the point inside it farthest from its edge
- line or multiline: about one point every 10 km, at the middle of equal
  stretches, measured in meters in EPSG:3576

Points outside the bounding box are dropped.

Usage: python points.py DATA_DIR --bounding-box WEST,SOUTH,EAST,NORTH
"""

import argparse
import json
import logging
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import shapely

log = logging.getLogger(__name__)

# WGS 84 / North Pole LAEA Russia: meters across the whole box
PROJECTED_CRS = "EPSG:3576"
LONLAT_CRS = "EPSG:4326"

# Overture geometry type -> the kind recorded in geometry_type
GEOMETRY_KINDS = {
    "Point": "point",
    "MultiPoint": "point",
    "LineString": "line",
    "MultiLineString": "line",
    "Polygon": "polygon",
    "MultiPolygon": "polygon",
}


def parse_bounding_box(text: str) -> tuple[float, float, float, float]:
    """Parse ``west,south,east,north`` into four floats."""
    west, south, east, north = (float(part) for part in text.split(","))
    return west, south, east, north


def sample_lines(lines: gpd.GeoSeries) -> tuple[np.ndarray, gpd.GeoSeries]:
    """Place about one point every 10 km along each line.

    A line of length L gets ``n = max(1, round(L / 10 km))`` points, at the
    middle of ``n`` equal stretches. Returns, for each point, the position of
    its line in ``lines``, and the points in longitude and latitude.
    """
    projected = lines.to_crs(PROJECTED_CRS)
    # 10,000 m between points
    counts = np.maximum(1, np.round(projected.length.to_numpy() / 10_000))
    counts = counts.astype(int)
    line_positions = np.repeat(np.arange(len(lines)), counts)
    # Position of each point within its line: 0, 1, ... n - 1
    starts = np.repeat(np.cumsum(counts) - counts, counts)
    steps = np.arange(counts.sum()) - starts
    fractions = (steps + 0.5) / counts[line_positions]
    points = shapely.line_interpolate_point(
        projected.to_numpy()[line_positions], fractions, normalized=True
    )
    lonlat = gpd.GeoSeries(points, crs=PROJECTED_CRS).to_crs(LONLAT_CRS)
    return line_positions, lonlat


def deepest_points(polygons: gpd.GeoSeries) -> gpd.GeoSeries:
    """Return the point farthest from the edge of each polygon.

    That is the center of the largest circle that fits inside, found in
    meters (EPSG:3576) so east-west and north-south distances count the same.
    """
    projected = polygons.to_crs(PROJECTED_CRS)
    # A line from the circle's center to the nearest point on the edge
    radii = shapely.maximum_inscribed_circle(projected.to_numpy())
    centers = shapely.get_point(radii, 0)
    return gpd.GeoSeries(centers, crs=PROJECTED_CRS).to_crs(LONLAT_CRS)


def build_points(
    features: pa.Table, bounding_box: tuple[float, float, float, float]
) -> pa.Table:
    """Return one row per point with the columns plan step 5 lists."""
    geometries = gpd.GeoSeries(
        shapely.from_wkb(features["geometry"].to_numpy()), crs=LONLAT_CRS
    )
    kinds = geometries.geom_type.map(GEOMETRY_KINDS).to_numpy()
    is_point = kinds == "point"
    is_polygon = kinds == "polygon"
    is_line = kinds == "line"

    point_positions = np.flatnonzero(is_point)
    # A point stays as it is; a multipoint keeps one of its points
    point_points = geometries[is_point].representative_point()
    polygon_positions = np.flatnonzero(is_polygon)
    polygon_points = deepest_points(geometries[is_polygon])
    line_positions, line_points = sample_lines(geometries[is_line])
    line_positions = np.flatnonzero(is_line)[line_positions]

    positions = np.concatenate([point_positions, polygon_positions, line_positions])
    points = np.concatenate(
        [point_points.to_numpy(), polygon_points.to_numpy(), line_points.to_numpy()]
    )
    order = np.argsort(positions, kind="stable")
    positions, points = positions[order], points[order]

    west, south, east, north = bounding_box
    x, y = shapely.get_x(points), shapely.get_y(points)
    inside = (x >= west) & (x <= east) & (y >= south) & (y <= north)
    positions, points = positions[inside], points[inside]

    rows = features.take(positions)
    return pa.table(
        {
            "id": rows["id"],
            "sources": rows["sources"],
            "geometry_type": kinds[positions],
            "category": rows["category"],
            "name": pc.struct_field(rows["names"], "primary"),
            "geometry": shapely.to_wkb(points),
        }
    )


def write_points(points: pa.Table, path: Path) -> None:
    """Write the points as GeoParquet with point-only geometry metadata."""
    geo = {
        "version": "1.1.0",
        "primary_column": "geometry",
        "columns": {"geometry": {"encoding": "WKB", "geometry_types": ["Point"]}},
    }
    pq.write_table(points.replace_schema_metadata({b"geo": json.dumps(geo)}), path)


def main() -> None:
    """Build points.parquet from features.parquet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--bounding-box", type=parse_bounding_box, required=True)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    features = pq.read_table(args.data_dir / "features.parquet")
    log.info(f"Read {features.num_rows:,} features")
    points = build_points(features, args.bounding_box)
    counts = points.group_by(["category", "geometry_type"]).aggregate([("id", "count")])
    for row in counts.sort_by("category").to_pylist():
        log.info(
            f"{row['category']} {row['geometry_type']}: {row['id_count']:,} points"
        )

    output_path = args.data_dir / "points.parquet"
    write_points(points, output_path)
    size_mb = output_path.stat().st_size / 1_000_000
    log.info(f"Wrote {points.num_rows:,} points to {output_path} ({size_mb:,.1f} MB)")


if __name__ == "__main__":
    main()
