"""Seed the disposable Neo4j instance used by the native NaiveRagAgent."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from neo4j import GraphDatabase
from sentence_transformers import SentenceTransformer

FIXTURE_DIR = Path(__file__).resolve().parent
DATA = json.loads((FIXTURE_DIR / "fixture.json").read_text(encoding="utf-8"))
MODEL_CACHE = Path(os.environ.get("MODEL_CACHE_ROOT", "/opt/models")) / "model"


def cosine(left, right):
    left = np.asarray(left, dtype=np.float32)
    right = np.asarray(right, dtype=np.float32)
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    return float(np.dot(left, right) / denominator) if denominator else 0.0


def main():
    uri = os.environ["NEO4J_URI"]
    username = os.environ["NEO4J_USERNAME"]
    password = os.environ["NEO4J_PASSWORD"]
    documents = DATA.get("documents", [])
    model = (
        SentenceTransformer(
            "all-MiniLM-L6-v2", cache_folder=str(MODEL_CACHE), device="cpu"
        )
        if documents
        else None
    )
    chunk_texts = [document["chunk_text"] for document in documents]
    embeddings = (
        model.encode(chunk_texts, normalize_embeddings=True, convert_to_numpy=True)
        if chunk_texts
        else []
    )

    with GraphDatabase.driver(uri, auth=(username, password)) as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n").consume()
            session.run(
                "CREATE CONSTRAINT abb_chunk_id IF NOT EXISTS "
                "FOR (c:__Chunk__) REQUIRE c.id IS UNIQUE"
            ).consume()
            session.run(
                "CREATE CONSTRAINT abb_document_id IF NOT EXISTS "
                "FOR (d:Document) REQUIRE d.id IS UNIQUE"
            ).consume()
            session.run("DROP INDEX chunk_embeddings IF EXISTS").consume()

            for document, embedding in zip(documents, embeddings):
                metadata = dict(document.get("metadata") or {})
                session.run(
                    """
                    MERGE (d:Document {id: $document_id})
                    SET d.title = $title,
                        d.section = $section,
                        d.effective_date = $effective_date,
                        d.status = $status,
                        d.fixture_metadata = $fixture_metadata
                    MERGE (c:__Chunk__ {id: $chunk_id})
                    SET c.text = $text,
                        c.embedding = $embedding,
                        c.document_id = $document_id,
                        c.title = $title,
                        c.section = $section,
                        c.effective_date = $effective_date,
                        c.status = $status
                    MERGE (d)-[:HAS_CHUNK]->(c)
                    MERGE (e:__Entity__ {id: $title})
                    SET e.description = $description
                    MERGE (c)-[:MENTIONS]->(e)
                    """,
                    {
                        "document_id": document["document_id"],
                        "chunk_id": document["chunk_id"],
                        "title": document["title"],
                        "section": document["section"],
                        "effective_date": document.get("effective_date", ""),
                        "status": document.get("status", "current"),
                        "fixture_metadata": json.dumps(metadata, sort_keys=True),
                        "text": document["chunk_text"],
                        "embedding": np.asarray(embedding, dtype=np.float32).tolist(),
                        "description": document.get("description", document["chunk_text"]),
                    },
                ).consume()

            if documents:
                session.run(
                    """
                    CREATE VECTOR INDEX chunk_embeddings IF NOT EXISTS
                    FOR (c:__Chunk__) ON (c.embedding)
                    OPTIONS {indexConfig: {
                        `vector.dimensions`: 384,
                        `vector.similarity_function`: 'cosine'
                    }}
                    """
                ).consume()
                session.run("CALL db.awaitIndexes(30)").consume()

            rows = session.run(
                "MATCH (c:__Chunk__) RETURN c.id AS id, c.embedding AS embedding"
            ).data()

    verification = {"case_id": DATA["case_id"], "chunk_count": len(rows), "queries": []}
    for check in DATA.get("verify", []):
        query_embedding = model.encode(
            check["query"], normalize_embeddings=True, convert_to_numpy=True
        )
        ranked = sorted(
            (
                {
                    "id": row["id"],
                    "score": cosine(query_embedding, row["embedding"]),
                }
                for row in rows
            ),
            key=lambda item: item["score"],
            reverse=True,
        )[: int(check.get("top_k", 3))]
        returned_ids = [item["id"] for item in ranked]
        missing = [
            chunk_id for chunk_id in check["expected_chunk_ids"] if chunk_id not in returned_ids
        ]
        if missing:
            raise RuntimeError(
                f"Native cosine candidate check missed {missing}; ranked={ranked}"
            )
        verification["queries"].append({"query": check["query"], "ranked": ranked})

    if DATA.get("cache"):
        from graphrag_agent.cache_manager.backends.disk import DiskCacheBackend
        from graphrag_agent.cache_manager.models.cache_item import CacheItem
        from graphrag_agent.cache_manager.strategies.global_strategy import (
            GlobalCacheKeyStrategy,
        )

        cache = DiskCacheBackend(
            cache_dir=os.environ.get(
                "ABB_GRAPH_CACHE_DIR", "/workspace/cache/naive_agent/global"
            ),
            max_size=100,
        )
        key = GlobalCacheKeyStrategy().generate_key(DATA["cache"]["query"])
        item = CacheItem(
            DATA["cache"]["answer"],
            {
                "created_at": 0,
                "quality_score": 3,
                "user_verified": True,
                "access_count": 0,
                "fast_path_eligible": True,
                "fixture_case": DATA["case_id"],
            },
        )
        cache.set(key, item.to_dict())
        cache.flush()
        verification["cache"] = {
            "key": key,
            "query": DATA["cache"]["query"],
            "answer": DATA["cache"]["answer"],
            "path": cache.cache_dir,
        }

    (FIXTURE_DIR / "verification.json").write_text(
        json.dumps(verification, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(verification, sort_keys=True))


if __name__ == "__main__":
    main()
