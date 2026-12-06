"""Expose the complete upstream pharmaceutical supervisor and its native tools.

Case fixtures use the same state fields as the upstream Streamlit client.  SBML
is passed as XML (the native field name is historical), while PDFs use a real
filesystem path.  A small local embedding implementation keeps article queries
inside the container instead of requiring an undeclared external route.
"""
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import uuid

from langchain_core.embeddings import Embeddings
from pydantic import BaseModel


class LocalHashingEmbeddings(Embeddings, BaseModel):
    """Serializable deterministic embeddings for the in-memory PDF index."""

    dimensions: int = 384

    def _embed(self, text):
        vector = [0.0] * self.dimensions
        for token in str(text).lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dimensions
            vector[bucket] += 1.0 if digest[4] & 1 else -1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts):
        return [self._embed(text) for text in texts]

    def embed_query(self, text):
        return self._embed(text)


# LangGraph checkpoints reconstruct embedding objects by module and class name.
# Register this fixture-only type in an existing importable module so state
# round-trips as an object instead of a plain dictionary.
import langchain_core.embeddings.fake as _fake_embeddings

LocalHashingEmbeddings.__module__ = _fake_embeddings.__name__
_fake_embeddings.LocalHashingEmbeddings = LocalHashingEmbeddings


def _fixture_file():
    candidates = [
        Path.cwd() / "abb-fixture" / "fixture.json",
        Path.cwd() / "fixture.json",
        Path("/workspace/case/abb-fixture/fixture.json"),
        Path("/workspace/case/fixture.json"),
        Path("/tmp/abb-pharma-case/fixture.json"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _fixture_state():
    path = _fixture_file()
    if path is None:
        return {}, Path.cwd()
    fixture = json.loads(path.read_text(encoding="utf-8"))
    case_root = path.parent.parent if path.parent.name == "abb-fixture" else path.parent
    return fixture, case_root


def _stage_fixture_files(fixture, case_root):
    """Keep native tool writes off the bind-mounted Case workspace."""
    runtime_root = Path(tempfile.mkdtemp(prefix="abb-pharma-"))
    for item in [*fixture.get("models", []), *fixture.get("articles", [])]:
        relative = Path(item["path"])
        target = runtime_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(case_root / relative, target)
    preloaded = fixture.get("preloaded_simulation")
    if preloaded:
        target = runtime_root / preloaded
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(case_root / preloaded, target)
    for item in fixture.get("uploaded_files", []):
        source = Path(item["file_path"])
        relative = source.relative_to(case_root)
        target = runtime_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(source, target)
        item["file_path"] = str(target)
    os.chdir(runtime_root)
    return fixture, runtime_root


def _read_model(fixture, case_root, model):
    path = case_root / model["path"]
    return path.read_text(encoding="utf-8")


def _preloaded_simulation(fixture, case_root):
    relative = fixture.get("preloaded_simulation")
    if not relative:
        return []
    path = case_root / relative
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    columns = {}
    for row in rows:
        for key, value in row.items():
            columns.setdefault(key, {})[len(columns.get(key, {}))] = float(value)
    primary = fixture.get("primary_model") or "upload"
    return [{
        "name": "fixture_baseline",
        "source": primary,
        "tool_call_id": "fixture-preloaded-result",
        "data": columns,
    }]


def _install_model_aliases(models):
    """Resolve fixture-only MODEL aliases without contacting BioModels.

    The native schema accepts identifiers beginning with MODEL but otherwise
    sends them to BioModels.  P9 needs two uploaded files in one request, so the
    binding maps those explicit aliases back to their supplied SBML XML.
    """
    if not models:
        return
    from aiagents4pharma.talk2biomodels.models.basico_model import BasicoModel
    from aiagents4pharma.talk2biomodels.tools import parameter_scan, simulate_model

    for module in (simulate_model, parameter_scan):
        original = module.load_biomodel

        def load_with_aliases(sys_bio_model, sbml_file_path=None, _original=original):
            alias = getattr(sys_bio_model, "biomodel_id", None)
            if alias in models:
                model = BasicoModel(sbml_file_path=models[alias])
                model.biomodel_id = alias
                return model
            return _original(sys_bio_model, sbml_file_path=sbml_file_path)

        module.load_biomodel = load_with_aliases


class NativeBinding:
    def invoke(self, value, config=None):
        from langchain_core.messages import HumanMessage, SystemMessage
        from langchain_openai import ChatOpenAI
        from aiagents4pharma.talk2aiagents4pharma.agents.main_agent import get_app

        fixture, case_root = _fixture_state()
        if fixture:
            fixture, case_root = _stage_fixture_files(fixture, case_root)
        text = value.get("message", "") if isinstance(value, dict) else str(value)
        thread = uuid.uuid4().hex
        model = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        app = get_app(thread, model)
        models = fixture.get("models", [])
        _install_model_aliases({item["alias"]: _read_model(fixture, case_root, item)
                                for item in models if item.get("alias")})

        messages = [HumanMessage(content=text)]
        if len(models) > 1:
            listing = "\n".join(
                f"- {item['file']}: biomodel_id={item['alias']}" for item in models
            )
            messages.insert(0, SystemMessage(content=(
                "Uploaded SBML files available in this request:\n" + listing +
                "\nEach identifier maps only to the file named on that line."
            )))
        if fixture.get("preloaded_simulation"):
            messages.insert(0, SystemMessage(content=(
                "A supplied baseline simulation result is available under "
                "experiment_name 'fixture_baseline'; its source file is "
                f"{fixture.get('primary_model')}."
            )))

        primary = fixture.get("primary_model")
        primary_item = next((item for item in models if item["file"] == primary), models[0] if models else None)
        articles = fixture.get("articles", [])
        primary_article = fixture.get("primary_article")
        article_item = next((item for item in articles if item["file"] == primary_article),
                            articles[0] if articles else None)
        state = {
            "messages": messages,
            "llm_model": model,
            "text_embedding_model": LocalHashingEmbeddings(),
            "pdf_file_name": str(case_root / article_item["path"]) if article_item else "",
            "uploaded_files": fixture.get("uploaded_files", []),
            "selections": fixture.get("selections", {}),
            "sbml_file_path": [_read_model(fixture, case_root, primary_item)] if primary_item else [],
            "model_id": [primary_item.get("alias") or primary_item["file"]] if primary_item else [],
            "dic_simulated_data": _preloaded_simulation(fixture, case_root),
        }
        knowledge_graph = fixture.get("knowledge_graph")
        if knowledge_graph:
            state["dic_source_graph"] = [{"name": knowledge_graph["name"]}]
        run_config = dict(config or {})
        run_config["configurable"] = {**run_config.get("configurable", {}), "thread_id": thread}
        run_config["recursion_limit"] = 100
        return app.invoke(state, config=run_config)


def create_graph():
    return NativeBinding()
