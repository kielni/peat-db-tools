"""Card rows: the details the map shows when a core is clicked."""

import json
import logging
import os
from pathlib import Path

import pandas as pd

from preprocess.util import size_text

log = logging.getLogger(__name__)

# depth_cm value for peat confirmed with no depth reported.
DEPTH_NOT_REPORTED = -9999


def add_card_values(cores: pd.DataFrame) -> pd.DataFrame:
    """Add the values cards show.

    - ``depth_cm``: replaced by a number, or "n/a" for -9999 (peat with no
      depth reported)
    - ``sample_date``: ``yyyy``, ``yyyy-mm`` or ``yyyy-mm-dd``, whichever
      parts are filled, or ``None``
    - ``investigation_notes``, ``notes_for_coordinates``,
      ``original_dataset_source_citation`` and
      ``site_condition_disturbance_type``: the release's text, or ``None``
      when empty
    - ``carbon_data``: true when a carbon content (%C) column is filled
    - ``bulk_density_data``: true when a bulk density value or interval
      column is filled
    """
    cores = cores.copy()
    for column in [
        "investigation_notes",
        "notes_for_coordinates",
        "original_dataset_source_citation",
        "site_condition_disturbance_type",
    ]:
        text = cores[column]
        cores[column] = text.astype(object).where(text != "", None)
    carbon = ["soil_carbon_content_single_value", "soil_carbon_content_values_list"]
    cores["carbon_data"] = (cores[carbon] != "").any(axis=1)
    bulk_density = [
        "soil_bulk_density_single_value",
        "soil_bulk_density_values_list",
        "soil_bulk_density_interval_top",
        "soil_bulk_density_interval_bottom",
    ]
    cores["bulk_density_data"] = (cores[bulk_density] != "").any(axis=1)
    depth_cm = pd.to_numeric(cores["depth_cm"], errors="coerce")
    cores["depth_cm"] = pd.Series(
        ["n/a" if d == DEPTH_NOT_REPORTED else d for d in depth_cm],
        index=cores.index,
        dtype=object,
    ).where(depth_cm.notna(), None)

    date_parts = [
        pd.to_numeric(cores[f"sample_{part}"], errors="coerce").astype("Int64")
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
    cores["sample_date"] = pd.Series(dates, index=cores.index, dtype=object)
    return cores


def value_range(values: pd.Series) -> list | None:
    """Return ``[min, max]`` of the values, or ``None`` if there are none."""
    values = values.dropna()
    if values.empty:
        return None
    return [values.min(), values.max()]


def add_location_groups(cores: pd.DataFrame) -> pd.DataFrame:
    """Add location group fields to cores that share coordinates.

    Each core in a group of two or more gets ``location_first`` (the
    group's first ``core_id``) and ``location_count``. The group's first
    core also gets ``location_summary``: its datasets, counting those in
    ``other_datasets``, and its depth and sample date ranges. Cores alone at
    their location get ``None``.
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
        datasets = set(group["dataset"])
        for others in group["other_datasets"].dropna():
            datasets.update(others)
        summaries[int(group["core_id"].min())] = {
            "datasets": sorted(int(d) for d in datasets),
            "depth_cm": value_range(depth_cm[group.index]),
            "sample_date": value_range(group["sample_date"]),
        }
    cores["location_summary"] = summaries
    group_count = int((shared & (cores["core_id"] == first)).sum())
    log.info(f"{int(shared.sum()):,} cores share a location in {group_count:,} groups")
    return cores


def write_cards(cores: pd.DataFrame, out_dir: Path) -> None:
    """Write the cards to files of ``CHUNK_SIZE`` cores each, in core_id order.

    ``cores`` must be numbered and sorted by ``core_id``. Fields set to
    ``None`` are left out of a card.
    """
    cores = add_location_groups(add_card_values(cores))
    cards = cores[
        [
            "core_id",
            "sample_id",
            "dataset",
            "other_datasets",
            "lat",
            "lon",
            "depth_cm",
            "sample_date",
            "site_condition_class",
            "peat",
            "flagged_from_investigation",
            "investigation_notes",
            "notes_for_coordinates",
            "original_dataset_source_citation",
            "other_citations",
            "site_condition_disturbance_type",
            "carbon_data",
            "bulk_density_data",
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
        path = out_dir / f"{start // chunk_size}.json"
        path.write_text(json.dumps(rows, separators=(",", ":")))
        chunk_count += 1
    log.info(f"Wrote {chunk_count} card chunks to {out_dir} ({size_text(out_dir)})")
