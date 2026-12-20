"""Test for preprocess.py on real v2 rows (tests/fixture.csv)."""

import json
from pathlib import Path

import geopandas as gpd
import pyarrow.parquet as pq


def test_preprocess_outputs(build_dir: Path) -> None:
    """Preprocess writes cores, cards, datasets and clusters that agree."""
    cores = gpd.read_parquet(build_dir / "cores.parquet")
    chunks = sorted((build_dir / "cards").glob("*.json"), key=lambda p: int(p.stem))
    cards = [row for path in chunks for row in json.loads(path.read_text())]
    datasets = json.loads((build_dir / "datasets.json").read_text())
    clusters = gpd.read_parquet(build_dir / "clusters.parquet")

    # 13 rows: one has no coordinates and one repeats an earlier
    # original_dataset and original_entry_num.
    assert len(cores) == 11
    # geopandas hides the bbox column the API reads viewports with.
    assert pq.read_schema(build_dir / "cores.parquet").names == [
        "core_id",
        "peat",
        "flagged_from_investigation",
        "geometry",
        "bbox",
    ]
    assert [card["core_id"] for card in cards] == list(cores["core_id"])
    assert all(datasets[card["dataset"]]["source_notes"] for card in cards)
    # The pager steps through a location's cores by consecutive core_id.
    group = [card["core_id"] for card in cards if card.get("location_count")]
    assert group == list(range(group[0], group[0] + len(group)))

    by_zoom = clusters.groupby("zoom")[["count", "peat_count"]].sum()
    assert (by_zoom["count"] == len(cores)).all()
    assert (by_zoom["peat_count"] == cores["peat"].sum()).all()
    assert (clusters["peat_count"] + clusters["non_peat_count"]).equals(
        clusters["count"]
    )
