"""Model servers behind the OpenAI wire protocol.

One secret per module: `http` is the one transport and the only home
of httpx, `errors` what can go wrong, named, `openai/` the protocol
as a client — `models` the half about models (the listing, the one
model, its facts and state, load and unload), `completion` the half
that is the wire (the streams, the counts), `dictation` the half that
writes a recording down, and `client` the identity every engine
subclasses (the section name, the key and its account, the three
halves it owns) — `registry` the lookup, the fan-out and the
probe, `smoothing` the jitter buffer, and `clients/` one engine per
module.

`ProviderConfig` lives in `settings.providers` (provider settings are
settings) and is re-exported here as part of this package's own
signatures; the request log arrives as a sink protocol, and no file is
ever read or written by this package.
"""

from nevrland.providers.errors import (
    DeclinedError,
    ProviderError,
    StatusError,
    UnauthorizedError,
    UnreachableError,
)
from nevrland.providers.openai import reasoning, templates
from nevrland.providers.openai.auth import KeySource, OpenAIAuth
from nevrland.providers.openai.client import OpenAIClient, ProviderCapabilities
from nevrland.providers.openai.completion import (
    Bounds,
    Chunk,
    OpenAICompletion,
    PicturesRide,
    Reasoning,
    Reply,
    RequestSink,
    Stats,
    Text,
)
from nevrland.providers.openai.dictation import OpenAIDictation
from nevrland.providers.openai.models import (
    Locality,
    ModelCapabilities,
    ModelInfo,
    ModelKind,
    ModelState,
    OpenAIModels,
)
from nevrland.providers.openai.requests import Image, WireMessage
from nevrland.providers.registry import (
    ALL_CLIENTS,
    Probe,
    ProbeStatus,
    ProviderFailure,
    ProviderInfo,
    Registry,
    autoconfigure,
    probe,
)
from nevrland.settings.providers import ProviderConfig

__all__ = [
    "ALL_CLIENTS",
    "Bounds",
    "Chunk",
    "DeclinedError",
    "Image",
    "KeySource",
    "Locality",
    "ModelCapabilities",
    "ModelInfo",
    "ModelKind",
    "ModelState",
    "OpenAIAuth",
    "OpenAIClient",
    "OpenAICompletion",
    "OpenAIDictation",
    "OpenAIModels",
    "PicturesRide",
    "Probe",
    "ProbeStatus",
    "ProviderCapabilities",
    "ProviderConfig",
    "ProviderError",
    "ProviderFailure",
    "ProviderInfo",
    "Reasoning",
    "Registry",
    "Reply",
    "RequestSink",
    "Stats",
    "StatusError",
    "Text",
    "UnauthorizedError",
    "UnreachableError",
    "WireMessage",
    "autoconfigure",
    "probe",
    "reasoning",
    "templates",
]
