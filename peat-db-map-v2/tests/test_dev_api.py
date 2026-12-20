"""Test for dev_api.py on the preprocess outputs for fixture.csv."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import dev_api


def test_dev_api(build_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """/clusters returns one whole zoom; /cores returns the cores in a bbox."""
    monkeypatch.setattr(dev_api, "BUILD_DIR", build_dir)
    client = TestClient(dev_api.app)

    clusters = client.get("/clusters", params={"zoom": 3, "bbox": "0,0,1,1"})
    features = clusters.json()["features"]
    assert {feature["properties"]["zoom"] for feature in features} == {3}
    assert sum(feature["properties"]["count"] for feature in features) == 11

    # The three Treat et al. (2017; 2019) cores at -53.6, -70.916667; the page
    # comes from http-server, another origin.
    cores = client.get(
        "/cores",
        params={"bbox": "-71,-54,-70,-53"},
        headers={"Origin": "http://localhost:8080"},
    )
    assert cores.headers["access-control-allow-origin"] == "http://localhost:8080"
    assert len(cores.json()["features"]) == 3
