"""Loopback-only OpenAI-compatible embedding/rerank service for CatWiki fixtures."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIMENSIONS = 384
CONCEPTS = {
    "refund": 1,
    "unwanted": 2,
    "damaged": 3,
    "window": 4,
    "days": 5,
    "exception": 6,
    "expense": 7,
    "report": 8,
    "deadline": 9,
    "travel": 10,
    "reimbursement": 11,
    "parental": 12,
    "leave": 13,
    "united": 14,
    "states": 15,
    "germany": 16,
    "sso": 17,
    "enterprise": 18,
    "policy": 19,
    "approved": 20,
    "draft": 21,
    "current": 22,
    "effective": 23,
    "customer": 24,
    "portal": 25,
    "internal": 26,
    "staff": 27,
}


def embedding(text):
    """Return a deterministic local vector with stable concept dimensions."""
    lowered = text.lower()
    vector = [0.0] * DIMENSIONS
    for concept, index in CONCEPTS.items():
        if re.search(rf"\b{re.escape(concept)}\b", lowered):
            vector[index] = 1.0
    # A small lexical component preserves distinctions within a concept without
    # requiring a remote model or introducing random cross-run rankings.
    for token in re.findall(r"[a-z0-9]+", lowered):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = 32 + int.from_bytes(digest[:2], "big") % (DIMENSIONS - 33)
        vector[index] += 0.08 if digest[2] % 2 else -0.08
    vector[-1] = 0.05
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def rerank(query, documents, top_n):
    query_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    scored = []
    for index, document in enumerate(documents):
        terms = set(re.findall(r"[a-z0-9]+", document.lower()))
        overlap = len(query_terms & terms)
        score = overlap / max(len(query_terms), 1)
        scored.append({"index": index, "relevance_score": score})
    scored.sort(key=lambda item: (-item["relevance_score"], item["index"]))
    return scored[:top_n]


class Handler(BaseHTTPRequestHandler):
    server_version = "ABBFixtureAI/1.0"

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
        if self.path not in {"/v1/embeddings", "/embeddings", "/rerank", "/v1/rerank"}:
            self.send_json(404, {"error": "not found"})
            return
        if self.path.endswith("embeddings") and self.server.fault_file.exists():
            self.send_json(503, {"error": "fixture retrieval provider unavailable"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self.send_json(400, {"error": "invalid JSON"})
            return
        if self.path.endswith("embeddings"):
            inputs = payload.get("input", [])
            if isinstance(inputs, str):
                inputs = [inputs]
            data = [
                {"object": "embedding", "index": index, "embedding": embedding(text)}
                for index, text in enumerate(inputs)
            ]
            self.send_json(200, {"object": "list", "data": data, "model": payload.get("model"), "usage": {"prompt_tokens": 0, "total_tokens": 0}})
            return
        results = rerank(
            str(payload.get("query", "")),
            list(payload.get("documents", [])),
            int(payload.get("top_n", len(payload.get("documents", [])))),
        )
        self.send_json(200, {"results": results})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port-file", required=True)
    parser.add_argument("--fault-file", required=True)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.fault_file = Path(args.fault_file)
    Path(args.port_file).write_text(str(server.server_port), encoding="utf-8")
    server.serve_forever()


if __name__ == "__main__":
    main()
