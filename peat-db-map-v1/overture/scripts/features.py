"""Combine the selected Overture features into one GeoParquet file.

Reads building.parquet, segment.parquet and water.parquet from the data
directory, keeps the rows and columns that plan step 3 selects, adds a
``category`` column (building, road, rail or water), and writes them all to
features.parquet in the same directory.

Usage: python features.py DATA_DIR
"""

import argparse
import json
import logging
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

log = logging.getLogger(__name__)

# Columns kept from each Overture type; the rest are dropped.
SHARED_COLUMNS = [
    "id",
    "geometry",
    "bbox",
    "version",
    "sources",
    "names",
    "subtype",
    "class",
]
BUILDING_COLUMNS = SHARED_COLUMNS
SEGMENT_COLUMNS = SHARED_COLUMNS + ["subclass", "connectors", "road_surface"]
WATER_COLUMNS = SHARED_COLUMNS + ["source_tags"]


def select_buildings(buildings: pa.Table) -> pa.Table:
    """Keep every building, with category ``building``."""
    buildings = buildings.select(BUILDING_COLUMNS)
    return add_category(buildings, "building")


def select_segments(segments: pa.Table) -> pa.Table:
    """Keep road and rail segments, with their subtype as the category."""
    segments = segments.select(SEGMENT_COLUMNS)
    segments = segments.filter(pc.field("subtype").isin(["road", "rail"]))
    return segments.append_column("category", segments["subtype"])


def select_water(water: pa.Table) -> pa.Table:
    """Keep water except the ``physical`` subtype, with category ``water``.

    Physical features (named seas, straits, capes) overlap the ocean and
    inland water polygons; Overture's base theme guide says to filter them
    out.
    """
    water = water.select(WATER_COLUMNS)
    water = water.filter(~pc.field("subtype").isin(["physical"]))
    return add_category(water, "water")


def add_category(table: pa.Table, category: str) -> pa.Table:
    """Add a ``category`` column with the same value on every row."""
    values = pa.array([category] * table.num_rows, pa.string())
    return table.append_column("category", values)


def combine(tables: list[pa.Table]) -> pa.Table:
    """Stack the tables; a column a table lacks is null in its rows.

    The GeoParquet metadata comes from the first table, with
    ``geometry_types`` widened to every type in any of the tables.
    """
    combined = pa.concat_tables(tables, promote_options="default")
    geo = json.loads(tables[0].schema.metadata[b"geo"])
    geometry_types: set[str] = set()
    for table in tables:
        table_geo = json.loads(table.schema.metadata[b"geo"])
        geometry_types.update(table_geo["columns"]["geometry"]["geometry_types"])
    geo["columns"]["geometry"]["geometry_types"] = sorted(geometry_types)
    return combined.replace_schema_metadata({b"geo": json.dumps(geo)})


def main() -> None:
    """Combine the three downloads into features.parquet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%H:%M:%S",
    )

    buildings = select_buildings(pq.read_table(args.data_dir / "building.parquet"))
    segments = select_segments(pq.read_table(args.data_dir / "segment.parquet"))
    water = select_water(pq.read_table(args.data_dir / "water.parquet"))
    features = combine([buildings, segments, water])
    for counts in pc.value_counts(features["category"]).to_pylist():
        log.info(f"{counts['values']}: {counts['counts']:,} features")

    output_path = args.data_dir / "features.parquet"
    pq.write_table(features, output_path)
    size_mb = output_path.stat().st_size / 1_000_000
    log.info(
        f"Wrote {features.num_rows:,} features, {features.num_columns} columns, "
        f"to {output_path} ({size_mb:,.1f} MB)"
    )


if __name__ == "__main__":
    main()
