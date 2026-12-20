"""Build the map's clusters for the zooms below the switch zoom.

Reads points.parquet from the data directory and writes clusters.json next
to it (plan step 8): one GeoJSON point per cluster for each zoom from
``--first-zoom`` up to ``--switch-zoom`` - 1, with ``zoom``, ``category``
and ``count``. Clusters of two or more points also carry ``west``,
``south``, ``east`` and ``north``, the bounds of their points, which the
map zooms to on click. From the switch zoom up, the map reads points from
points.fgb and clusters them itself.

Each category is clustered on its own, so turning a category off on the
map removes its clusters too.

Usage: python prebuilt_clusters.py DATA_DIR --first-zoom 8 --switch-zoom 11
    --radius-pixels 50
"""

import argparse
import json
import logging
from pathlib import Path

import geopandas as gpd

from clustering import Level, build_clusters

log = logging.getLogger(__name__)


def cluster_features(category: str, levels: list[Level], first_zoom: int) -> list[dict]:
    """Return GeoJSON features for one category's clusters from ``first_zoom`` up.

    Coordinates and bounds use 4 decimal places, about 11 m, finer than a
    pixel (about 76 m at the equator) at zoom 10, as in peat-db-map-v1.
    """
    features: list[dict] = []
    for zoom, level in enumerate(levels[first_zoom:], start=first_zoom):
        for lon, lat, count, west, south, east, north in zip(
            level.lon.tolist(),
            level.lat.tolist(),
            level.count.tolist(),
            level.west.tolist(),
            level.south.tolist(),
            level.east.tolist(),
            level.north.tolist(),
        ):
            properties = {"zoom": zoom, "category": category, "count": count}
            if count > 1:
                properties.update(
                    west=round(west, 4),
                    south=round(south, 4),
                    east=round(east, 4),
                    north=round(north, 4),
                )
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [round(lon, 4), round(lat, 4)],
                    },
                    "properties": properties,
                }
            )
    return features


def main() -> None:
    """Build clusters.json from points.parquet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--first-zoom", type=int, required=True)
    parser.add_argument("--switch-zoom", type=int, required=True)
    parser.add_argument("--radius-pixels", type=int, required=True)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    points = gpd.read_parquet(args.data_dir / "points.parquet")
    features: list[dict] = []
    for category, group in points.groupby("category"):
        log.info(f"{category}: {len(group):,} points")
        levels = build_clusters(
            group.geometry.x.to_numpy(),
            group.geometry.y.to_numpy(),
            args.switch_zoom,
            args.radius_pixels,
        )
        features.extend(cluster_features(category, levels, args.first_zoom))

    output_path = args.data_dir / "clusters.json"
    collection = {"type": "FeatureCollection", "features": features}
    output_path.write_text(json.dumps(collection, separators=(",", ":")))
    size_mb = output_path.stat().st_size / 1_000_000
    log.info(f"Wrote {len(features):,} clusters to {output_path} ({size_mb:,.1f} MB)")


if __name__ == "__main__":
    main()
