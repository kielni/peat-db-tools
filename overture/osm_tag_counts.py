"""Fetch OSM object counts per Russian federal district from taginfo.

Geofabrik runs a taginfo instance for each federal district. For each
district and tag below, this script reads the count of nodes (points) that
carry the tag, and writes one CSV row per district with one column per tag.

Usage: python osm_tag_counts.py OUTPUT_CSV
"""

import argparse
import json
import logging
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd

log = logging.getLogger(__name__)

# Display name -> Geofabrik taginfo instance name.
DISTRICTS = {
    "Northwestern": "northwestern-fed-district",
    "Central": "central-fed-district",
    "Volga": "volga-fed-district",
    "Ural": "ural-fed-district",
    "Siberian": "siberian-fed-district",
    "Far Eastern": "far-eastern-fed-district",
}

# Tags for features that are likely not peat. A bare key counts every value.
TAGS = [
    "building",
    "highway",
    "railway",
    "natural=water",
    "landuse=residential",
    "landuse=industrial",
    "landuse=quarry",
    "natural=bare_rock",
    "natural=sand",
    "natural=glacier",
]


def fetch_count(district: str, tag: str) -> int:
    """Return the number of OSM nodes in a district that carry a tag."""
    key, _, value = tag.partition("=")
    if value:
        query = urlencode({"key": key, "value": value})
        url = f"https://taginfo.geofabrik.de/russia:{district}/api/4/tag/stats?{query}"
    else:
        query = urlencode({"key": key})
        url = f"https://taginfo.geofabrik.de/russia:{district}/api/4/key/stats?{query}"
    with urlopen(url, timeout=30) as response:
        stats = json.load(response)
    # taginfo returns one count per element type: "nodes" (points), "ways"
    # (lines or closed polygons), "relations" (mostly multipolygons) and
    # "all" (the sum). Change "nodes" to another type to count it instead.
    return next(row["count"] for row in stats["data"] if row["type"] == "nodes")


def main() -> None:
    """Fetch the counts and write them as a CSV."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_csv")
    args = parser.parse_args()

    rows: list[dict[str, str | int]] = []
    for name, district in DISTRICTS.items():
        log.info(f"Fetching {name}")
        row: dict[str, str | int] = {"district": name}
        for tag in TAGS:
            row[tag] = fetch_count(district, tag)
        rows.append(row)

    pd.DataFrame(rows).to_csv(args.output_csv, index=False)
    log.info(f"Wrote {args.output_csv}")


if __name__ == "__main__":
    main()
