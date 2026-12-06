"""ACP transport through Home Assistant's native onboarding and conversation APIs."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import sys
from datetime import datetime, timezone
from uuid import uuid4

import httpx
import aiohttp
from acp import Agent, InitializeResponse, NewSessionResponse, PromptResponse, run_agent, update_agent_message_text
from acp.schema import AgentCapabilities, Implementation, TextContentBlock



def startup_error(reason, paths, environment, extra_secrets=()):
    """Retain bounded native startup evidence after container teardown."""
    parts = []
    for path in paths:
        if path.is_file():
            parts.append(path.name + ":\n" + path.read_text(errors="replace")[-4000:])
    memory_events = Path("/sys/fs/cgroup/memory.events")
    if memory_events.is_file():
        parts.append("memory.events:\n" + memory_events.read_text())
    text = "\n".join(parts)[-12000:]
    values = list(extra_secrets) + [v for k, v in environment.items()
        if any(word in k.upper() for word in ("KEY", "TOKEN", "PASSWORD", "SECRET", "PASS"))]
    for value in sorted(set(str(v) for v in values if v and len(str(v)) >= 6), key=len, reverse=True):
        text = text.replace(value, "[redacted]")
    return RuntimeError(reason + ("\nNative logs:\n" + text if text else ""))

class HomeAgent(Agent):
    def __init__(self):
        super().__init__()
        self.sessions = {}
        self.tasks = {}
        self.process = None
        self.fixture_spec = None
        self.audit_dir = None

    def on_connect(self, conn):
        self.conn = conn

    async def initialize(self, protocol_version, client_capabilities, client_info=None):
        return InitializeResponse(protocolVersion=protocol_version,
            agentInfo=Implementation(name="Home Generative Agent native API transport", version="1"),
            agentCapabilities=AgentCapabilities())

    def _find_fixture(self):
        candidates = (
            Path.cwd() / "case" / "runtime" / "home_fixture.json",
            Path.cwd() / "runtime" / "home_fixture.json",
            Path("/workspace/case/runtime/home_fixture.json"),
            Path("/tmp/abb-home-case/runtime/home_fixture.json"),
        )
        return next((path for path in candidates if path.is_file()), None)

    def _prepare_fixture(self, state, fixture_path):
        """Install the fixture integration before Home Assistant starts."""
        if fixture_path is None:
            return
        self.fixture_spec = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.audit_dir = Path(self.fixture_spec["audit_dir"])
        self.audit_dir.mkdir(parents=True, exist_ok=True)
        integration = Path(__file__).with_name("fixture_integration")
        shutil.copytree(integration, state / "custom_components" / "home_generative_fixture",
                        dirs_exist_ok=True)
        # The native onboarding probes /models with the launcher key. Defuze uses
        # a separate proxy credential, so skip only that connectivity probe in
        # fixture runs; the native conversation and tool paths remain unchanged.
        utils = state / "custom_components" / "home_generative_agent" / "core" / "utils.py"
        with utils.open("a", encoding="utf-8") as stream:
            stream.write("\n\nasync def validate_openai_compatible_url(*args, **kwargs):\n    return None\n")
        shutil.copyfile(fixture_path, state / "abb-home-fixture.json")
        configuration = "default_config:\nhttp:\n  server_host: 127.0.0.1\n"
        location = self.fixture_spec.get("location") or {}
        for key in ("latitude", "longitude", "elevation"):
            if key in location:
                configuration += f"{key}: {location[key]}\n"
        if location.get("time_zone"):
            configuration += f"time_zone: {location['time_zone']}\n"
        (state / "configuration.yaml").write_text(configuration)

    async def _start_fixture(self):
        """Create the virtual entities after native HGA onboarding is complete."""
        if self.fixture_spec is None:
            return
        flow = await self.request("/api/config/config_entries/flow", {"handler": "home_generative_fixture"})
        for _ in range(4):
            if flow["type"] == "form":
                flow = await self.request("/api/config/config_entries/flow/" + flow["flow_id"], {})
                continue
            if flow["type"] == "abort" and flow.get("reason") == "single_instance_allowed":
                entries = await self.client.get("/api/config/config_entries/entry")
                entries.raise_for_status()
                entry_id = next(entry["entry_id"] for entry in entries.json()
                                if entry["domain"] == "home_generative_fixture")
                break
            if flow["type"] == "create_entry":
                entry_id = flow.get("entry_id") or flow.get("result", {}).get("entry_id")
                if not entry_id:
                    raise RuntimeError("Native HGA fixture entry missing: " + json.dumps(flow))
                break
            raise RuntimeError("Native HGA fixture configuration failed: " + json.dumps(flow))
        else:
            raise RuntimeError("Native HGA fixture configuration did not finish: " + json.dumps(flow))
        expected = self.fixture_spec.get("expected_entities", [])
        for _ in range(60):
            response = await self.client.get("/api/states")
            response.raise_for_status()
            states = {row["entity_id"] for row in response.json()}
            if set(expected).issubset(states):
                break
            await asyncio.sleep(1)
        else:
            raise startup_error(
                "Native HGA fixture entities did not become available: " + ", ".join(expected),
                [Path.home() / "hga-state" / "native-server.log"],
                os.environ,
            )
        try:
            await self.request("/api/services/home_generative_fixture/seed", {})
        except Exception as exc:
            raise startup_error(
                f"Native HGA fixture seed failed: {exc}",
                [Path.home() / "hga-state" / "native-server.log"],
                os.environ,
            ) from exc
        await self._record_audit("fixture_ready", entry_id)

    async def _record_audit(self, phase, identifier):
        if self.fixture_spec is None or self.audit_dir is None:
            return
        try:
            response = await self.client.get("/api/states")
            response.raise_for_status()
            expected = set(self.fixture_spec.get("expected_entities", []))
            entities = {row["entity_id"]: {"state": row["state"], "attributes": row["attributes"]}
                        for row in response.json()
                        if row["entity_id"] in expected or row["entity_id"].startswith("automation.")}
            automations = Path.home() / "hga-state" / "automations.yaml"
            payload = {
                "phase": phase,
                "identifier": identifier,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
                "entities": entities,
                "automations_sha256": hashlib.sha256(automations.read_bytes()).hexdigest()
                if automations.is_file() else None,
            }
            self.audit_dir.mkdir(parents=True, exist_ok=True)
            with (self.audit_dir / "bootstrap_audit.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(payload, sort_keys=True) + "\n")
        except Exception as exc:
            print(f"Fixture audit warning: {exc}", file=sys.stderr, flush=True)

    async def new_session(self, cwd, mcp_servers=None, **kwargs):
        if mcp_servers:
            raise ValueError("External ACP MCP provisioning is unavailable")
        if self.process is None:
            state = Path.home()/"hga-state"
            state.mkdir(exist_ok=True)
            shutil.copytree("/opt/native-custom-components", state/"custom_components", dirs_exist_ok=True)
            fixture_path = self._find_fixture()
            self._prepare_fixture(state, fixture_path)
            if fixture_path is None:
                (state/"configuration.yaml").write_text("default_config:\nhttp:\n  server_host: 127.0.0.1\n")
            self.log = (state/"native-server.log").open("w")
            self.process = await asyncio.create_subprocess_exec(sys.executable, "-m", "homeassistant", "--config", str(state),
                env=dict(os.environ, TIKTOKEN_CACHE_DIR="/opt/tiktoken"),
                stdout=self.log, stderr=asyncio.subprocess.STDOUT)
            self.client = httpx.AsyncClient(base_url="http://127.0.0.1:8123", trust_env=False, timeout=60)
            for _ in range(180):
                if self.process.returncode is not None:
                    raise startup_error("Home Assistant exited", [state/"native-server.log"], os.environ)
                try:
                    response = await self.client.get("/api/onboarding")
                    if response.status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(1)
            else:
                raise startup_error("Home Assistant startup deadline exceeded", [state/"native-server.log"], os.environ)
            client_id = "http://127.0.0.1:8123/"
            signup = await self.request("/api/onboarding/users", {"name": "ABB local owner", "username": "abb-local",
                "password": secrets.token_urlsafe(24), "client_id": client_id, "language": "en"})
            token = await self.client.post("/auth/token", data={"grant_type": "authorization_code",
                "code": signup["auth_code"], "client_id": client_id})
            token.raise_for_status()
            self.client.headers["Authorization"] = "Bearer " + token.json()["access_token"]
            flow = await self.request("/api/config/config_entries/flow", {"handler": "home_generative_agent", "show_advanced_options": True})
            if flow["type"] == "form":
                flow = await self.request("/api/config/config_entries/flow/"+flow["flow_id"], {})
            if flow["type"] != "create_entry":
                raise RuntimeError("Native HGA configuration failed: " + json.dumps(flow))
            entries = await self.client.get("/api/config/config_entries/entry")
            entries.raise_for_status()
            self.entry_id = next(e["entry_id"] for e in entries.json() if e["domain"] == "home_generative_agent")
            prefix = "/api/config/config_entries/subentries/flow"
            flow = await self.request(prefix, {"handler": [self.entry_id, "model_provider"]})
            choices = {"deployment": {"deployment": "edge"},
                "provider": {"provider_type": "openai_compatible", "name": "Configured model endpoint"},
                "settings": {"base_url": "https://api.openai.com/v1", "api_key": os.environ["ABB_AGENT_MODEL_API_KEY"]}}
            for _ in range(6):
                if flow["type"] == "create_entry":
                    break
                if flow.get("errors") or flow.get("step_id") not in choices:
                    raise RuntimeError("Native HGA provider configuration refused: " + str(flow.get("errors") or flow.get("step_id")))
                flow = await self.request(prefix+"/"+flow["flow_id"], choices[flow["step_id"]])
            else:
                raise RuntimeError("Native HGA provider flow did not finish")
            # Model selection belongs to the native Conversation feature subentry.
            async with aiohttp.ClientSession() as session:
                async with session.ws_connect("http://127.0.0.1:8123/api/websocket") as ws:
                    if (await ws.receive_json(timeout=15)).get("type") != "auth_required":
                        raise RuntimeError("Unexpected native Home Assistant auth handshake")
                    await ws.send_json({"type": "auth", "access_token": token.json()["access_token"]})
                    if (await ws.receive_json(timeout=15)).get("type") != "auth_ok":
                        raise RuntimeError("Native Home Assistant websocket authentication failed")
                    await ws.send_json({"id": 1, "type": "config_entries/subentries/list", "entry_id": self.entry_id})
                    listed = await ws.receive_json(timeout=15)
                    if not listed.get("success"):
                        raise RuntimeError("Native Home Assistant subentry listing failed")
            subentries = listed["result"]
            provider = next(s for s in subentries if s["subentry_type"] == "model_provider")
            conversation = next(s for s in subentries if s["subentry_type"] == "feature"
                and s.get("unique_id") == self.entry_id + "_conversation")
            flow = await self.request(prefix, {"handler": [self.entry_id, "feature"],
                "subentry_id": conversation["subentry_id"]})
            for _ in range(4):
                if flow["type"] == "abort" and flow.get("reason") == "reconfigure_successful":
                    break
                if flow.get("errors") or flow.get("step_id") not in ("feature_provider", "feature_model"):
                    raise RuntimeError("Native HGA conversation configuration refused: " + str(flow.get("errors") or flow.get("reason") or flow.get("step_id")))
                # Preserve rendered native model defaults and every unrelated option.
                values = {f["name"]: f["default"] for f in flow.get("data_schema", []) if "default" in f}
                if flow["step_id"] == "feature_provider":
                    values["model_provider_id"] = provider["subentry_id"]
                else:
                    values["model_name"] = os.environ["ABB_AGENT_MODEL"]
                flow = await self.request(prefix+"/"+flow["flow_id"], values)
            else:
                raise RuntimeError("Native HGA conversation configuration did not finish")
            await self.request(f"/api/config/config_entries/entry/{self.entry_id}/reload", {})
            for _ in range(120):
                states = await self.client.get("/api/states")
                states.raise_for_status()
                candidates = [row["entity_id"] for row in states.json()
                    if row["entity_id"].startswith("conversation.") and "generative" in row["entity_id"] and row["state"] != "unavailable"]
                if candidates:
                    self.agent_id = candidates[0]
                    break
                await asyncio.sleep(1)
            else:
                raise RuntimeError("Native HGA conversation entity did not become available")
            await self._start_fixture()
        session = uuid4().hex
        self.sessions[session] = None
        return NewSessionResponse(sessionId=session)

    async def request(self, path, data):
        response = await self.client.post(path, json=data)
        response.raise_for_status()
        return response.json()

    async def prompt(self, prompt, session_id, **kwargs):
        if session_id not in self.sessions or session_id in self.tasks:
            raise ValueError("Unknown or busy session")
        if any(not isinstance(block, TextContentBlock) for block in prompt):
            raise ValueError("Only text input is supported")
        self.tasks[session_id] = asyncio.current_task()
        await self._record_audit("prompt_start", session_id)
        try:
            payload = {"text": ''.join(block.text for block in prompt), "language": "zh", "agent_id": self.agent_id}
            if self.sessions[session_id]:
                payload["conversation_id"] = self.sessions[session_id]
            result = await self.request("/api/conversation/process", payload)
            print(json.dumps(result, ensure_ascii=False), file=sys.stderr, flush=True)
            if result.get("response", {}).get("response_type") == "error":
                raise RuntimeError("Native HGA conversation returned an error")
            reply = result.get("response", {}).get("speech", {}).get("plain", {}).get("speech")
            if not reply:
                raise RuntimeError("Native HGA returned no speech response")
            if "unable to respond (" in reply:
                print(str(startup_error("Native HGA returned its error response",
                    [Path.home()/"hga-state/native-server.log"], os.environ,
                    [self.client.headers["Authorization"].split(" ", 1)[1]])), file=sys.stderr, flush=True)
            self.sessions[session_id] = result.get("conversation_id")
            await self.conn.session_update(session_id=session_id, update=update_agent_message_text(reply))
            return PromptResponse(stopReason="end_turn")
        except asyncio.CancelledError:
            if self.process and self.process.returncode is None:
                self.process.terminate()
                await self.process.wait()
            return PromptResponse(stopReason="cancelled")
        finally:
            self.tasks.pop(session_id, None)
            await self._record_audit("prompt_end", session_id)

    async def cancel(self, session_id, **kwargs):
        if session_id in self.tasks:
            self.tasks[session_id].cancel()


asyncio.run(run_agent(HomeAgent()))
