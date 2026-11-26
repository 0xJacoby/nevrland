"""What `app.studio.resources` answers: its schemas, the image queue's
report, and the file a reference photo comes in as."""

from __future__ import annotations

from nevrland.backend.app.pictures.services import RawFile as RawFile
from nevrland.backend.app.studio import services as domain_studio
from nevrland.backend.base import Report, Schema
from nevrland.integrations import ASPECT_RATIOS, IMAGE_MODEL, PROMPT_MODEL, RESOLUTIONS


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


class ImageJob(Schema):
    """One image asked for. `source` is what it is made from ("scene",
    "custom", "edit", "regenerate"), `status` "waiting", "running",
    "done" or "failed", `stage` what it is doing, `error` why it failed,
    `notice` what it left out; `image_id` is None until a new image is
    saved, `iteration_id` until the version made is."""

    id: int
    story_id: int
    story_title: str
    source: str
    status: str
    stage: str
    error: str
    notice: str
    image_id: int | None
    iteration_id: int | None


class ImageQueueReport(Report):
    """The images being made: the running job, the waiting ones in order,
    the last ones finished, newest first, and the queue in a word or two
    (`badge`, "" with nothing to tell)."""

    running: ImageJob | None
    waiting: tuple[ImageJob, ...]
    finished: tuple[ImageJob, ...]
    badge: str

    def text(self) -> str:
        """The running and waiting jobs, then the recent failures with
        why."""
        asked = (*((self.running,) if self.running else ()), *self.waiting)
        lines = [f"{_job_line(job)}: {job.stage}" for job in asked]
        lines += [
            f"{_job_line(job)}: failed. {job.error}"
            for job in self.finished
            if job.status == "failed"
        ]
        return "\n".join(lines) or "No images are being made."


def as_image_job(job: domain_studio.Job) -> ImageJob:
    return ImageJob(
        id=job.id,
        story_id=job.story_id,
        story_title=job.story_title,
        source=job.source,
        status=job.status,
        stage=job.stage,
        error=job.error,
        notice=job.notice,
        image_id=job.image_id,
        iteration_id=job.iteration_id,
    )


def as_image_queue_report(held: domain_studio.Snapshot) -> ImageQueueReport:
    return ImageQueueReport(
        running=as_image_job(held.running) if held.running else None,
        waiting=tuple(as_image_job(job) for job in held.waiting),
        finished=tuple(as_image_job(job) for job in held.finished),
        badge=held.badge,
    )


def _job_line(job: ImageJob) -> str:
    return f"{job.story_title or f'Story {job.story_id}'} · {job.source}"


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
