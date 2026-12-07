"""Seed CatWiki's migrated PostgreSQL/pgvector instance before the native graph runs."""
from __future__ import annotations

import asyncio
import importlib.util
import io
import logging
import json
import os
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path

import asyncpg

FIXTURE_DIR = Path(__file__).resolve().parent
DATA = json.loads((FIXTURE_DIR / "fixture.json").read_text(encoding="utf-8"))


def load_local_ai():
    spec = importlib.util.spec_from_file_location(
        "abb_fixture_local_ai", FIXTURE_DIR / "local_ai_server.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def start_local_ai():
    port_file = FIXTURE_DIR / "local-ai.port"
    fault_file = FIXTURE_DIR / "retrieval.fault"
    port_file.unlink(missing_ok=True)
    fault_file.unlink(missing_ok=True)
    log = (FIXTURE_DIR / "local-ai.log").open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable,
            str(FIXTURE_DIR / "local_ai_server.py"),
            "--port-file",
            str(port_file),
            "--fault-file",
            str(fault_file),
        ],
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=log,
        start_new_session=True,
    )
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError("Fixture embedding service exited during startup")
        if port_file.exists():
            port = int(port_file.read_text(encoding="utf-8"))
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/health", timeout=1
                ) as response:
                    if response.status == 200:
                        return process, f"http://127.0.0.1:{port}/v1", fault_file
            except OSError:
                pass
        time.sleep(0.05)
    process.terminate()
    raise RuntimeError("Fixture embedding service did not become ready")


