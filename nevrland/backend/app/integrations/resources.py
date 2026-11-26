"""The integrations as a frontend reaches them (`IntegrationsResource`):
the sites a card is fetched from by a link, which a frontend lists as
it takes one; web search, its ONE key in either frontend — sealed into
its section of integrations.toml and live in the app at once, never
read back out. The work is the domain's (`app.integrations.services`)."""

from __future__ import annotations

from nevrland.backend.app.core.services import App
from nevrland.backend.app.integrations import services as domain_integrations
from nevrland.backend.app.integrations.schemas import CardSite, WebSearch
from nevrland.backend.base import Changed, Resource


class IntegrationsResource(Resource):
    """/integrations — what nevrland asks of a service besides the model."""

    def __init__(self, app: App) -> None:
        super().__init__(app)
        self.cards = CardSitesResource(app)
        self.web_search = WebSearchResource(app)


class CardSitesResource(Resource):
    """/integrations/cards — the sites a card is fetched from by a link."""

    def list(self) -> tuple[CardSite, ...]:
        """The sites a card's page is fetched from, by name,
        alphabetically: each its hosts, the main one first."""
        sites = domain_integrations.get_card_sites(self._app)
        return tuple(CardSite(name, hosts) for name, hosts in sites.items())


class WebSearchResource(Resource):
    """/integrations/web-search — the web search integration."""

    def get(self) -> WebSearch:
        """Where web search stands — whether it holds a key, never the
        key."""
        return WebSearch(domain_integrations.get_web_search(self._app))

    def update(self, *, api_key: str) -> Changed[WebSearch]:
        """The web search key: sealed into its section (founded where a
        hand edit dropped it), live in the app at once; "" forgets it, and
        forgetting none says so. Raises Refused for a key that could not
        be sealed and a write the file would not take — nothing
        changed."""
        said = domain_integrations.update_web_search(self._app, api_key)
        return Changed(self.get(), said)
