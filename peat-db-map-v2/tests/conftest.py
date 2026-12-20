"""Shared fixture: the preprocess outputs for real v2 rows in fixture.csv."""

import shutil
from pathlib import Path

import pytest

import preprocess

TESTS_DIR = Path(__file__).resolve().parent


@pytest.fixture(scope="session")
def build_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Run preprocess on fixture.csv and fixture.bib; return its output."""
    release = tmp_path_factory.mktemp("release")
    shutil.copy(TESTS_DIR / "fixture.csv", release / "Peat_DBase.csv")
    shutil.copy(TESTS_DIR / "fixture.bib", release / "Peat_DBase.bib")
    output = tmp_path_factory.mktemp("build")
    with pytest.MonkeyPatch.context() as patch:
        # The settings `make preprocess` exports from local.env
        patch.setenv("CHUNK_SIZE", "1000")
        patch.setenv("CLUSTER_MAX_ZOOM", "8")
        patch.setenv("CLUSTER_RADIUS_PX", "40")
        patch.setattr("sys.argv", ["preprocess.py", str(release), str(output)])
        preprocess.main()
    return output
