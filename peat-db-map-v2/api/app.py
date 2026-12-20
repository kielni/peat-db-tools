"""Lambda handler behind an HTTP API: the map page and its data.

``/`` and ``/map.js`` return the page with no key. The data routes
(``/clusters``, ``/cores``, ``/cards``, ``/datasets``) read the private
S3_BUCKET and need ``Authorization: Bearer <admin key>``. The image holds
key_hashes.json, SHA-256(key) -> source, never a key or KEY_SECRET.

Lambda caps a response at 6 MB and HTTP APIs don't compress, so every
response is gzipped and returned base64-encoded. HTTP APIs send the same
event format (payload 2.0) as Function URLs, and sam local start-api runs it.
"""

import base64
import gzip
import hashlib
import json
import os
from functools import cache
from typing import Any

import queries

DATA_URI = f"s3://{os.environ.get('S3_BUCKET', '')}"


def response(status: int, body: str | bytes, content_type: str) -> dict[str, Any]:
    """Build an HTTP API response with a gzipped body."""
    if isinstance(body, str):
        body = body.encode()
    return {
        "statusCode": status,
        "headers": {"Content-Type": content_type, "Content-Encoding": "gzip"},
        "body": base64.b64encode(gzip.compress(body)).decode(),
        "isBase64Encoded": True,
    }


@cache
def key_hashes() -> dict[str, str]:
    """Load SHA-256(key) -> source, which `make deploy` builds into the image.

    The file sits in /var/task, the base image's working directory.
    """
    with open("key_hashes.json") as file:
        return json.load(file)


def source_from_key(headers: dict[str, str]) -> str | None:
    """Return the source a request's key belongs to.

    The source is ``admin`` or an ``original_dataset`` name; None means a
    missing or unknown key.
    """
    scheme, _, key = headers.get("authorization", "").partition(" ")
    if scheme != "Bearer":
        return None
    return key_hashes().get(hashlib.sha256(key.encode()).hexdigest())


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Return the page, or the data for an admin request."""
    path = event["rawPath"]
    if path == "/":
        with open("index.html", "rb") as page:
            return response(200, page.read(), "text/html; charset=utf-8")
    if path == "/map.js":
        with open("map.js", "rb") as page:
            return response(200, page.read(), "text/javascript; charset=utf-8")

    data_routes = {"/clusters", "/cores", "/cards", "/datasets"}
    if path not in data_routes:
        return response(404, "not found", "text/plain")

    # admin only for now
    if source_from_key(event.get("headers", {})) != "admin":
        return response(403, "invalid key", "text/plain")

    params = event.get("queryStringParameters") or {}
    body = ""
    if path == "/clusters":
        body = queries.clusters(DATA_URI, int(params["zoom"]))
    elif path == "/cores":
        body = queries.cores(DATA_URI, params["bbox"])
    elif path == "/cards":
        body = queries.json_file(DATA_URI, f"cards/{int(params['n'])}.json")
    else:
        body = queries.json_file(DATA_URI, "datasets.json")
    return response(200, body, "application/json")
