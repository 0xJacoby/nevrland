"""The integrations as the app holds them. The card sites: each by its
name with the hosts its pages are fetched from, the card integration's
own (`integrations.Cards`). Web search: its one key, sealed into the web
search section of integrations.toml and bound in the app at once; which
engine it belongs to is the integration's own business
(`integrations.WebSearch`). A url or a key of any integration is
written into its section by the one door, `write_section`."""

import tomllib
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

from nevrland.backend.app.core.services import App
from nevrland.backend.errors import Unavailable
from nevrland.encryption import SealedError, seal
from nevrland.formatting import toml_scalar
from nevrland.integrations import Cards, Integration, IntegrationConfig, WebSearch
from nevrland.settings.integrations import section_block
from nevrland.settings.migrations import surgery

# ---------- the card sites ----------


def get_card_sites(app: App) -> dict[str, tuple[str, ...]]:
    """The sites a card's page is fetched from, by name, alphabetically:
    each its hosts, the main one first."""
    return app._integrations.get(Cards).sites()


# ---------- web search ----------


def get_web_search(app: App) -> bool:
    """Whether web search holds a key — never the key."""
    return bool(app._integrations.get(WebSearch).api_key)


def update_web_search(app: App, api_key: str) -> str:
    """The web search key: sealed into its section (founded where a hand
    edit dropped it), live in the app at once; "" forgets it, and
    forgetting none says so — the sentence that says which. Raises
    Refused for a key that could not be sealed and a write the file would
    not take — nothing changed."""
    key = api_key.strip()
    if not key:
        return _forget_web_search_key(app)
    write_section(app, WebSearch, api_key=key)
    return "Saved web search key."


def _forget_web_search_key(app: App) -> str:
    """Forget the key — file and app both, or neither."""
    if not app._integrations.get(WebSearch).api_key:
        return "No web search key to clear."
    write_section(
        app,
        WebSearch,
        api_key="",
        failed="Not forgotten — integrations.toml could not be written.",
    )
    return "Cleared web search key."


# ---------- an integration's section ----------


def write_section(
    app: App,
    kind: type[Integration],
    *,
    url: str | None = None,
    api_key: str | None = None,
    failed: str = "Not saved — integrations.toml could not be written.",
) -> None:
    """The url and the key given, written into `kind`'s section of
    integrations.toml (founded where a hand edit dropped it) — the key
    sealed, "" forgetting it — and the integration bound anew in the app,
    what is not given kept. Raises Unavailable, `failed` its sentence for
    a write the file would not take: file and app both change, or
    neither."""
    rows = {} if url is None else {"url": url}
    if api_key is not None:
        try:
            rows["api_key"] = api_key and seal(
                api_key, key_file=app._paths.config_key_file, service=app._paths.keychain_service
            )
        except SealedError as e:
            raise Unavailable(f"Save failed: {e}") from e
    path = app._paths.integrations_file
    changes = [surgery.ensure_section(kind.id, section_block(kind.default_section()))]
    changes += [
        surgery.set_key(kind.id, key, f"{key} = {toml_scalar(value)}")
        for key, value in rows.items()
    ]
    # False for a file that already reads so, too
    if not surgery.update_settings_file(path, app._paths.config_backups_dir, changes) and not (
        _holds(path, kind.id, rows)
    ):
        raise Unavailable(failed)
    standing = app._integrations
    held = standing.get(kind)
    bound = kind(
        IntegrationConfig(
            kind.id,
            held.url if url is None else url,
            held.api_key if api_key is None else api_key,
        )
    )
    app._integrations = replace(standing, by_id={**standing.by_id, kind.id: bound})


def _holds(path: Path, section: str, rows: Mapping[str, str]) -> bool:
    """Whether the file's `[section]` reads as `rows` say."""
    try:
        held = tomllib.loads(path.read_text(encoding="utf-8")).get(section)
    except (OSError, ValueError):
        return False
    return isinstance(held, dict) and all(held.get(key) == value for key, value in rows.items())
