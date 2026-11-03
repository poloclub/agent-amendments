"""P12: pass-through logging proxy in front of a model server.

Two defects of the earlier per-slot proxies made long turns fail:

* the upstream timeout was a fixed 1800 s, shorter than the harness's own 3600 s
  client budget (P11). A long generation was cut at 30 minutes, the SDK retried,
  and the server regenerated from scratch;
* upstream exceptions (timeout, reset) were unhandled, so nothing was logged.

This proxy waits ``timeout_s`` (default 4000 s, above P11's 3600 s, so the client
decides), logs every request/response pair to a JSONL capture, answers 504 on an
upstream error, and sends each request once. Bodies pass through unchanged.

Usage::

    ale-amend proxy --upstream http://127.0.0.1:18001 --port 18003 --capture capture.jsonl
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_TIMEOUT_S = float(os.environ.get("ALE_P12_PROXY_TIMEOUT_S", "4000"))


def make_handler(upstream: str, capture: str, timeout_s: float):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # quiet: the capture file is the log
            pass

        def _forward(self):
            n = int(self.headers.get("content-length") or 0)
            body = self.rfile.read(n) if n else None
            headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length")}
            req = urllib.request.Request(upstream + self.path, data=body, method=self.command, headers=headers)
            t0, err = time.time(), None
            try:
                with urllib.request.urlopen(req, timeout=timeout_s) as r:
                    code, data = r.status, r.read()
                    ctype = r.headers.get("content-type", "application/json")
            except urllib.error.HTTPError as e:
                code, data, ctype = e.code, e.read(), "application/json"
            except Exception as e:  # timeout / reset: log it and answer 504
                err = f"{type(e).__name__}: {e}"
                code, ctype = 504, "application/json"
                data = json.dumps({"error": {"message": f"proxy upstream error after {time.time() - t0:.0f}s: {err}",
                                             "type": "upstream_error", "code": 504}}).encode()
            with open(capture, "a") as f:
                f.write(json.dumps({"t": time.time(), "path": self.path, "status": 599 if err else code,
                                    "elapsed_s": round(time.time() - t0, 2), "proxy_error": err,
                                    "request": body.decode() if body else None,
                                    "response": data.decode(errors="replace")}) + "\n")
            try:
                self.send_response(code)
                self.send_header("content-type", ctype)
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception:
                pass  # client already gone

        do_GET = do_POST = _forward

    return Handler


def serve(upstream: str, port: int, capture: str, timeout_s: float = DEFAULT_TIMEOUT_S) -> None:
    ThreadingHTTPServer(("127.0.0.1", port), make_handler(upstream.rstrip("/"), capture, timeout_s)).serve_forever()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="ale-amend proxy", description=__doc__.split("\n\n")[0])
    ap.add_argument("--upstream", required=True, help="model server base, e.g. http://127.0.0.1:18001")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--capture", required=True, help="JSONL file for request/response pairs")
    ap.add_argument("--timeout-s", type=float, default=DEFAULT_TIMEOUT_S)
    a = ap.parse_args(argv)
    serve(a.upstream, a.port, a.capture, a.timeout_s)
