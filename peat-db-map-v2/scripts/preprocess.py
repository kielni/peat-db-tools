"""Convert a Peat-DBase database into the files the v2 web map reads.

Read Peat_DBase.csv and write

- cores.parquet: core points with ``core_id``, ``peat`` and
  ``flagged_from_investigation``, which the API returns by viewport
- clusters.parquet: clusters with peat counts for zooms below
  ``CLUSTER_MAX_ZOOM``, which the API returns one zoom at a time
- datasets.json: the ``original_dataset`` names, which cards show as the
  citation
- cards/<n>.json: card rows for cores ``n * CHUNK_SIZE`` and up, with
  location group fields added

CHUNK_SIZE, CLUSTER_MAX_ZOOM and CLUSTER_RADIUS_PX come from the environment

Usage: python preprocess.py DBASE_DIR OUTPUT_DIR
"""

import argparse
import json
import logging
import os
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from peat_clusters import build_clusters

log = logging.getLogger(__name__)

# depth_cm value for peat confirmed with no depth reported.
DEPTH_NOT_REPORTED = -9999


def size_text(path: Path) -> str:
    """Return the size of a file, or the total of files in a directory."""
    if path.is_dir():
        size = sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
    else:
        size = path.stat().st_size
    if size < 1_000_000:
        return f"{size / 1_000:,.1f} KB"
    return f"{size / 1_000_000:,.1f} MB"


def read_cores(path: Path) -> gpd.GeoDataFrame:
    """Read the CSV and return rows with valid coordinates as points.

    Convert ``lat`` and ``lon`` to numeric.
    Drop rows with missing or out-of-range coordinates.
    Use  ``original_dataset``, ``original_entry_num`` as a key
    # TODO: not unique; last row read wins
    """
    log.info(f"Reading {path} ({size_text(path)})")
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    log.info(f"Read {len(df):,} rows, {len(df.columns)} fields")

    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    valid = df["lat"].between(-90, 90) & df["lon"].between(-180, 180)
    invalid_count = int((~valid).sum())
    if invalid_count:
        log.warning(f"Dropping {invalid_count:,} rows with invalid lat/lon")
        df = df[valid]

    unique = df.drop_duplicates(["original_dataset", "original_entry_num"], keep="last")
    log.info(
        f"Dropped {len(df) - len(unique):,} rows that repeat an earlier "
        f"original_dataset and original_entry_num; kept {len(unique):,} rows"
    )
    return gpd.GeoDataFrame(
        unique.reset_index(drop=True),
        geometry=gpd.points_from_xy(unique["lon"], unique["lat"]),
        crs="EPSG:4326",
    )


