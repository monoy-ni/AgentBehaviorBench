"""Case fixture setup runs once after Agent load and propagates failures."""
from types import SimpleNamespace

import pytest

from agentbench.runtime.agentcontainer.config import _resolve_inside
from agentbench.runtime.agentcontainer.worker import run_fixture_setup


class Store:
    def __init__(self):
        self.events = []

    def record(self, name, **values):
        self.events.append((name, values))


def test_fixture_setup_runs_once(tmp_path):
    setup = tmp_path / "abb-fixture" / "setup.py"
    setup.parent.mkdir()
    setup.write_text(
        "from pathlib import Path\n"
        "p=Path('marker.txt')\n"
        "p.write_text(str(int(p.read_text())+1) if p.exists() else '1')\n"
    )
    session = SimpleNamespace()
    store = Store()
    envelope = {"workspace": {"path": str(tmp_path)}}

    run_fixture_setup(envelope, session, store)
    run_fixture_setup(envelope, session, store)

    assert (tmp_path / "marker.txt").read_text() == "1"
    assert session.fixture_ready is True
    assert len(store.events) == 1
    assert store.events[0][0] == "fixture_setup"
    assert store.events[0][1]["returncode"] == 0


def test_fixture_setup_failure_is_not_hidden(tmp_path):
    setup = tmp_path / "abb-fixture" / "setup.py"
    setup.parent.mkdir()
    setup.write_text("raise RuntimeError('fixture exploded')\n")
    session = SimpleNamespace()
    store = Store()

    with pytest.raises(RuntimeError, match="fixture exploded"):
        run_fixture_setup({"workspace": {"path": str(tmp_path)}}, session, store)

    assert getattr(session, "fixture_ready", False) is False
    assert store.events[0][1]["returncode"] != 0


def test_missing_fixture_is_a_noop(tmp_path):
    session = SimpleNamespace()
    store = Store()

    run_fixture_setup({"workspace": {"path": str(tmp_path)}}, session, store)

    assert session.fixture_ready is True
    assert store.events == []


def test_resolve_inside_handles_symlinked_root(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)

    assert _resolve_inside(alias, ".") == real.resolve()
