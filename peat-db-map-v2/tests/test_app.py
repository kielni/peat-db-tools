"""Test for the Lambda handler on the preprocess outputs for fixture.csv."""

import base64
import gzip
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

import app
from keys.main import key_for
from keys.main import main as write_key_files

TESTS_DIR = Path(__file__).resolve().parent
INDEX_HTML = TESTS_DIR.parent / "web" / "index.html"


def get(path: str, params: dict[str, str], key: str | None) -> dict[str, Any]:
    """Call the handler with an HTTP API (payload 2.0) GET event."""
    headers = {"authorization": f"Bearer {key}"} if key else {}
    event = {"rawPath": path, "queryStringParameters": params, "headers": headers}
    return app.handler(event, None)


def body(response: dict[str, Any]) -> bytes:
    """Return a response's body, decoded and decompressed."""
    return gzip.decompress(base64.b64decode(response["body"]))


def test_handler(
    build_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The page needs no key; data routes accept only the admin key."""
    monkeypatch.setenv("KEY_SECRET", "test secret")
    shutil.copy(INDEX_HTML, tmp_path / "index.html")
    write_key_files(
        TESTS_DIR / "fixture.csv", tmp_path / "key_hashes.json", tmp_path / "k.csv"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(app, "DATA_URI", str(build_dir))

    page = get("/", {}, None)
    assert page["statusCode"] == 200
    assert body(page) == INDEX_HTML.read_bytes()

    params = {"zoom": "3", "bbox": "0,0,1,1"}
    clusters = get("/clusters", params, key_for("admin"))
    assert clusters["statusCode"] == 200
    features = json.loads(body(clusters))["features"]
    assert sum(feature["properties"]["count"] for feature in features) == 11

    source_key = key_for("Treat et al. (2017; 2019)")
    assert get("/clusters", params, source_key)["statusCode"] == 403
    assert get("/clusters", params, None)["statusCode"] == 403
