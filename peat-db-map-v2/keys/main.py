"""Write the key hashes for the Lambda image and the keys CSV.

A key is the first 12 bytes of HMAC-SHA256(KEY_SECRET, id), base64url-encoded
(16 characters). The id is ``admin`` or an ``original_dataset`` value. The
same secret always gives the same keys, so nothing stores them.

- key_hashes.json: SHA-256(key) -> id, built into the image, which holds no
  key or KEY_SECRET
- keys.csv: ``id``, ``cores`` and ``key`` for ``admin`` (every core), then
  each ``original_dataset``, sorted; a link is the stack's ApiUrl, then
  ``#key=`` and the key

`make render` runs this before every build. KEY_SECRET comes from the
environment.

Usage: python -m keys.main PEAT_DBASE_CSV HASHES_JSON KEYS_CSV
"""

import argparse
import base64
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)


def key_for(key_id: str) -> str:
    """Return the key for ``key_id``, using KEY_SECRET from the environment."""
    secret = os.environ["KEY_SECRET"].encode()
    digest = hmac.new(secret, key_id.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest[:12]).decode()


def main(database_csv: Path, hashes_json: Path, keys_csv: Path) -> None:
    """Read the ids from the database, then write the hashes and the keys.

    The ids are ``admin`` (every row) first, then each ``original_dataset``,
    sorted, with their row counts.
    """
    datasets = pd.read_csv(
        database_csv, usecols=["original_dataset"], dtype=str, keep_default_na=False
    )["original_dataset"]
    counts = datasets.value_counts().sort_index()
    ids = pd.concat([pd.Series({"admin": len(datasets)}), counts])
    keys = [key_for(key_id) for key_id in ids.index]

    hashes = {
        hashlib.sha256(key.encode()).hexdigest(): key_id
        for key_id, key in zip(ids.index, keys)
    }
    hashes_json.write_text(json.dumps(hashes, indent=1))
    log.info(f"Wrote {len(hashes):,} key hashes to {hashes_json}")

    rows = pd.DataFrame({"id": ids.index, "cores": ids.values, "key": keys})
    rows.to_csv(keys_csv, index=False)
    log.info(f"Wrote {len(rows):,} keys to {keys_csv}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser()
    parser.add_argument("database_csv", type=Path, help="Peat_DBase.csv")
    parser.add_argument("hashes_json", type=Path, help="key_hashes.json to write")
    parser.add_argument("keys_csv", type=Path, help="keys.csv to write")
    args = parser.parse_args()

    main(args.database_csv, args.hashes_json, args.keys_csv)
