"""Test for keys.main on the real v2 rows in fixture.csv."""

import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from keys.main import main

TESTS_DIR = Path(__file__).resolve().parent


def test_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """keys.csv lists admin, then each dataset; the hashes map back to them."""
    monkeypatch.setenv("KEY_SECRET", "test secret")
    main(TESTS_DIR / "fixture.csv", tmp_path / "key_hashes.json", tmp_path / "k.csv")

    keys = pd.read_csv(tmp_path / "k.csv", dtype={"key": str})
    datasets = pd.read_csv(TESTS_DIR / "fixture.csv", dtype=str)["original_dataset"]
    assert list(keys["id"]) == ["admin", *sorted(datasets.unique())]
    assert keys["cores"].iloc[0] == len(datasets) == keys["cores"].iloc[1:].sum()
    assert keys["key"].str.len().eq(16).all()
    assert keys["key"].is_unique

    hashes = json.loads((tmp_path / "key_hashes.json").read_text())
    assert hashes == {
        hashlib.sha256(key.encode()).hexdigest(): key_id
        for key_id, key in zip(keys["id"], keys["key"])
    }
