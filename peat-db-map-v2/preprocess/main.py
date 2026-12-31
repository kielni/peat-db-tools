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

    return gpd.GeoDataFrame(
        df.reset_index(drop=True),
        geometry=gpd.points_from_xy(df["lon"], df["lat"]),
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


def merge_samples(rows: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Merge rows that share a ``sample_id``: the same sample, reported again.

    Keep each sample's row with the lowest ``sample_duplication_flag`` (the
    first in the file on ties), and every row flagged 1 (confirmed primary
    field study) or 9 (a duplicate with extra information). Drop the rest.

    The lowest-flag row gets ``other_datasets``: the ``dataset`` numbers of
    its dropped rows, and ``other_citations``: their non-empty
    ``original_dataset_source_citation`` values, each without its own. Rows
    with none get ``None``.
    """
    flags = rows["sample_duplication_flag"].astype(int)
    lowest = flags.groupby(rows["sample_id"]).idxmin()
    kept = rows.index.isin(lowest) | flags.isin([1, 9])

    other_datasets: dict[int, list[int]] = {}
    other_citations: dict[int, list[str]] = {}
    for sample_id, dropped in rows[~kept].groupby("sample_id"):
        row = lowest[sample_id]
        datasets = [
            int(d) for d in dropped["dataset"].unique() if d != rows.at[row, "dataset"]
        ]
        if datasets:
            other_datasets[row] = datasets
        own_citation = rows.at[row, "original_dataset_source_citation"]
        citations = [
            c
            for c in dropped["original_dataset_source_citation"].unique()
            if c not in ("", own_citation)
        ]
        if citations:
            other_citations[row] = citations
    merged = rows[kept].copy()
    merged["other_datasets"] = [other_datasets.get(row) for row in merged.index]
    merged["other_citations"] = [other_citations.get(row) for row in merged.index]
    log.info(
        f"Dropped {len(rows) - len(merged):,} rows that repeat a sample; "
        f"kept {len(merged):,} rows"
    )
    return merged


def sort_cores(cores: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Sort cores along a Hilbert curve and number them with ``core_id``.

    Ties in Hilbert distance sort by location (identical coordinates), so
    nearby cores share card chunks and cores at the same coordinates get
    consecutive ``core_id``s. Within a location, a sample's cores sit
    together, lowest ``sample_duplication_flag`` first, which is the order
    the pager shows them in.
    """
    keys = pd.DataFrame(
        {
            "distance": cores.hilbert_distance(),
            "location": cores.groupby(["lat", "lon"]).ngroup(),
            "sample": cores["sample_id"].astype(int),
            "flag": cores["sample_duplication_flag"].astype(int),
        }
    )
    order = keys.sort_values(list(keys.columns), kind="stable").index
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
    rows = number_datasets(rows, output_dir / "datasets.json")
    rows = merge_samples(rows)
    rows = add_marker_values(rows)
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
