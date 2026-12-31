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

    # 19 rows: one has no coordinates, and sample 131771 has six rows, of
    # which three stay: the lowest flag (4) and two flagged 9.
    assert len(cores) == 15
    # geopandas hides the bbox column the API reads viewports with.
    assert pq.read_schema(build_dir / "cores.parquet").names == [
        "core_id",
        "peat",
        "flagged_from_investigation",
        "geometry",
        "bbox",
    ]
    assert [card["core_id"] for card in cards] == list(cores["core_id"])
    assert all(datasets[card["dataset"]] for card in cards)
    # The lowest-flag card names the datasets and citations of the dropped rows.
    sample = [card for card in cards if card["sample_id"] == "131771"]
    assert sorted(card["sample_duplication_flag"] for card in sample) == ["4", "9", "9"]
    [others] = [card["other_datasets"] for card in cards if "other_datasets" in card]
    assert {datasets[i] for i in others} == {"PDD-Can (2025)", "Hugelius et al. (2020)"}
    [citations] = [
        card["other_citations"] for card in cards if "other_citations" in card
    ]
    assert set(citations) == {"dalton_garneau_melton_2025", "Hugelius2020-fd"}
    # The pager steps through a location's cores by consecutive core_id.
    for card in cards:
        if "location_count" in card:
            first = card["location_first"]
            assert first <= card["core_id"] < first + card["location_count"]

    by_zoom = clusters.groupby("zoom")[["count", "peat_count"]].sum()
    assert (by_zoom["count"] == len(cores)).all()
    assert (by_zoom["peat_count"] == cores["peat"].sum()).all()
    assert (clusters["peat_count"] + clusters["non_peat_count"]).equals(
        clusters["count"]
    )
