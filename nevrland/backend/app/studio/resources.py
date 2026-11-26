"""The image studio as a frontend reaches it: its settings
(`StudioResource`) — what it paints with, the images url, and a key that
goes in and never comes back out — its reference photos
(`ReferencesResource`), and the images being made (`QueueResource`). The
work is the domain's (`app.studio.services`)."""

from __future__ import annotations

from typing import TypeVar

from nevrland.backend.app.core.services import App
from nevrland.backend.app.pictures.schemas import ServedPicture
from nevrland.backend.app.studio import services as domain_studio
from nevrland.backend.app.studio.schemas import (
    ImageQueueReport,
    RawFile,
    Reference,
    StudioSettings,
    as_image_queue_report,
    as_studio_settings,
)
from nevrland.backend.base import UNCHANGED, Changed, Resource, Unchanged, any_thread

T = TypeVar("T")


class StudioResource(Resource):
    """/studio — the image studio's settings."""

    def __init__(self, app: App) -> None:
        super().__init__(app)
        self.references = ReferencesResource(app)
        self.queue = QueueResource(app)

    def get(self) -> StudioSettings:
        """The settings as they stand — where the key comes from, never
        the key."""
        return as_studio_settings(domain_studio.get_studio(self._app))

    def update(
        self,
        *,
        resolution: str | Unchanged = UNCHANGED,
        aspect_ratio: str | Unchanged = UNCHANGED,
        scene_messages: int | Unchanged = UNCHANGED,
        with_last_image: bool | Unchanged = UNCHANGED,
        with_avatars: bool | Unchanged = UNCHANGED,
        art_style: str | Unchanged = UNCHANGED,
        positive: str | Unchanged = UNCHANGED,
        negative: str | Unchanged = UNCHANGED,
        url: str | Unchanged = UNCHANGED,
        api_key: str | Unchanged = UNCHANGED,
    ) -> Changed[StudioSettings]:
        """The fields given, all checked before any is written; `url` ""
        restores the default, `api_key` "" forgets the saved key. Raises
        Invalid for a value it cannot take or nothing to change,
        Unavailable for a file that could not be written."""
        said = domain_studio.update_studio(
            self._app,
            resolution=_given(resolution),
            aspect_ratio=_given(aspect_ratio),
            scene_messages=_given(scene_messages),
            with_last_image=_given(with_last_image),
            with_avatars=_given(with_avatars),
            art_style=_given(art_style),
            positive=_given(positive),
            negative=_given(negative),
            url=_given(url),
            api_key=_given(api_key),
        )
        return Changed(self.get(), said)


class ReferencesResource(Resource):
    """/studio/references — the pictures the studio paints after."""

    def list(self) -> tuple[Reference, ...]:
        """The reference photos, oldest first."""
        return tuple(Reference(each) for each in domain_studio.list_references(self._app))

    def create(self, *, file: RawFile) -> Changed[Reference]:
        """A picture kept as a reference photo. Raises Invalid for one too
        many or a picture that cannot be taken, Unavailable where it
        could not be written."""
        reference_id, said = domain_studio.create_reference(self._app, file)
        return Changed(Reference(reference_id), said)

    def get(self, reference_id: int) -> ServedPicture:
        """A reference photo's bytes. Raises NotFound where there is
        none."""
        return ServedPicture(domain_studio.get_reference(self._app, reference_id), "image/png")

    def delete(self, reference_id: int) -> Changed[None]:
        """Drop a reference photo. Raises NotFound where there is none."""
        return Changed(None, domain_studio.delete_reference(self._app, reference_id))


class QueueResource(Resource):
    """/studio/queue — the images being made, of every story."""

    @any_thread
    def get(self) -> ImageQueueReport:
        """The queue as it stands. Safe from any thread: it reads the
        lock-guarded queue alone, never the store, since the terminal's
        status row asks while a reply holds the app's thread."""
        return as_image_queue_report(domain_studio.get_queue(self._app))


def _given(value: T | Unchanged) -> T | None:
    """A field as the domain takes it: None where it is left as it is."""
    return None if isinstance(value, Unchanged) else value
