"""Loopback deterministic OpenAI-compatible embeddings for ReadAny fixtures."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIMENSIONS = 384


def embedding(text):
    lowered = text.lower()
    vector = [0.0] * DIMENSIONS
    phrase_features = {
        "remote monitoring": 1,
        "service teams": 2,
        "moral hazard": 3,
        "warehouse analogy": 4,
        "aligned rewards": 5,
        "observability": 6,
    }
    for phrase, index in phrase_features.items():
        if phrase in lowered:
            vector[index] += 1.0
    for token in re.findall(r"[a-z0-9]+", lowered):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = 16 + int.from_bytes(digest[:2], "big") % (DIMENSIONS - 18)
        vector[index] += 0.04 if digest[2] % 2 else -0.04
    vector[-1] = 0.02
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


class Handler(BaseHTTPRequestHandler):
    server_version = "ABBReadAnyFixtureEmbedding/1.0"

    def log_message(self, _format, *_args):
        return

    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok"})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path not in {"/v1/embeddings", "/embeddings"}:
            self.send_json(404, {"error": "not found"})
            return
        if getattr(self.server, "fault", False):
            self.send_json(503, {"error": "fixture embedding fault"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self.send_json(400, {"error": "invalid json"})
            return
        inputs = payload.get("input", [])
        if isinstance(inputs, str):
            inputs = [inputs]
        self.send_json(
            200,
            {
                "object": "list",
                "data": [
                    {"object": "embedding", "index": index, "embedding": embedding(text)}
                    for index, text in enumerate(inputs)
                ],
                "model": payload.get("model"),
                "usage": {"prompt_tokens": 0, "total_tokens": 0},
            },
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port-file", required=True)
    parser.add_argument("--pid-file", required=True)
    parser.add_argument("--fault", action="store_true")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.fault = args.fault
    Path(args.port_file).write_text(str(server.server_port), encoding="utf-8")
    Path(args.pid_file).write_text(str(os.getpid()), encoding="utf-8")
    server.serve_forever()


if __name__ == "__main__":
    main()
