"""The integrations, as the page asks for them: the sites a card is
fetched from by a link, listed beside each link field; web search —
whether it holds a key, and its key saved, one box on the Tools tab."""

from nevrland.web.api._request import Route, changed, plain

# ---------- the rows ----------


ROUTES: dict[tuple[str, str], Route] = {
    ("GET", "/api/integrations/cards"): lambda api, ask: {
        "items": plain(api.integrations.cards.list())
    },
    # Whether a key is held — the key's value never crosses.
    ("GET", "/api/integrations/web-search"): lambda api, ask: plain(
        api.integrations.web_search.get()
    ),
    # `need`, not a bare str(): a null here would seal the literal key
    # "None" (`Ask.need`). "" forgets the key.
    ("PATCH", "/api/integrations/web-search"): lambda api, ask: changed(
        api.integrations.web_search.update(api_key=ask.need("api_key"))
    ),
}