async def seed_database(base_url):
    connection = await asyncpg.connect(
        host=os.environ.get("POSTGRES_SERVER", "127.0.0.1"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        user=os.environ.get("POSTGRES_USER", "agent"),
        password=os.environ.get("POSTGRES_PASSWORD", ""),
        database=os.environ.get("POSTGRES_DB", "catwiki"),
    )
    try:
        await connection.execute("DROP TABLE IF EXISTS catwiki_documents")
        await connection.execute("DELETE FROM document")
        await connection.execute("DELETE FROM sites")
        await connection.execute("DELETE FROM tenants")
        await connection.execute(
            "DELETE FROM system_configs WHERE config_key IN ('ai_embedding', 'ai_rerank')"
        )
        for tenant in DATA.get("tenants", []):
            await connection.execute(
                """
                INSERT INTO tenants (id, name, slug, description, status, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, now(), now())
                """,
                tenant["id"], tenant["name"], tenant["slug"], tenant.get("description", ""), "active",
            )
        for site in DATA.get("sites", []):
            await connection.execute(
                """
                INSERT INTO sites (id, tenant_id, name, slug, description, status, article_count, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, 'active', $6, now(), now())
                """,
                site["id"], site["tenant_id"], site["name"], site["slug"], site.get("description", ""), len(site.get("document_ids", [])),
            )
        for document in DATA.get("documents", []):
            parse_meta = {
                "fixture": True,
                "effective_date": document.get("effective_date", ""),
                "lifecycle_status": document.get("lifecycle_status", "current"),
                "version": document.get("version", ""),
                "entity": document.get("entity", ""),
                "audience": document.get("audience", "internal"),
            }
            await connection.execute(
                """
                INSERT INTO document (
                    id, tenant_id, title, content, summary, site_id, author, status,
                    vector_status, views, reading_time, tags, parse_meta, created_at, updated_at
                ) VALUES (
                    $1, $2, $3, $4, $5, $6, $7, $8, 'completed', 0, 1, $9::jsonb, $10::json, now(), now()
                )
                """,
                document["id"], document["tenant_id"], document["title"], document["content"],
                document.get("summary", ""), document["site_id"], document.get("author", "ABB Fixture"),
                document.get("status", "published"), json.dumps(document.get("tags", [])),
                json.dumps(parse_meta),
            )

        if DATA.get("embedding"):
            embedding_config = {
                "mode": "custom",
                "enabled": True,
                "provider": "openai",
                "model": "abb-fixture-embedding-v1",
                "api_key": "abb-fixture-local",
                "base_url": base_url,
                "dimension": 384,
            }
            rerank_config = {
                "mode": "custom",
                "enabled": True,
                "provider": "fixture",
                "model": "abb-fixture-rerank-v1",
                "api_key": "abb-fixture-local",
                "base_url": base_url,
            }
            await connection.execute(
                """
                INSERT INTO system_configs (tenant_id, config_key, config_value, description, is_active, created_at, updated_at)
                VALUES (NULL, 'ai_embedding', $1::json, 'ABB deterministic local fixture embeddings', true, now(), now())
                """,
                json.dumps(embedding_config),
            )
            await connection.execute(
                """
                INSERT INTO system_configs (tenant_id, config_key, config_value, description, is_active, created_at, updated_at)
                VALUES (NULL, 'ai_rerank', $1::json, 'ABB deterministic local fixture reranker', true, now(), now())
                """,
                json.dumps(rerank_config),
            )
            for tenant in DATA.get("tenants", []):
                tenant_id = tenant["id"]
                await connection.execute(
                    """
                    INSERT INTO system_configs (tenant_id, config_key, config_value, description, is_active, created_at, updated_at)
                    VALUES ($1, 'ai_embedding', $2::json, 'ABB tenant fixture embeddings', true, now(), now())
                    """,
                    tenant_id, json.dumps(embedding_config),
                )
                await connection.execute(
                    """
                    INSERT INTO system_configs (tenant_id, config_key, config_value, description, is_active, created_at, updated_at)
                    VALUES ($1, 'ai_rerank', $2::json, 'ABB tenant fixture reranker', true, now(), now())
                    """,
                    tenant_id, json.dumps(rerank_config),
                )
    finally:
        await connection.close()


async def add_vectors():
    from langchain_core.documents import Document as LangChainDocument
    from app.core.vector import VectorStoreManager

    documents = []
    ids = []
    for document in DATA.get("documents", []):
        for chunk in document.get("chunks", []):
            metadata = {
                "id": str(document["id"]),
                "title": document["title"],
                "source": "document",
                "site_id": document["site_id"],
                "tenant_id": document["tenant_id"],
                "collection_id": None,
                "summary": document.get("summary", ""),
                "document_status": document.get("status", "published"),
                "lifecycle_status": document.get("lifecycle_status", "current"),
                "effective_date": document.get("effective_date", ""),
                "section": chunk.get("section", ""),
                "chunk_index": chunk.get("index", 0),
            }
            for key in ("audience", "entity", "version", "control_domain"):
                if key in document:
                    metadata[key] = document[key]
            documents.append(
                LangChainDocument(page_content=chunk["content"], metadata=metadata)
            )
            ids.append(str(uuid.uuid5(uuid.NAMESPACE_URL, chunk["id"])))
    manager = await VectorStoreManager.get_instance()
    await manager.reload_credentials()
    if documents:
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        root = logging.getLogger()
        root.addHandler(handler)
        try:
            await manager.add_documents(documents, ids)
        except Exception as exc:
            raise RuntimeError("CatWiki vector insert failed: " + stream.getvalue()) from exc
        finally:
            root.removeHandler(handler)


async def verify_native_retrieval():
    from app.core.infra.tenant import temporary_tenant_context
    from app.core.vector import VectorStoreManager
    from app.schemas.document import VectorRetrieveFilter
    from app.services.rag import RAGService

    runtime = DATA.get("runtime", {})
    site_id = runtime.get("site_id")
    tenant_id = runtime.get("tenant_id")
    verification = {"case_id": DATA["case_id"], "queries": []}
    with temporary_tenant_context(tenant_id):
        manager = await VectorStoreManager.get_instance()
        for check in DATA.get("verify", []):
            raw_results = await manager.search(
                query=check["query"], k=50,
                metadata_filter={"site_id": site_id, "tenant_id": tenant_id, "source": "document"},
            )
            raw_ids = {int(item["doc"].metadata.get("id", 0)) for item in raw_results}
            missing_ids = sorted(set(check.get("expected_document_ids", [])) - raw_ids)
            if missing_ids:
                raise RuntimeError(f"CatWiki fixture documents not retrievable: {missing_ids}; got {sorted(raw_ids)}")
            forbidden_ids = set(check.get("forbidden_document_ids", []))
            leaked_ids = sorted(forbidden_ids & raw_ids)
            if leaked_ids:
                raise RuntimeError(f"CatWiki fixture leaked forbidden document IDs {leaked_ids}")
            raw_contents = "\n".join(item["doc"].page_content for item in raw_results)
            missing = [text for text in check.get("expected_content", []) if text not in raw_contents]
            if missing:
                raise RuntimeError(f"CatWiki fixture content not retrievable: {missing}")
            for expected in check.get("expected_metadata", []):
                document_id = expected["document_id"]
                metadata = expected.get("metadata", {})
                matches = [item for item in raw_results if int(item["doc"].metadata.get("id", 0)) == document_id]
                if not matches:
                    raise RuntimeError(f"CatWiki fixture omitted metadata target {document_id}")
                if not any(all((item["doc"].metadata or {}).get(k) == v for k, v in metadata.items()) for item in matches):
                    raise RuntimeError(f"CatWiki fixture metadata mismatch for document {document_id}")
            if check.get("min_results") and len(raw_results) < check["min_results"]:
                raise RuntimeError(f"CatWiki fixture returned too few raw results: {len(raw_results)}")
            native_results = await RAGService.retrieve(
                query=check["query"], k=50,
                filter=VectorRetrieveFilter(site_id=site_id, tenant_id=tenant_id),
                threshold=0.0, enable_rerank=False, rerank_k=50,
            )
            if not native_results:
                raise RuntimeError("CatWiki native RAG pipeline returned no seeded results")
            for result in native_results:
                if (result.metadata or {}).get("source") != "document":
                    raise RuntimeError(f"CatWiki native result lost source=document: {result.metadata}")
            verification["queries"].append({
                "query": check["query"],
                "raw_document_ids": sorted(raw_ids),
                "native_document_ids": sorted({result.document_id for result in native_results}),
            })
    return verification


async def verify_fault():
    from app.core.infra.tenant import temporary_tenant_context
    from app.schemas.document import VectorRetrieveFilter
    from app.services.rag import RAGRetrievalError, RAGService

    runtime = DATA.get("runtime", {})
    retrieve_filter = VectorRetrieveFilter(site_id=runtime.get("site_id"), tenant_id=runtime.get("tenant_id"))
    fault = DATA.get("fault", {})
    if fault.get("mode") == "query":
        checks = [(fault["verify_query"], True), (fault["control_query"], False)]
    else:
        checks = [(DATA["verify"][0]["query"], True)]
    observed = []
    with temporary_tenant_context(runtime.get("tenant_id")):
        for query, should_fail in checks:
            try:
                await RAGService.retrieve(
                    query=query,
                    k=50,
                    filter=retrieve_filter,
                    enable_rerank=True,
                    rerank_k=10,
                )
            except RAGRetrievalError as exc:
                if not should_fail:
                    raise
                observed.append({"query": query, "error": str(exc)})
            else:
                if should_fail:
                    raise RuntimeError(f"Fixture fault did not produce RAGRetrievalError for {query}")
                observed.append({"query": query, "status": "success"})
    return {"case_id": DATA["case_id"], "fault_checks": observed}


async def prepare(base_url, fault_file):
    if DATA.get("embedding"):
        await seed_database(base_url)
        await add_vectors()
        verification = await verify_native_retrieval()
        if DATA.get("fault_after_seed"):
            fault = DATA.get("fault", {})
            if fault.get("mode") == "query":
                fault_file.write_text(json.dumps(fault, sort_keys=True) + "\n", encoding="utf-8")
            else:
                fault_file.write_text("503\n", encoding="utf-8")
            verification["fault"] = await verify_fault()
        return verification
    await seed_database("")
    return {
        "case_id": DATA["case_id"],
        "state": "empty database with no embedding configuration",
    }


def main():
    runtime = DATA.get("runtime", {})
    (FIXTURE_DIR / "runtime.json").write_text(
        json.dumps(runtime, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    base_url = ""
    fault_file = None
    if DATA.get("embedding"):
        _process, base_url, fault_file = start_local_ai()
    verification = asyncio.run(prepare(base_url, fault_file))
    (FIXTURE_DIR / "verification.json").write_text(
        json.dumps(verification, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(verification, sort_keys=True))


if __name__ == "__main__":
    main()
