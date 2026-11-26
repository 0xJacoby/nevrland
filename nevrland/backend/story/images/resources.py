"""A story's images as a frontend reaches them: listed and deleted
(`ImagesResource`), each version of one served and deleted
(`IterationsResource`), and a new one asked for (`ImageJobsResource`) —
painted in the background, watched at `api.studio.queue`. The work is the
domain's (`story.images.services`)."""

from __future__ import annotations

from collections.abc import Sequence

from nevrland.backend.app.core.services import App
from nevrland.backend.app.pictures.schemas import ServedPicture
from nevrland.backend.app.studio.schemas import ImageJob, as_image_job
from nevrland.backend.base import Changed, Resource
from nevrland.backend.story.images import services as domain_images
from nevrland.backend.story.images.schemas import Image, RawFile, as_image


class ImagesResource(Resource):
    """/stories/{story}/images — the pictures painted of a story."""

    def __init__(self, app: App) -> None:
        super().__init__(app)
        self.iterations = IterationsResource(app)

    def list(self, story_id: int) -> list[Image]:
        """A story's images, newest first. Raises NotFound for a story
        that is not there."""
        return [as_image(held) for held in domain_images.list_images(self._app, story_id)]

    def delete(self, story_id: int, image_id: int) -> Changed[None]:
        """Drop an image and every version of it. Raises NotFound where it
        is not there, Unavailable where it could not be removed."""
        return Changed(None, domain_images.delete_image(self._app, story_id, image_id))


class IterationsResource(Resource):
    """/stories/{story}/images/{image}/iterations — an image's versions."""

    def get(self, story_id: int, image_id: int, iteration_id: int) -> ServedPicture:
        """A version's bytes. Raises NotFound where it is not there."""
        data = domain_images.get_iteration(self._app, story_id, image_id, iteration_id)
        return ServedPicture(data, "image/png")

    def delete(self, story_id: int, image_id: int, iteration_id: int) -> Changed[None]:
        """Drop one version — the image with its last. Raises as an
        image's delete does."""
        said = domain_images.delete_iteration(self._app, story_id, image_id, iteration_id)
        return Changed(None, said)


class ImageJobsResource(Resource):
    """/stories/{story}/image-jobs — the images asked for."""

    def create(
        self,
        story_id: int,
        *,
        source: str,
        prompt: str = "",
        image_id: int | None = None,
        iteration_id: int | None = None,
        files: Sequence[RawFile] = (),
    ) -> Changed[ImageJob]:
        """Ask for an image, answered at once, queued: from the story's
        current scene (`source` "scene"), from `prompt` and `files`
        ("custom"), from a version of an image changed as `prompt` says
        ("edit": `image_id`, and `iteration_id`, the newest where None), or
        an image's newest version painted again ("regenerate"). Raises
        NotFound for a story, image or version that is not there, Invalid
        for what cannot be taken, Conflict with no key and for what is
        being painted already."""
        job, said = domain_images.create_job(
            self._app,
            story_id,
            source=source,
            prompt=prompt,
            image_id=image_id,
            iteration_id=iteration_id,
            files=files,
        )
        return Changed(as_image_job(job), said)
