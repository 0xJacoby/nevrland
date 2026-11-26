"""The integrations as a frontend reaches them.

The card sites: the sites a card's link is fetched from, by name,
alphabetically, each with its hosts — what both card dialogs list.

The web search key: ONE box in either frontend, and ONE key — Tavily's
or Exa's, which engine it belongs to told from its shape only when a
search is asked (`integrations.WebSearch`). It goes sealed into the web
search section of integrations.toml, which names no engine, and lives in
the app at once; "" forgets it; a section a hand edit dropped is founded
by the save. The value goes in and never comes back out through a read:
`web_search.get` says only whether a key is held.
"""

import tomllib

import pytest

from nevrland.backend import launch as backend_launch
from nevrland.backend.api import Api
from nevrland.backend.app.integrations.schemas import WebSearch
from nevrland.encryption import unseal
from nevrland.integrations import ImageGeneration, web_search
from scenarios.api.story.test_messages import _after_the_tool
from scenarios.support.harness import App
from scenarios.support.server import ModelServer

SEARCH = "/search"


class TestCardSites:
    def test_the_sites_a_cards_link_is_fetched_from_are_listed_by_name(self, app: App) -> None:
        sites = app.api.integrations.cards.list()
        assert [site.name for site in sites] == sorted(
            (site.name for site in sites), key=str.casefold
        )
        assert all(site.hosts for site in sites)


class TestWebSearchKey:
    def test_nothing_stands_until_a_key_is_saved(self, app: App) -> None:
        assert app.api.integrations.web_search.get() == WebSearch(False)
        file = tomllib.loads(app.paths.integrations_file.read_text(encoding="utf-8"))
        assert file == {
            "web_search": {"api_key": ""},
            "image_generation": {"url": ImageGeneration.endpoint, "api_key": ""},
        }

    def test_a_key_is_sealed_into_the_one_section_whichever_engines(self, app: App) -> None:
        for key in ("tvly-dev-123", "0f3a-2b"):
            app.api.integrations.web_search.update(api_key=f" {key} ")
            assert app.api.integrations.web_search.get() == WebSearch(True)
            raw = app.paths.integrations_file.read_text(encoding="utf-8")
            assert key not in raw  # never plain in the file
            file = tomllib.loads(raw)
            # one section of its own, no engine named in it
            assert set(file) == {"web_search", "image_generation"}
            assert set(file["web_search"]) == {"api_key"}
            assert _unsealed(app, file["web_search"]["api_key"]) == key

    def test_a_search_sends_the_key_saved_at_once(self, app: App) -> None:
        app.api.integrations.web_search.update(api_key="tvly-x")
        assert _key_a_search_sends(app) == "Bearer tvly-x"

    def test_the_next_launch_reads_the_key_back(self, app: App) -> None:
        app.api.integrations.web_search.update(api_key="tvly-x")
        relaunched = backend_launch.open_app(app.paths.root)
        try:
            assert Api(relaunched).integrations.web_search.get() == WebSearch(True)
        finally:
            relaunched.close()

    def test_an_empty_key_forgets_it(self, app: App) -> None:
        app.api.integrations.web_search.update(api_key="tvly-x")
        app.api.integrations.web_search.update(api_key="")
        assert app.api.integrations.web_search.get() == WebSearch(False)
        file = tomllib.loads(app.paths.integrations_file.read_text(encoding="utf-8"))
        assert file["web_search"]["api_key"] == ""
        # forgetting none is a no-op, and says so
        app.api.integrations.web_search.update(api_key="  ")
        assert app.api.integrations.web_search.get() == WebSearch(False)

    def test_a_section_a_hand_edit_dropped_is_founded_by_the_save(self, app: App) -> None:
        app.paths.integrations_file.write_text("# emptied by hand\n", encoding="utf-8")
        app.api.integrations.web_search.update(api_key="tvly-x")
        file = tomllib.loads(app.paths.integrations_file.read_text(encoding="utf-8"))
        assert _unsealed(app, file["web_search"]["api_key"]) == "tvly-x"


@pytest.fixture(autouse=True)
def _services_at_the_scripted_server(server: ModelServer, monkeypatch: pytest.MonkeyPatch) -> None:
    """The search engine at the scripted server's door, never the
    internet — set before the app binds it."""
    door = server.url.removesuffix("/v1")
    monkeypatch.setattr(web_search, "_TAVILY_ENDPOINT", door + SEARCH)


def _unsealed(app: App, value: str) -> str:
    return unseal(value, key_file=app.paths.config_key_file, service=app.paths.keychain_service)


def _key_a_search_sends(app: App) -> str:
    """The credential the engine is asked with when the narrator calls
    for a search: a story with the tool on, a line played."""
    app.api.stories.settings.update(app.ensure_story(), "allow_web_search", enabled=True)
    app.server.script = _after_the_tool(
        "Nothing to find.", first="```nvl-web-search\ntides\n```", marker="Web search"
    )
    app.play("Look it up.")
    asked = app.server.posts.index(SEARCH)
    return app.server.request_headers[asked]["Authorization"]
