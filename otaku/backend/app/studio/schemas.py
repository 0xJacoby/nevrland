"""What `app.studio.resources` answers: its schemas, and the file a
reference photo comes in as."""

from __future__ import annotations

from otaku.backend.app.pictures.services import RawFile as RawFile
from otaku.backend.app.studio import services as domain_studio
from otaku.backend.base import Schema
from otaku.integrations import ASPECT_RATIOS, IMAGE_MODEL, PROMPT_MODEL, RESOLUTIONS


class StudioSettings(Schema):
    """The image studio's settings: what it paints with, the three texts
    it adds to a prompt, the images url, where the key comes from
    (`key_source`: "saved", "environment", "env file", "" for none — never
    the key), the values the first two settings take, and the two models
    asked."""

    resolution: str
    aspect_ratio: str
    scene_messages: int
    with_last_image: bool
    with_avatars: bool
    art_style: str
    positive: str
    negative: str
    url: str
    key_source: str
    resolutions: tuple[str, ...]
    aspect_ratios: tuple[str, ...]
    image_model: str
    prompt_model: str


class Reference(Schema):
    """A reference photo, by its id."""

    id: int


def as_studio_settings(held: domain_studio.Studio) -> StudioSettings:
    painting = held.painting
    return StudioSettings(
        resolution=painting.resolution,
        aspect_ratio=painting.aspect_ratio,
        scene_messages=painting.scene_messages,
        with_last_image=painting.with_last_image,
        with_avatars=painting.with_avatars,
        art_style=held.art_style,
        positive=held.positive,
        negative=held.negative,
        url=held.url,
        key_source=held.key_source,
        resolutions=RESOLUTIONS,
        aspect_ratios=ASPECT_RATIOS,
        image_model=IMAGE_MODEL,
        prompt_model=PROMPT_MODEL,
    )
