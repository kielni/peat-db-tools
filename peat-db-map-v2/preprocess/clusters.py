"""Statically build supercluster-style point clusters with peat counts.

Clusters follow mapbox/supercluster, as v1's shared/clustering.py does:
hierarchical greedy clustering in Web Mercator pixel space, built from the
highest zoom down so clusters nest across zooms. Each cluster also counts
its peat cores.
"""

import logging
import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from preprocess.util import size_text

log = logging.getLogger(__name__)

# MapTiler SDK draws the world 512 px wide at zoom 0.
TILE_PX = 512
# Web Mercator stops at this latitude.
MAX_LAT = 85.05112878


def project(lon: np.ndarray, lat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Project lon/lat to Web Mercator world coordinates in [0, 1].

    ``x`` grows east and ``y`` grows south, as in map pixel coordinates.
    """
    lat_rad = np.radians(np.clip(lat, -MAX_LAT, MAX_LAT))
    x = lon / 360 + 0.5
    y = 0.5 - np.log(np.tan(np.pi / 4 + lat_rad / 2)) / (2 * np.pi)
    return x, y


def unproject(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Convert Web Mercator world coordinates back to lon/lat."""
    lon = (x - 0.5) * 360
    lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * y))))
    return lon, lat


def merge_clusters(x: np.ndarray, y: np.ndarray, radius: float) -> np.ndarray:
    """Group clusters within ``radius`` of each other, Supercluster style.

    Visit clusters in input order. Each unvisited cluster absorbs every
    unvisited cluster within ``radius`` (in world units). Return
    ``parent``: for each input cluster, the index of the merged cluster it
    joined, with merged clusters numbered in visit order.
    """
    tree = cKDTree(np.column_stack([x, y]))
    visited = np.zeros(len(x), dtype=bool)
    parent = np.empty(len(x), dtype=int)
    merged_count = 0
    for i in range(len(x)):
        if visited[i]:
            continue
        # Query one cluster at a time: a batch query would build neighbor
        # lists that grow with the square of a dense group's size.
        neighbors = np.array(tree.query_ball_point([x[i], y[i]], radius))
        members = neighbors[~visited[neighbors]]
        visited[members] = True
        parent[members] = merged_count
        merged_count += 1
    return parent


def build_clusters(cores: pd.DataFrame) -> gpd.GeoDataFrame:
    """Return clusters for every zoom below ``CLUSTER_MAX_ZOOM``.

    The frame has one row per cluster per zoom:

    - ``zoom``: the zoom the cluster belongs to
    - ``geometry``: the cluster's center point
    - ``count``, ``peat_count``, ``non_peat_count``: its cores, in all and
      by class
    - ``west``, ``south``, ``east``, ``north``: the box around its cores,
      which the map zooms to when the cluster is clicked

    Each core starts as a cluster of count 1, with a peat count of 1 if its
    ``peat`` is true. Working down from ``CLUSTER_MAX_ZOOM - 1`` to 0, merge
    the previous zoom's clusters within ``CLUSTER_RADIUS_PX``, so clusters
    nest across zooms. A merged cluster sits at the count-weighted centroid
    of its members, adds up their counts and covers their boxes.

    Rows sort by zoom, then along a Hilbert curve, so nearby clusters sit
    together.
    """
    max_zoom = int(os.environ["CLUSTER_MAX_ZOOM"])
    radius_px = int(os.environ["CLUSTER_RADIUS_PX"])
    lon = cores["lon"].to_numpy()
    lat = cores["lat"].to_numpy()
    x, y = project(lon, lat)
    clusters = pd.DataFrame(
        {
            "x": x,
            "y": y,
            "count": 1,
            "peat_count": cores["peat"].to_numpy().astype(int),
            "west": lon,
            "south": lat,
            "east": lon,
            "north": lat,
        }
    )
    levels: list[gpd.GeoDataFrame] = []
    for zoom in range(max_zoom - 1, -1, -1):
        radius = radius_px / (TILE_PX * 2**zoom)
        parent = merge_clusters(
            clusters["x"].to_numpy(), clusters["y"].to_numpy(), radius
        )
        # Weight positions by count, so the sums divided by the total count
        # give count-weighted centroids.
        weighted = clusters.assign(
            x=clusters["x"] * clusters["count"], y=clusters["y"] * clusters["count"]
        )
        clusters = weighted.groupby(parent).agg(
            x=("x", "sum"),
            y=("y", "sum"),
            count=("count", "sum"),
            peat_count=("peat_count", "sum"),
            west=("west", "min"),
            south=("south", "min"),
            east=("east", "max"),
            north=("north", "max"),
        )
        clusters["x"] /= clusters["count"]
        clusters["y"] /= clusters["count"]
        center_lon, center_lat = unproject(clusters["x"], clusters["y"])
        level = gpd.GeoDataFrame(
            {
                "zoom": zoom,
                "count": clusters["count"],
                "peat_count": clusters["peat_count"],
                "non_peat_count": clusters["count"] - clusters["peat_count"],
                "west": clusters["west"],
                "south": clusters["south"],
                "east": clusters["east"],
                "north": clusters["north"],
            },
            geometry=gpd.points_from_xy(center_lon, center_lat),
            crs="EPSG:4326",
        )
        levels.append(level.iloc[np.argsort(level.hilbert_distance(), kind="stable")])
        log.info(
            f"Zoom {zoom}: {len(clusters):,} clusters, largest "
            f"{clusters['count'].max():,} cores, "
            f"{int(clusters['peat_count'].sum()):,} peat cores"
        )
    return pd.concat(levels[::-1], ignore_index=True)


def write_clusters(cores: pd.DataFrame, path: Path) -> None:
    """Write the clusters from ``build_clusters`` to a parquet file."""
    clusters = build_clusters(cores)
    clusters.to_parquet(path, write_covering_bbox=True)
    log.info(f"Wrote {len(clusters):,} clusters to {path} ({size_text(path)})")
