"""Scenario fixtures: the scripted server and an assembled application."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from nevrland import envvars
from nevrland.providers import ALL_CLIENTS
from scenarios.support.harness import App, launch
from scenarios.support.server import ModelServer


@pytest.fixture(autouse=True)
def _no_shell_keys(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """The developer's own shell keys stay out of every offline scenario:
    a catalog whose variable is set is founded at launch and would then
    be listed over the real internet. The live smokes read them on
    purpose, and a scenario that wants one sets it itself. So does the
    switch that turns the update check off, which its tests expect on."""
    if request.node.get_closest_marker("live"):
        return
    for cls in ALL_CLIENTS.values():
        if cls.env_key:
            monkeypatch.delenv(cls.env_key, raising=False)
    monkeypatch.delenv("NEVRLAND_DISABLE_UPDATE_CHECK", raising=False)


@pytest.fixture(autouse=True)
def checkout(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """No scenario reads the developer's image key: the image studio finds
    its `.env` in a throwaway checkout, which a scenario may write one
    into, and the shell's variable is cleared."""
    folder = tmp_path_factory.mktemp("checkout")
    monkeypatch.setattr("nevrland.backend.app.studio.services.checkout_folder", lambda: folder)
    monkeypatch.delenv(envvars.LITELLM_API_KEY, raising=False)
    return folder


@pytest.fixture
def server() -> Iterator[ModelServer]:
    """A scripted model server, fresh per test — a worker outliving its
    test (shutdown never joins) talks to a dead port instead of leaking
    requests into the next test's recording."""
    fresh = ModelServer()
    yield fresh
    fresh.close()


@pytest.fixture
def app(server: ModelServer, tmp_path: Path) -> Iterator[App]:
    """A freshly launched application over a throwaway home folder."""
    application = launch(tmp_path / "state", server)
    yield application
    application.close()
