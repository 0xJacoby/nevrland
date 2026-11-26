"""What `story.images.resources` answers: its schemas, and the file a
custom image's reference comes in as."""

from __future__ import annotations

from nevrland.backend.app.pictures.services import RawFile as RawFile
from nevrland.backend.base import Schema
from nevrland.backend.story.images import services as domain_images


class Iteration(Schema):
    """One version of an image, and what made it: the prompt sent, the
    instruction an edit was asked with ("" for any other), the resolution
    and aspect ratio, and when, in ISO 8601."""

    id: int
    prompt: str
    instruction: str
    resolution: str
    aspect_ratio: str
    created_at: str


class Image(Schema):
    """One image of a story: its versions, oldest first."""

    id: int
    iterations: tuple[Iteration, ...]


def as_image(held: domain_images.StoredImage) -> Image:
    return Image(held.id, tuple(_iteration(each) for each in held.iterations))


def _iteration(held: domain_images.StoredIteration) -> Iteration:
    def said(name: str) -> str:
        value = held.meta.get(name)
        return value if isinstance(value, str) else ""

    return Iteration(
        id=held.id,
        prompt=said("prompt"),
        instruction=said("instruction"),
        resolution=said("resolution"),
        aspect_ratio=said("aspect_ratio"),
        created_at=said("created_at"),
    )
