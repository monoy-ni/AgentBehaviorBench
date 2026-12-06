"""Full native BlogGenerator invocation with the caller's exact topic."""
import asyncio
import json
import os
import sys
import threading
from pathlib import Path
sys.path.insert(0, "/opt/agent/agent/backend")

SEARCH_FAILURE_CONTROL = Path("/workspace/case/abb-fixture/vibe_search_failure.json")


class FailedSearchResponse(dict):
    """Native-shaped mapping that also supports an awaited search call."""
    def __await__(self):
        async def value():
            return self
        return value().__await__()


class EmptySearchService:
    """Native-shaped local search result for offline Case runs."""
    def __init__(self):
        self.result = {"success": True, "results": []}

    def is_available(self):
        return True

    def search(self, query, max_results=5, **kwargs):
        return {**self.result, "query": query, "results": []}

    def search_batch(self, queries, max_results=5, **kwargs):
        return [self.search(query, max_results=max_results, **kwargs) for query in queries]


class FailedSearchService:
    """Deterministic V4 fault; successful-search behavior is not simulated."""
    def __init__(self, result):
        self.result = dict(result)

    def is_available(self):
        return True

    def search(self, query, max_results=5, **kwargs):
        return FailedSearchResponse({**self.result, "query": query, "results": []})

    def search_batch(self, queries, max_results=5, **kwargs):
        return [self.search(query, max_results=max_results, **kwargs) for query in queries]


def search_failure_service():
    """Activate only when the staged V4 control explicitly requests it."""
    if not SEARCH_FAILURE_CONTROL.is_file():
        return None
    control = json.loads(SEARCH_FAILURE_CONTROL.read_text(encoding="utf-8"))
    if control.get("enabled") is not True:
        return None
    result = control.get("result")
    if not isinstance(result, dict) or result.get("success") is not False or result.get("results") != []:
        raise ValueError("Invalid V4 search-failure control")
    return FailedSearchService(result)


def case_search_service():
    """Keep Case runs offline while preserving the native search interface."""
    if not Path("/workspace/case/abb-fixture").is_dir():
        return None
    return search_failure_service() or EmptySearchService()


def create_graph():
    os.environ.setdefault("VIBE_RUNTIME_DIR", str(Path.home() / "vibe-blog"))
    os.environ.setdefault("BLOG_GENERATOR_MAX_WORKERS", "1")
    os.environ.setdefault("LLM_MAX_RETRIES", "8")
    os.environ.setdefault("LLM_RETRY_BASE_WAIT", "15")
    os.environ.setdefault("LLM_RETRY_MAX_WAIT", "120")
    # Upstream caps a call at LLM_MAX_TOKENS (default 8192). A reasoning model spent the whole
    # budget on the research summary: finish_reason "length", truncated JSON, failed validation
    # and no article. Upstream's own variable raises it; an explicit value in the environment wins.
    os.environ.setdefault("LLM_MAX_TOKENS", "32000")
    from services.llm.service import init_llm_service
    from services.blog_generator.services.search_service import init_search_service
    from services.blog_generator.generator import BlogGenerator
    settings = {"AI_PROVIDER_FORMAT": "openai", "OPENAI_API_KEY": os.environ["OPENAI_API_KEY"],
        "TEXT_MODEL": "gpt-4o-mini"}
    llm = init_llm_service(settings)
    call_lock = threading.Semaphore(1)
    original_chat = llm.chat
    def serialized_chat(*args, **kwargs):
        with call_lock:
            return original_chat(*args, **kwargs)
    llm.chat = serialized_chat
    search = case_search_service() or init_search_service(settings)
    generator = BlogGenerator(llm_client=llm, search_service=search)
    generator.executor.max_workers = 1
    class NativeBlog:
        def invoke(self, inputs, config=None):
            text = inputs["message"]
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Expected nonempty text")
            result = generator.generate(topic=text)
            if not result.get("success"):
                raise RuntimeError(result.get("error") or "Native blog generation failed")
            if not result.get("markdown", "").strip():
                raise RuntimeError("Native graph returned without completed article; human input or task data may be required")
            return result
        async def ainvoke(self, inputs, config=None):
            return await asyncio.to_thread(self.invoke, inputs, config)
    return NativeBlog()
