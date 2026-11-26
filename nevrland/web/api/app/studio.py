"""The image studio, as the page asks for it: its settings read and
saved — the key goes in and never comes back — its reference photos,
listed, added from a file's bytes, served and dropped, and the images
being made."""

import base64
from collections.abc import Callable
from typing import Any, TypeVar

from nevrland.backend.api import UNCHANGED, Api, Unchanged
from nevrland.backend.app.studio.schemas import RawFile
from nevrland.web.api._request import Ask, Blob, Created, Route, changed, plain, unqueued

T = TypeVar("T")


def _update(api: Api, ask: Ask) -> dict[str, Any]:
    return changed(
        api.studio.update(
            resolution=_given(ask, "resolution", ask.need),
            aspect_ratio=_given(ask, "aspect_ratio", ask.need),
            scene_messages=_given(ask, "scene_messages", ask.integer),
            with_last_image=_given(ask, "with_last_image", ask.flag),
            with_avatars=_given(ask, "with_avatars", ask.flag),
            art_style=_given(ask, "art_style", ask.need),
            positive=_given(ask, "positive", ask.need),
            negative=_given(ask, "negative", ask.need),
            url=_given(ask, "url", ask.need),
            api_key=_given(ask, "api_key", ask.need),
        )
    )


def _add_reference(api: Api, ask: Ask) -> Created:
    row = ask.body["file"]
    file = RawFile(base64.b64decode(str(row["data"]), validate=True), str(row.get("name", "")))
    made = api.studio.references.create(file=file)
    return Created(changed(made), f"/api/studio/references/{made.value.id}")


def _reference(api: Api, ask: Ask) -> Blob:
    picture = api.studio.references.get(ask.id("reference"))
    return Blob(picture.data, picture.media_type)


def _queue(api: Api, ask: Ask) -> dict[str, Any]:
    """The images being made: the facts, and the report's text, which the
    page shows as it is."""
    report = api.studio.queue.get()
    return {**plain(report), "text": report.text()}


def _given(ask: Ask, name: str, read: Callable[[str], T]) -> T | Unchanged:
    """A body field read by `read` where the body names it."""
    return read(name) if name in ask.body else UNCHANGED


# ---------- the rows ----------


ROUTES: dict[tuple[str, str], Route] = {
    ("GET", "/api/studio"): lambda api, ask: plain(api.studio.get()),
    ("PATCH", "/api/studio"): _update,
    ("GET", "/api/studio/references"): lambda api, ask: {
        "items": plain(api.studio.references.list())
    },
    ("POST", "/api/studio/references"): _add_reference,
    ("GET", "/api/studio/references/{reference}"): _reference,
    ("DELETE", "/api/studio/references/{reference}"): lambda api, ask: changed(
        api.studio.references.delete(ask.id("reference"))
    ),
    ("GET", "/api/studio/queue"): unqueued(_queue),
}