def add_card_values(rows: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add the values for markers and card.

    - ``peat``: true unless ``depth_cm`` is 0 (a survey that found no peat)
    - ``depth_cm``: replaced by a number, or "n/a" for -9999 (peat with no
      depth reported)
    - ``sample_date``: ``yyyy``, ``yyyy-mm`` or ``yyyy-mm-dd``, whichever
      parts are filled, or ``None``
    - ``flagged_from_investigation``: a boolean
    """
    rows = rows.copy()
    depth_cm = pd.to_numeric(rows["depth_cm"], errors="coerce")
    rows["peat"] = depth_cm != 0
    rows["depth_cm"] = pd.Series(
        ["n/a" if d == DEPTH_NOT_REPORTED else d for d in depth_cm],
        index=rows.index,
        dtype=object,
    ).where(depth_cm.notna(), None)

    date_parts = [
        pd.to_numeric(rows[f"sample_{part}"], errors="coerce").astype("Int64")
        for part in ("year", "month", "day")
    ]
    dates: list[str | None] = []
    for year, month, day in zip(*date_parts, strict=True):
        if year is pd.NA:
            dates.append(None)
        elif month is pd.NA:
            dates.append(f"{year:04d}")
        elif day is pd.NA:
            dates.append(f"{year:04d}-{month:02d}")
        else:
            dates.append(f"{year:04d}-{month:02d}-{day:02d}")
    rows["sample_date"] = pd.Series(dates, index=rows.index, dtype=object)

    rows["flagged_from_investigation"] = rows["flagged_from_investigation"] == "True"
    log.info(
        f"{int(rows['peat'].sum()):,} peat cores, {int((~rows['peat']).sum()):,} "
        f"non-peat cores, {int(rows['flagged_from_investigation'].sum()):,} flagged"
    )
    return rows


def sort_cores(cores: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Sort cores along a Hilbert curve and number them with ``core_id``.

    Ties in Hilbert distance sort by location (identical coordinates), so
    cores at the same coordinates get consecutive ``core_id``s.
    """
    keys = pd.DataFrame(
        {
            "distance": cores.hilbert_distance(),
            "location": cores.groupby(["lat", "lon"]).ngroup(),
        }
    )
    order = keys.sort_values(["distance", "location"], kind="stable").index
    sorted_cores = cores.loc[order].reset_index(drop=True)
    sorted_cores.insert(0, "core_id", np.arange(len(sorted_cores)))
    log.info(f"Sorted {len(sorted_cores):,} cores by Hilbert distance")
    return sorted_cores


def value_range(values: pd.Series) -> list | None:
    """Return ``[min, max]`` of the values, or ``None`` if there are none."""
    values = values.dropna()
    if values.empty:
        return None
    return [values.min(), values.max()]


def add_location_groups(cores: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add location group fields to cores that share coordinates.

    Each core in a group of two or more gets ``location_first`` (the
    group's first ``core_id``) and ``location_count``. The group's first
    core also gets ``location_summary``: its datasets and its depth and
    sample date ranges. Cores alone at their location get ``None``.
    """
    groups = cores.groupby(["lat", "lon"])["core_id"]
    first = groups.transform("min")
    count = groups.transform("size")

    shared = count > 1
    cores = cores.copy()
    # Object dtype keeps None; a plain list of ints and None becomes floats.
    cores["location_first"] = pd.Series(
        [int(f) if s else None for f, s in zip(first, shared, strict=True)],
        index=cores.index,
        dtype=object,
    )
    cores["location_count"] = pd.Series(
        [int(c) if s else None for c, s in zip(count, shared, strict=True)],
        index=cores.index,
        dtype=object,
    )
    summaries: list[dict | None] = [None] * len(cores)
    depth_cm = pd.to_numeric(cores["depth_cm"], errors="coerce").astype(float)
    for _, group in cores[shared].groupby(["lat", "lon"]):
        summaries[int(group["core_id"].min())] = {
            "datasets": sorted(int(d) for d in group["dataset"].unique()),
            "depth_cm": value_range(depth_cm[group.index]),
            "sample_date": value_range(group["sample_date"]),
        }
    cores["location_summary"] = summaries
    group_count = int((shared & (cores["core_id"] == first)).sum())
    log.info(f"{int(shared.sum()):,} cores share a location in {group_count:,} groups")
    return cores


def write_cores(cores: gpd.GeoDataFrame, path: Path) -> None:
    """Write core points with the map fields.

    Rows are in ``core_id`` (Hilbert) order in 5,000-row groups, with a
    bounding box column so the API can read only the groups in a viewport.
    """
    markers = cores[["core_id", "peat", "flagged_from_investigation", "geometry"]]
    markers.to_parquet(path, write_covering_bbox=True, row_group_size=5_000)
    log.info(f"Wrote {len(markers):,} cores to {path} ({size_text(path)})")


def write_json(data: list, path: Path) -> None:
    """Write compact JSON."""
    with path.open("w") as f:
        json.dump(data, f, separators=(",", ":"))


def write_cards(cores: pd.DataFrame, out_dir: Path) -> None:
    """Write the cards to files of ``CHUNK_SIZE`` cores each, in core_id order.

    Fields set to ``None`` are left out of a card.
    """
    cards = cores[
        [
            "core_id",
            "sample_id",
            "dataset",
            "lat",
            "lon",
            "depth_cm",
            "sample_date",
            "site_condition_class",
            "peat",
            "flagged_from_investigation",
            "location_is_duplicate",
            "sample_duplication_flag",
            "location_first",
            "location_count",
            "location_summary",
        ]
    ]
    chunk_size = int(os.environ["CHUNK_SIZE"])
    out_dir.mkdir(parents=True, exist_ok=True)
    chunk_count = 0
    for start in range(0, len(cards), chunk_size):
        records = cards.iloc[start : start + chunk_size].to_dict(orient="records")
        rows = [
            {key: value for key, value in record.items() if value is not None}
            for record in records
        ]
        write_json(rows, out_dir / f"{start // chunk_size}.json")
        chunk_count += 1
    log.info(f"Wrote {chunk_count} card chunks to {out_dir} ({size_text(out_dir)})")


def write_clusters(cores: pd.DataFrame, path: Path) -> None:
    """Write clusters for every zoom below ``CLUSTER_MAX_ZOOM``.

    The file has one row per cluster per zoom,:

    - ``zoom``: the zoom the cluster belongs to
    - ``geometry``: the cluster's center point
    - ``count``, ``peat_count``, ``non_peat_count``: its cores, in all and
      by class
    - ``west``, ``south``, ``east``, ``north``: the box around its cores,
      which the map zooms to when the cluster is clicked

    Rows sort by zoom, then along a Hilbert curve, so nearby clusters sit
    together in the file.
    """
    levels = build_clusters(
        cores["lon"].to_numpy(),
        cores["lat"].to_numpy(),
        cores["peat"].to_numpy(),
        int(os.environ["CLUSTER_MAX_ZOOM"]),
        int(os.environ["CLUSTER_RADIUS_PX"]),
    )
    frames: list[gpd.GeoDataFrame] = []
    for zoom, level in enumerate(levels):
        frame = gpd.GeoDataFrame(
            {
                "zoom": zoom,
                "count": level.count,
                "peat_count": level.peat_count,
                "non_peat_count": level.count - level.peat_count,
                "west": level.west,
                "south": level.south,
                "east": level.east,
                "north": level.north,
            },
            geometry=gpd.points_from_xy(level.lon, level.lat),
            crs="EPSG:4326",
        )
        frames.append(frame.iloc[np.argsort(frame.hilbert_distance(), kind="stable")])
    clusters = pd.concat(frames, ignore_index=True)
    clusters.to_parquet(path, write_covering_bbox=True)
    log.info(f"Wrote {len(clusters):,} clusters to {path} ({size_text(path)})")


def main(database_dir: Path, output_dir: Path) -> None:
    """Read the database, then write the map's files to the output directory."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Read the cores
    rows = read_cores(database_dir / "Peat_DBase.csv")
    # Keep peat class, depth, sample date and the investigation flag.
    rows = add_card_values(rows)

    # List each original_dataset name once, numbered in order of first
    # appearance. Each core stores its number, so cards don't repeat the name.
    index, names = pd.factorize(rows["original_dataset"])
    rows["dataset"] = index
    datasets_path = output_dir / "datasets.json"
    write_json(list(names), datasets_path)
    log.info(f"Wrote {len(names):,} to {datasets_path} ({size_text(datasets_path)})")

    # Number the cores along a Hilbert curve, so nearby cores share card
    # chunks and cores at one location get consecutive core_ids
    cores = sort_cores(rows)
    # Group by location
    cores = add_location_groups(cores)

    # parquet files
    write_cores(cores, output_dir / "cores.parquet")
    write_clusters(cores, output_dir / "clusters.parquet")
    # JSON card data
    write_cards(cores, output_dir / "cards")
    log.info(f"Done: {output_dir} ({size_text(output_dir)})")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    parser = argparse.ArgumentParser()
    parser.add_argument("database_dir", type=Path, help="folder with Peat_DBase.csv")
    parser.add_argument("output_dir", type=Path, help="folder for the map's files")
    args = parser.parse_args()

    main(args.database_dir, args.output_dir)
