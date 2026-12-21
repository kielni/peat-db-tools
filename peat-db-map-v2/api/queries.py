"""Read the map's data files for the API.

Each function takes the data location as its first argument: a local folder
(the absolute path of build/) or ``s3://bucket``. pyarrow's filesystem reads
both.
"""

import geopandas as gpd
from pyarrow.fs import FileSystem


def clusters(data: str, zoom: int) -> str:
    """Return the prebuilt clusters for one zoom as GeoJSON."""
    frame = gpd.read_parquet(f"{data}/clusters.parquet", filters=[("zoom", "==", zoom)])
    return frame.to_json()


def cores(data: str, bbox: str) -> str:
    """Return the cores in ``bbox`` ("west,south,east,north") as GeoJSON."""
    west, south, east, north = (float(value) for value in bbox.split(","))
    frame = gpd.read_parquet(f"{data}/cores.parquet", bbox=(west, south, east, north))
    return frame.to_json()


def json_file(data: str, name: str) -> bytes:
    """Return a JSON file preprocess wrote, unparsed.

    ``name`` is ``datasets.json`` or a card chunk, ``cards/<n>.json``.
    """
    filesystem, path = FileSystem.from_uri(f"{data}/{name}")
    with filesystem.open_input_stream(path) as stream:
        return stream.read()
