"""Development API for the v2 web map: clusters by zoom, cores by viewport.

Reads the Parquet files preprocess writes to build/.
"""

from pathlib import Path

import geopandas as gpd
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

BUILD_DIR = Path(__file__).resolve().parent / "build"

app = FastAPI()
# The page comes from `npx http-server build -p 8080`, another origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    allow_methods=["GET"],
)


@app.get("/clusters")
def clusters(zoom: int, bbox: str) -> Response:
    """Return the clusters for one zoom as GeoJSON.

    ``bbox`` keeps the parameters the same as /cores; each zoom returns
    whole, so the bounding box is not used.
    """
    frame = gpd.read_parquet(
        BUILD_DIR / "clusters.parquet", filters=[("zoom", "==", zoom)]
    )
    return Response(frame.to_json(), media_type="application/geo+json")


@app.get("/cores")
def cores(bbox: str) -> Response:
    """Return the cores in ``bbox`` ("west,south,east,north") as GeoJSON."""
    west, south, east, north = (float(value) for value in bbox.split(","))
    frame = gpd.read_parquet(
        BUILD_DIR / "cores.parquet", bbox=(west, south, east, north)
    )
    return Response(frame.to_json(), media_type="application/geo+json")
