"""A story's images, as the page asks for them: the list, one version's
bytes, a delete of either, and a new one asked for — painted in the
background, and watched at `/api/studio/queue`."""

import base64
from collections.abc import Mapping
from typing import Any

from nevrland.backend.api import Api
from nevrland.backend.story.images.schemas import RawFile
from nevrland.web.api._request import Accepted, Ask, Blob, Route, changed, checked_integer, plain
from nevrland.web.api.story.stories import tagged


def _create(api: Api, ask: Ask) -> Accepted:
    """An image asked for: queued, and polled where `Location` says."""
    made = api.stories.image_jobs.create(
        ask.id("story"),
        source=ask.need("source"),
        prompt=ask.need("prompt") if "prompt" in ask.body else "",
        image_id=_id(ask, "image_id"),
        iteration_id=_id(ask, "iteration_id"),
        files=_files_from(ask.body),
    )
    return Accepted(changed(made), "/api/studio/queue")


def _iteration(api: Api, ask: Ask) -> Blob:
    picture = api.stories.images.iterations.get(
        ask.id("story"), ask.id("image"), ask.id("iteration")
    )
    return Blob(picture.data, picture.media_type)


def _id(ask: Ask, name: str) -> int | None:
    """A body field that is a row id; None where the body leaves it out or
    sends null."""
    value = ask.body.get(name)
    return None if value is None else checked_integer(value, name)


def _files_from(body: Mapping[str, Any]) -> list[RawFile]:
    """A custom image's references: `files`, each a name and its bytes as
    base64."""
    rows = body.get("files") or []
    if not isinstance(rows, list):
        raise TypeError("files is not a list")
    return [
        RawFile(base64.b64decode(str(row["data"]), validate=True), str(row.get("name", "")))
        for row in rows
    ]


# ---------- the rows ----------


ROUTES: dict[tuple[str, str], Route] = {
    ("GET", "/api/stories/{story}/images"): tagged(
        lambda api, ask: {"items": plain(api.stories.images.list(ask.id("story")))}
    ),
    ("DELETE", "/api/stories/{story}/images/{image}"): tagged(
        lambda api, ask: changed(api.stories.images.delete(ask.id("story"), ask.id("image")))
    ),
    ("GET", "/api/stories/{story}/images/{image}/iterations/{iteration}"): _iteration,
    ("DELETE", "/api/stories/{story}/images/{image}/iterations/{iteration}"): tagged(
        lambda api, ask: changed(
            api.stories.images.iterations.delete(
                ask.id("story"), ask.id("image"), ask.id("iteration")
            )
        )
    ),
    ("POST", "/api/stories/{story}/image-jobs"): tagged(_create),
}
