"""Supercluster-style point clusters for maps, built ahead of time.

Shared by peat-db-map-v1 and its overture tool. Clusters follow mapbox/supercluster:
hierarchical greedy clustering in Web Mercator pixel space, built from the
highest zoom down so clusters nest across zooms.
"""

import logging
from typing import NamedTuple

import numpy as np
from scipy.spatial import cKDTree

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


class Level(NamedTuple):
    """Clusters at one zoom level.

    Each field is an array with one value per cluster; index ``i`` across
    the fields describes cluster ``i``. Arrays let each step work on a
    whole zoom at once.

    ``west``, ``south``, ``east`` and ``north`` bound each cluster's cores,
    so clicking a cluster zooms the map to fit them. ``single_before``
    marks single cores that were already single at the zoom below, so they
    can be stored only once.
    """

    lon: np.ndarray
    lat: np.ndarray
    count: np.ndarray
    west: np.ndarray
    south: np.ndarray
    east: np.ndarray
    north: np.ndarray
    single_before: np.ndarray


def merge_clusters(
    x: np.ndarray, y: np.ndarray, count: np.ndarray, radius: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Merge clusters within ``radius`` of each other, Supercluster style.

    Visit clusters in input order. Each unvisited cluster absorbs every
    unvisited cluster within ``radius`` (in world units), and the merged
    cluster sits at the count-weighted centroid of its members. Returns
    the merged clusters' ``x``, ``y`` and ``count``, plus ``parent``: the
    index of the merged cluster each input cluster joined.
    """
    tree = cKDTree(np.column_stack([x, y]))
    visited = np.zeros(len(x), dtype=bool)
    parent = np.empty(len(x), dtype=int)
    merged_x: list[float] = []
    merged_y: list[float] = []
    merged_count: list[int] = []
    for i in range(len(x)):
        if visited[i]:
            continue
        # Query one cluster at a time: a batch query would build neighbor
        # lists that grow with the square of a dense group's size.
        neighbors = np.array(tree.query_ball_point([x[i], y[i]], radius))
        members = neighbors[~visited[neighbors]]
        visited[members] = True
        parent[members] = len(merged_count)
        weights = count[members]
        total = int(weights.sum())
        merged_x.append(float(x[members] @ weights) / total)
        merged_y.append(float(y[members] @ weights) / total)
        merged_count.append(total)
    return np.array(merged_x), np.array(merged_y), np.array(merged_count), parent


def build_clusters(
    lon: np.ndarray, lat: np.ndarray, max_zoom: int, radius_px: int
) -> list[Level]:
    """Return clusters for each zoom below ``max_zoom``, indexed by zoom.

    Each core starts as a cluster of count 1. Working down from
    ``max_zoom - 1`` to 0, merge the previous zoom's clusters, so clusters
    nest across zooms: each cluster at zoom ``z`` is made of whole
    clusters from zoom ``z + 1``.

    Bounds: each core starts as its own bounds; a merged cluster's bounds
    span its members' bounds.
    """
    x, y = project(lon, lat)
    count = np.ones(len(x), dtype=int)
    west, south, east, north = lon.copy(), lat.copy(), lon.copy(), lat.copy()
    levels: list[Level] = []
    for zoom in range(max_zoom - 1, -1, -1):
        radius = radius_px / (TILE_PX * 2**zoom)
        merged_x, merged_y, merged_count, parent = merge_clusters(x, y, count, radius)
        size = len(merged_count)
        merged_west = np.full(size, np.inf)
        merged_south = np.full(size, np.inf)
        merged_east = np.full(size, -np.inf)
        merged_north = np.full(size, -np.inf)
        np.minimum.at(merged_west, parent, west)
        np.minimum.at(merged_south, parent, south)
        np.maximum.at(merged_east, parent, east)
        np.maximum.at(merged_north, parent, north)
        if levels:
            # A single core at zoom + 1 whose cluster here is also a single
            # core was already alone at this zoom. Single cores stay alone,
            # at the same position, at every higher zoom, since clusters
            # only split as zoom grows.
            single_before = (count == 1) & (merged_count[parent] == 1)
            levels[-1] = levels[-1]._replace(single_before=single_before)
        x, y, count = merged_x, merged_y, merged_count
        west, south, east, north = merged_west, merged_south, merged_east, merged_north
        # Zoom 0 has no zoom below it, so nothing there was single before.
        levels.append(
            Level(
                *unproject(x, y),
                count,
                west,
                south,
                east,
                north,
                np.zeros(size, bool),
            )
        )
        # Count distribution of clusters of two or more cores; single cores
        # draw as core markers, so they are reported separately.
        multi = count[count > 1]
        low, median, p90, high = (
            np.percentile(multi, [0, 50, 90, 100]) if len(multi) else (0, 0, 0, 0)
        )
        log.info(
            f"Zoom {zoom}: {len(count):,} clusters, {len(count) - len(multi):,} "
            f"single cores. cluster sizes: min {low:,.0f}, "
            f"median {median:,.0f}, p90 {p90:,.0f}, max {high:,.0f}"
        )
    return levels[::-1]
