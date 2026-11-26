"""The integrations: what nevrland asks for something other than a
completion, one class each, all in the one registry (`ALL_INTEGRATIONS`)
— web search, whose one key its section of integrations.toml holds
(`WebSearch`); the sky's own facts (`Astronomy`); the sites that share
character cards (`Cards`); and image generation, its url and key its
section's (`ImageGeneration`). The sky's facts and the card sites are not
`configurable`: the file gets no section for them.

A new integration is a module, a subclass of `Integration` and its place
in the registry.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TypeVar, cast

from nevrland.integrations.astronomy import Astronomy
from nevrland.integrations.base import Integration, IntegrationError
from nevrland.integrations.cards import Cards, CardSourceError
from nevrland.integrations.image_generation import (
    ASPECT_RATIOS,
    IMAGE_MODEL,
    MAX_REFERENCES,
    PROMPT_MODEL,
    RESOLUTIONS,
    ImageGeneration,
)
from nevrland.integrations.web_search import SearchResult, WebSearch
from nevrland.settings.integrations import IntegrationConfig, IntegrationSettings

ALL_INTEGRATIONS: tuple[type[Integration], ...] = (
    WebSearch,
    Astronomy,
    Cards,
    ImageGeneration,
)

_T = TypeVar("_T", bound=Integration)

__all__ = [
    "ALL_INTEGRATIONS",
    "ASPECT_RATIOS",
    "IMAGE_MODEL",
    "MAX_REFERENCES",
    "PROMPT_MODEL",
    "RESOLUTIONS",
    "Astronomy",
    "CardSourceError",
    "Cards",
    "ImageGeneration",
    "Integration",
    "IntegrationConfig",
    "IntegrationError",
    "Integrations",
    "SearchResult",
    "WebSearch",
    "default_sections",
]


@dataclass(frozen=True)
class Integrations:
    """Every integration as the app holds it, by id: each bound to its
    section of integrations.toml, or to the one it is founded with where
    the file has none. A key saved rebinds one (`backend.app.integrations`)."""

    by_id: Mapping[str, Integration]

    @classmethod
    def bind(cls, settings: IntegrationSettings) -> "Integrations":
        sections = settings.integrations
        return cls({c.id: c(sections.get(c.id) or c.default_section()) for c in ALL_INTEGRATIONS})

    def get(self, kind: type[_T]) -> _T:
        """The integration of class `kind`."""
        return cast(_T, self.by_id[kind.id])


def default_sections() -> dict[str, IntegrationConfig]:
    """Every configurable integration's section as founded — what first
    run writes, and what a later launch founds where missing, so the file
    shows where a key goes."""
    return {c.id: c.default_section() for c in ALL_INTEGRATIONS if c.configurable}
