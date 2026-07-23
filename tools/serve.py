#!/usr/bin/env python3

import argparse
import functools
import http.server
import os
import urllib.error
import urllib.parse
import urllib.request


class EsploraHandler(http.server.SimpleHTTPRequestHandler):
    api_base = ""

    def do_GET(self):
        if self.path == "/api" or self.path.startswith("/api/"):
            self.proxy_api()
            return
        self.use_spa_fallback()
        super().do_GET()

    def do_HEAD(self):
        if self.path == "/api" or self.path.startswith("/api/"):
            self.proxy_api()
            return
        self.use_spa_fallback()
        super().do_HEAD()

    def do_POST(self):
        if self.path == "/api" or self.path.startswith("/api/"):
            self.proxy_api()
            return
        self.send_error(405, "POST is only available under /api")

    def use_spa_fallback(self):
        request_path = urllib.parse.urlsplit(self.path).path
        if request_path != "/" and not os.path.exists(
            self.translate_path(request_path)
        ):
            self.path = "/index.html"

    def proxy_api(self):
        suffix = self.path[4:] or "/"
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else None
        headers = {}
        for name in ("Accept", "Content-Type"):
            if name in self.headers:
                headers[name] = self.headers[name]
        request = urllib.request.Request(
            self.api_base.rstrip("/") + suffix,
            data=body,
            headers=headers,
            method=self.command,
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = response.read()
                self.send_response(response.status)
                for name in (
                    "Content-Type",
                    "Cache-Control",
                    "ETag",
                    "X-Total-Results",
                ):
                    value = response.headers.get(name)
                    if value:
                        self.send_header(name, value)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(payload)
        except urllib.error.HTTPError as error:
            payload = error.read()
            self.send_response(error.code)
            self.send_header(
                "Content-Type",
                error.headers.get("Content-Type", "text/plain"),
            )
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
        except urllib.error.URLError as error:
            self.send_error(502, f"Esplora API unavailable: {error.reason}")


def main():
    parser = argparse.ArgumentParser(
        description="Serve Esplora and proxy its local API"
    )
    parser.add_argument("--root", required=True)
    parser.add_argument("--listen", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8092)
    parser.add_argument("--api", default="http://127.0.0.1:3002")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isfile(os.path.join(root, "index.html")):
        raise SystemExit(f"Esplora build not found under {root}")

    handler = functools.partial(EsploraHandler, directory=root)
    EsploraHandler.api_base = args.api
    server = http.server.ThreadingHTTPServer((args.listen, args.port), handler)
    server.serve_forever()


if __name__ == "__main__":
    main()
