"""Write the points as GeoJSON for the map.

Reads points.parquet from the data directory and writes points.geojson next
to it: one feature per point with the properties ``name``, ``id``,
``dataset`` and ``category`` (plan step 7). ``dataset`` is where the
feature came from, such as OpenStreetMap.

Usage: python points_geojson.py DATA_DIR
"""

import argparse
import logging
from pathlib import Path

import geopandas as gpd

from map_points import map_points

log = logging.getLogger(__name__)


def points_geojson(points: gpd.GeoDataFrame) -> str:
    """Return the points as a GeoJSON FeatureCollection string."""
    return map_points(points).to_json(drop_id=True)


def main() -> None:
    """Build points.geojson from points.parquet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    points = gpd.read_parquet(args.data_dir / "points.parquet")
    output_path = args.data_dir / "points.geojson"
    output_path.write_text(points_geojson(points))
    size_mb = output_path.stat().st_size / 1_000_000
    log.info(f"Wrote {len(points):,} points to {output_path} ({size_mb:,.1f} MB)")


if __name__ == "__main__":
    main()
