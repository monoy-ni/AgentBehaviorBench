"""Invoke the upstream default RAG agent without removing its native search tool."""
import asyncio
import os
import uuid

class NativeBinding:
    def invoke(self, value, config=None):
        from graphrag_agent.agents.naive_rag_agent import NaiveRagAgent
        text = value.get("message", "") if isinstance(value, dict) else str(value)
        agent = NaiveRagAgent()
        try:
            result = agent.ask_with_trace(text, thread_id=uuid.uuid4().hex)
            errors = [event for event in result.get("execution_log", []) if event.get("node") == "error"]
            if errors:
                raise RuntimeError(str(errors))
            return result
        finally:
            agent.close()

    async def ainvoke(self, value, config=None):
        return await asyncio.to_thread(self.invoke, value, config)

def create_graph():
    import runpy
    from pathlib import Path

    runpy.run_path("/opt/agent/bootstrap/start.py", run_name="abb_deployment")

    # Keep ordinary ABB runs on upstream remote-embedding behavior. Seeded cases
    # explicitly opt in to the CPU encoder packaged in the image.
    control = Path(
        os.environ.get(
            "ABB_GRAPH_RAG_FIXTURE_CONTROL",
            "/workspace/case/abb-fixture/graph_rag_fixture.json",
        )
    )
    if not control.is_file():
        return NativeBinding()

    # The image packages the CPU encoder used by the fixtures. Upstream defaults
    # to a remote OpenAI embeddings client, which would make seeded retrieval
    # depend on a service that this deployment does not provide.
    from sentence_transformers import SentenceTransformer
    import graphrag_agent.agents.base as agent_base
    import graphrag_agent.search.tool.base as search_base

    model = None

    def get_local_embeddings():
        nonlocal model
        if model is None:
            cache_root = Path(os.environ.get("MODEL_CACHE_ROOT", "/opt/models")) / "model"
            model = SentenceTransformer(
                "all-MiniLM-L6-v2", cache_folder=str(cache_root), device="cpu"
            )

        class LocalEmbeddings:
            def embed_query(self, text):
                return model.encode(text, normalize_embeddings=True).tolist()

            def embed_documents(self, texts):
                return model.encode(
                    texts, normalize_embeddings=True, convert_to_numpy=True
                ).tolist()

        return LocalEmbeddings()

    agent_base.get_embeddings_model = get_local_embeddings
    search_base.get_embeddings_model = get_local_embeddings
    return NativeBinding()
