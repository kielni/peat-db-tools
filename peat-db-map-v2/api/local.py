"""Serve the map at http://127.0.0.1:3000 from local files."""

import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

import app


class LocalHandler(BaseHTTPRequestHandler):
    """Answer GET requests with the Lambda handler's responses."""

    def do_GET(self) -> None:
        """Build the event, call the handler and send its response."""
        url = urlsplit(self.path)
        event = {
            "rawPath": url.path,
            "queryStringParameters": dict(parse_qsl(url.query)),
            # HTTP APIs send header names in lowercase.
            "headers": {name.lower(): value for name, value in self.headers.items()},
        }
        result = app.handler(event, None)
        self.send_response(result["statusCode"])
        for name, value in result["headers"].items():
            self.send_header(name, value)
        # Reloading the page always gets the current files.
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(base64.b64decode(result["body"]))


if __name__ == "__main__":
    print("Open http://127.0.0.1:3000/#key=<admin key from build/keys.csv>")
    try:
        ThreadingHTTPServer(("127.0.0.1", 3000), LocalHandler).serve_forever()
    except KeyboardInterrupt:
        pass  # Ctrl-C, or watchfiles restarting the server
