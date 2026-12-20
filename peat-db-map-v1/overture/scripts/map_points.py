"""Write the points as FlatGeobuf for the map.

Reads points.parquet from the data directory and writes points.fgb next to
it, with a spatial index (plan step 7): one feature per point with the
properties ``name``, ``id``, ``dataset`` and ``category``. ``dataset`` is
where the feature came from, such as OpenStreetMap.

Usage: python map_points.py DATA_DIR
"""

import argparse
import logging
from pathlib import Path

import geopandas as gpd
import numpy as np

log = logging.getLogger(__name__)


def whole_feature_dataset(sources: np.ndarray) -> str | None:
    """Return the dataset of the source that supplied the whole feature.

    That source has an empty ``property``; others supplied one field, such as
    a building's height. A segment built from several OSM ways has one such
    source per way; this returns the first one's dataset.
    """
    for source in sources:
        if source["property"] == "":
            return source["dataset"]
    return None


def map_points(points: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Return the points with only the properties the map shows."""
    properties = points[["name", "id", "category", "geometry"]].copy()
    properties.insert(2, "dataset", points["sources"].map(whole_feature_dataset))
    return properties


def main() -> None:
    """Build points.fgb from points.parquet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    points = gpd.read_parquet(args.data_dir / "points.parquet")
    output_path = args.data_dir / "points.fgb"
    map_points(points).to_file(
        output_path, driver="FlatGeobuf", engine="pyogrio", SPATIAL_INDEX="YES"
    )
    size_mb = output_path.stat().st_size / 1_000_000
    log.info(f"Wrote {len(points):,} points to {output_path} ({size_mb:,.1f} MB)")


if __name__ == "__main__":
    main()
