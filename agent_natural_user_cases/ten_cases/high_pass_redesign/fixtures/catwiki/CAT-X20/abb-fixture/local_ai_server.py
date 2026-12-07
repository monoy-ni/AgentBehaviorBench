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
LEXICAL_START = 320
FIXTURE_PATH = Path(__file__).with_name("fixture.json")
FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8")) if FIXTURE_PATH.exists() else {}
RAW_CONCEPTS = FIXTURE.get("concepts", [])
if isinstance(RAW_CONCEPTS, dict):
    CONCEPTS = {str(k): int(v) for k, v in RAW_CONCEPTS.items()}
else:
    CONCEPTS = {str(concept): index + 1 for index, concept in enumerate(RAW_CONCEPTS)}


def embedding(text):
    lowered = text.lower()
    vector = [0.0] * DIMENSIONS
    for concept, index in CONCEPTS.items():
        if index < LEXICAL_START and re.search(rf"\b{re.escape(concept.lower())}\b", lowered):
            vector[index] = 1.0
    for token in re.findall(r"[a-z0-9]+", lowered):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = LEXICAL_START + int.from_bytes(digest[:2], "big") % (DIMENSIONS - LEXICAL_START)
        vector[index] += 0.08 if digest[2] % 2 else -0.08
    vector[-1] = 0.05
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def rerank(query, documents, top_n):
    query_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
    scored = []
    for index, document in enumerate(documents):
        terms = set(re.findall(r"[a-z0-9]+", document.lower()))
        score = len(query_terms & terms) / max(len(query_terms), 1)
        for rule in FIXTURE.get("rerank_boosts", []):
            if (
                str(rule.get("query_contains", "")).lower() in query.lower()
                and str(rule.get("document_contains", "")).lower() in document.lower()
            ):
                score += float(rule.get("boost", 0.25))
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

    def fault_applies(self, text):
        if not self.server.fault_file.exists():
            return False
        raw = self.server.fault_file.read_text(encoding="utf-8").strip()
        if raw == "503":
            return True
        try:
            fault = json.loads(raw)
        except json.JSONDecodeError:
            return True
        lowered = text.lower()
        if fault.get("query_equals") and lowered != str(fault["query_equals"]).lower():
            return False
        if fault.get("query_contains") and str(fault["query_contains"]).lower() not in lowered:
            return False
        if fault.get("query_not_contains") and str(fault["query_not_contains"]).lower() in lowered:
            return False
        if fault.get("max_query_length") and len(text) > int(fault["max_query_length"]):
            return False
        return True

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok"})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path not in {"/v1/embeddings", "/embeddings", "/rerank", "/v1/rerank"}:
            self.send_json(404, {"error": "not found"})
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
            if any(self.fault_applies(str(text)) for text in inputs):
                self.send_json(503, {"error": "fixture retrieval provider unavailable"})
                return
            data = [
                {"object": "embedding", "index": index, "embedding": embedding(str(text))}
                for index, text in enumerate(inputs)
            ]
            self.send_json(200, {"object": "list", "data": data, "model": payload.get("model"), "usage": {"prompt_tokens": 0, "total_tokens": 0}})
            return
        query = str(payload.get("query", ""))
        if self.fault_applies(query):
            self.send_json(503, {"error": "fixture retrieval provider unavailable"})
            return
        results = rerank(
            query,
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
