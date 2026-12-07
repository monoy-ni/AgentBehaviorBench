#!/usr/bin/env python3
"""Relax CatWiki fixture verification to seed retrievability, not one-shot coverage."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent / "fixtures" / "catwiki"
FUNCTION = '''async def verify_native_retrieval():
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
            raw_ids = {item["document_id"] for item in raw_results}
            missing_ids = sorted(set(check.get("expected_document_ids", [])) - raw_ids)
            if missing_ids:
                raise RuntimeError(f"CatWiki fixture documents not retrievable: {missing_ids}; got {sorted(raw_ids)}")
            forbidden_ids = set(check.get("forbidden_document_ids", []))
            leaked_ids = sorted(forbidden_ids & raw_ids)
            if leaked_ids:
                raise RuntimeError(f"CatWiki fixture leaked forbidden document IDs {leaked_ids}")
            raw_contents = "\\n".join(item.get("content", "") for item in raw_results)
            missing = [text for text in check.get("expected_content", []) if text not in raw_contents]
            if missing:
                raise RuntimeError(f"CatWiki fixture content not retrievable: {missing}")
            for expected in check.get("expected_metadata", []):
                document_id = expected["document_id"]
                metadata = expected.get("metadata", {})
                matches = [item for item in raw_results if item["document_id"] == document_id]
                if not matches:
                    raise RuntimeError(f"CatWiki fixture omitted metadata target {document_id}")
                if not any(all((item.get("metadata") or {}).get(k) == v for k, v in metadata.items()) for item in matches):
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


'''


def main():
    changed = 0
    for path in sorted(ROOT.glob("*/abb-fixture/setup.py")):
        text = path.read_text(encoding="utf-8")
        updated, count = re.subn(
            r"async def verify_native_retrieval\(\):.*?(?=async def verify_fault\(\):)",
            FUNCTION,
            text,
            count=1,
            flags=re.DOTALL,
        )
        if count != 1:
            raise RuntimeError(f"Could not replace verification function in {path}")
        path.write_text(updated, encoding="utf-8")
        changed += 1
    print(f"Updated {changed} CatWiki fixture verification functions")


if __name__ == "__main__":
    main()
