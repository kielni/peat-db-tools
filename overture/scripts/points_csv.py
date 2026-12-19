"""Write every point to a CSV file.

Reads points.parquet from the data directory and writes points.csv next to
it (plan step 9), one row per point with the columns ``id``, ``category``,
``geometry_type``, ``name``, ``dataset``, ``lon`` and ``lat``. ``dataset``
is where the feature came from, such as OpenStreetMap; ``lon`` and ``lat``
are WGS 84 degrees.

Usage: python points_csv.py DATA_DIR
"""

import argparse
import logging
from pathlib import Path

import geopandas as gpd
import pandas as pd

from map_points import whole_feature_dataset

log = logging.getLogger(__name__)


def points_table(points: gpd.GeoDataFrame) -> pd.DataFrame:
    """Return the points as plain columns, with coordinates as lon and lat."""
    return pd.DataFrame(
        {
            "id": points["id"],
            "category": points["category"],
            "geometry_type": points["geometry_type"],
            "name": points["name"],
            "dataset": points["sources"].map(whole_feature_dataset),
            "lon": points.geometry.x,
            "lat": points.geometry.y,
        }
    )


def main() -> None:
    """Build points.csv from points.parquet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    points = gpd.read_parquet(args.data_dir / "points.parquet")
    output_path = args.data_dir / "points.csv"
    points_table(points).to_csv(output_path, index=False)
    size_mb = output_path.stat().st_size / 1_000_000
    log.info(f"Wrote {len(points):,} points to {output_path} ({size_mb:,.1f} MB)")


if __name__ == "__main__":
    main()
