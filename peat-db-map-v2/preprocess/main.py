"""Convert a Peat-DBase database into the files the v2 web map reads.

Read Peat_DBase.csv and write

- cores.parquet: core points with ``core_id``, ``peat`` and
  ``flagged_from_investigation``, which the API returns by viewport
- clusters.parquet: clusters with peat counts for zooms below
  ``CLUSTER_MAX_ZOOM``, which the API returns one zoom at a time
  (clusters.py)
- datasets.json: the ``original_dataset`` names, which cards show as the
  dataset
- cards/<n>.json: card rows for cores ``n * CHUNK_SIZE`` and up, with
  location group fields added (cards.py)

CHUNK_SIZE, CLUSTER_MAX_ZOOM and CLUSTER_RADIUS_PX come from the environment

Usage: python -m preprocess.main DBASE_DIR OUTPUT_DIR
"""

import argparse
import json
import logging
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from preprocess.cards import write_cards
from preprocess.clusters import write_clusters
from preprocess.util import size_text

log = logging.getLogger(__name__)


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


def add_marker_values(rows: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Add the values that markers, clusters and cards share.

    - ``peat``: true unless ``depth_cm`` is 0 (a survey that found no peat)
    - ``flagged_from_investigation``: a boolean
    """
    rows = rows.copy()
    rows["peat"] = pd.to_numeric(rows["depth_cm"], errors="coerce") != 0
    rows["flagged_from_investigation"] = rows["flagged_from_investigation"] == "True"
    log.info(
        f"{int(rows['peat'].sum()):,} peat cores, {int((~rows['peat']).sum()):,} "
        f"non-peat cores, {int(rows['flagged_from_investigation'].sum()):,} flagged"
    )
    return rows


def number_datasets(rows: gpd.GeoDataFrame, path: Path) -> gpd.GeoDataFrame:
    """Write each ``original_dataset`` name once and number the rows by it.

    Names go to ``path`` in order of first appearance; each row gets the
    position of its name as ``dataset``, so cards don't repeat the name.
    """
    index, names = pd.factorize(rows["original_dataset"])
    rows = rows.assign(dataset=index)
    path.write_text(json.dumps(list(names), separators=(",", ":")))
    log.info(f"Wrote {len(names):,} dataset names to {path} ({size_text(path)})")
    return rows


def sort_cores(cores: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Sort cores along a Hilbert curve and number them with ``core_id``.

    Ties in Hilbert distance sort by location (identical coordinates), so
    nearby cores share card chunks and cores at the same coordinates get
    consecutive ``core_id``s.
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


def write_cores(cores: gpd.GeoDataFrame, path: Path) -> None:
    """Write core points with the map fields.

    Rows are in ``core_id`` (Hilbert) order in 5,000-row groups, with a
    bounding box column so the API can read only the groups in a viewport.
    """
    markers = cores[["core_id", "peat", "flagged_from_investigation", "geometry"]]
    markers.to_parquet(path, write_covering_bbox=True, row_group_size=5_000)
    log.info(f"Wrote {len(markers):,} cores to {path} ({size_text(path)})")


def main(database_dir: Path, output_dir: Path) -> None:
    """Read the database, then write the map's files to the output directory."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = read_cores(database_dir / "Peat_DBase.csv")
    rows = add_marker_values(rows)
    rows = number_datasets(rows, output_dir / "datasets.json")
    cores = sort_cores(rows)
    write_cores(cores, output_dir / "cores.parquet")
    write_clusters(cores, output_dir / "clusters.parquet")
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
