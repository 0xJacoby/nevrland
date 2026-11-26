"""The pictures painted of a story: asked for, listed, served and deleted.

An image is asked for on the app's thread (`create_job`): checked, what it
is made from taken as it stands then — the scene's messages, the prompt,
the uploads — and queued (`app.image_queue`). The job runs on the queue's
thread and reaches the store through `App.run` alone: the settings, the
cast, the saved locations, the key and the reference pictures are read when
it starts, the models are asked off the app's thread, and the image is
saved in one unit, only where its story — and for a new version its image —
still stands.

Its sources: `scene`, the story's last messages turned into a prompt by
the prompt model, which also names where the scene is — a place the story
has no background of is painted first, empty of characters, saved, and sent
along, as a saved one is; `custom`, the reader's own prompt over the
reader's own uploads; `edit`, a version of an image changed as an
instruction says; `regenerate`, the newest version's prompt and references
painted again."""

import datetime
import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from nevrland.backend.app import gallery
from nevrland.backend.app.core.services import App
from nevrland.backend.app.gallery import StoredImage as StoredImage
from nevrland.backend.app.gallery import StoredIteration as StoredIteration
from nevrland.backend.app.gallery import StoredLocation
from nevrland.backend.app.image_queue import Job, Report
from nevrland.backend.app.pictures.services import RawFile, read_picture, reference_copy
from nevrland.backend.app.studio import services as studio
from nevrland.backend.errors import (
    NO_SUCH_STORY,
    Conflict,
    Invalid,
    NotFound,
    Refused,
    StoppingError,
    Unavailable,
)
from nevrland.backend.story.lore.services import list_characters
from nevrland.integrations import MAX_REFERENCES, ImageGeneration, IntegrationError
from nevrland.store.schema import Character, Message

_SOURCES = ("scene", "custom", "edit", "regenerate")
_SCENE_KINDS = ("dialogue", "narration")
_SCENE_SYSTEM = (
    "You write prompts for an image generator. From the story's latest messages, write one "
    "vivid, self-contained description of the current moment as an image prompt: who is there, "
    "what they look like, what they are doing, where they are, the light and the mood. The "
    "generator reads nothing but your prompt. List the names of the characters visible in the "
    "picture, spelled as the cast spells them. Say where the scene happens: location_name, a "
    "short name for the place, and location_description, what the place itself looks like, with "
    "nobody in it. Reuse a saved location's name exactly when the scene is in one of them; give "
    "a new name only for a place not listed; give an empty name when the place is unknown."
)
_SCENE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "prompt": {"type": "string"},
        "characters": {"type": "array", "items": {"type": "string"}},
        "location_name": {"type": "string"},
        "location_description": {"type": "string"},
    },
    "required": ["prompt", "characters", "location_name", "location_description"],
    "additionalProperties": False,
}
# What each kind of reference is called in the prompt.
_LABELS = {"setting": "style reference", "iteration": "previous image", "upload": "reference"}
_NO_KEY = (
    "No image API key: set LITELLM_API_KEY in .env, or save a key in the image studio settings."
)
_NO_SUCH_IMAGE = "No such image."
_NO_SUCH_VERSION = "No such version of this image."
_NO_SCENE = "No messages to paint yet — send a message first."


@dataclass(frozen=True)
class _Request:
    """An image as asked for, taken when it was: `prompt` the reader's own
    — the custom prompt, or an edit's instruction — `iteration_id` the
    version an edit changes, `messages` the scene's, `uploads` the JPEGs
    sent along."""

    story_id: int
    source: str
    prompt: str = ""
    image_id: int | None = None
    iteration_id: int | None = None
    messages: tuple[Message, ...] = ()
    uploads: tuple[bytes, ...] = ()


@dataclass(frozen=True)
class _Reads:
    """What a job reads as it starts: the settings, the key, the service to
    ask and the story's saved locations."""

    held: studio.Studio
    key: str
    service: ImageGeneration
    locations: tuple[StoredLocation, ...]


@dataclass(frozen=True)
class _Written:
    """What the prompt model read in a scene: the prompt, the names of the
    characters in it, and the place — "" where it knows none."""

    prompt: str
    names: tuple[str, ...]
    location_name: str
    location_description: str


@dataclass(frozen=True)
class _Location:
    """The place a scene's image is painted in: its slug and its name."""

    slug: str
    name: str


# ---------- asking for one ----------


def create_job(
    app: App,
    story_id: int,
    *,
    source: str,
    prompt: str = "",
    image_id: int | None = None,
    iteration_id: int | None = None,
    files: Sequence[RawFile] = (),
) -> tuple[Job, str]:
    """Queue an image of a story: the job as queued, and the sentence.
    `source` says what it is made from; `prompt` is the custom prompt or
    the edit's instruction; `image_id` is the image an edit or a
    regeneration makes a new version of, `iteration_id` the version an edit
    changes (the newest where None); `files` are a custom image's
    references. Raises NotFound for a story, image or version that is not
    there; Invalid for an unknown source, an empty prompt where one is
    asked, too many files or one that is no picture, and a scene with
    nothing to read; Conflict with no key, for a scene being painted
    already, and for an image being given a new version."""
    story = app._store.stories.get(story_id)
    if story is None:
        raise NotFound(NO_SUCH_STORY)
    if source not in _SOURCES:
        raise Invalid(f"Unknown image source: {source}. One of {', '.join(_SOURCES)}.")
    request = _Request(story_id, source)
    if source in ("edit", "regenerate"):
        image = _need_image(app, story_id, image_id)
        if iteration_id is not None:
            _need_iteration(image, iteration_id)
        request = replace(
            request,
            image_id=image.id,
            iteration_id=iteration_id if iteration_id is not None else image.iterations[-1].id,
        )
    prompt = prompt.strip()
    if source in ("custom", "edit"):
        if not prompt:
            raise Invalid("Write a prompt first." if source == "custom" else "Say what to change.")
        request = replace(request, prompt=prompt)
    if len(files) > MAX_REFERENCES:
        raise Invalid(f"At most {MAX_REFERENCES} pictures go with a prompt.")
    if source == "custom":
        uploads = tuple(reference_copy(read_picture(file).data) for file in files)
        request = replace(request, uploads=uploads)
    digest = ""
    if source == "scene":
        count = studio.get_studio(app).painting.scene_messages
        messages = select_scene(app._store.stories.get_messages(story_id), count)
        if not messages:
            raise Invalid(_NO_SCENE)
        request = replace(request, messages=messages)
        digest = scene_digest(messages)
    if not studio.get_key(app)[0]:
        raise Conflict(_NO_KEY)
    job, ahead = app._image_queue.add(
        Job(
            story_id=story_id,
            story_title=story.title or "",
            source=source,
            work=lambda report: _work(app, request, report),
            image_id=request.image_id,
            digest=digest,
        )
    )
    return job, f"Queued: {ahead} ahead of it." if ahead else "Painting started."


# ---------- the pictures ----------


def list_images(app: App, story_id: int) -> list[StoredImage]:
    """A story's images, newest first, each with its versions oldest first.
    Raises NotFound for a story that is not there."""
    if not app._store.stories.exists(story_id):
        raise NotFound(NO_SUCH_STORY)
    return gallery.list_images(app._paths.gallery_dir, story_id)


def get_iteration(app: App, story_id: int, image_id: int, iteration_id: int) -> bytes:
    """A version's PNG. Raises NotFound where the story, the image or the
    version is not there."""
    _need_iteration(_need_image(app, story_id, image_id), iteration_id)
    found = gallery.read_iteration(app._paths.gallery_dir, story_id, image_id, iteration_id)
    if found is None:
        raise NotFound(_NO_SUCH_VERSION)
    return found[0]


def delete_image(app: App, story_id: int, image_id: int) -> str:
    """Drop an image and every version of it, and the sentence. Raises
    NotFound where it is not there, Unavailable where it could not be
    removed."""
    _need_image(app, story_id, image_id)
    try:
        gallery.delete_image(app._paths.gallery_dir, story_id, image_id)
    except OSError as e:
        raise Unavailable(f"Not deleted — the image could not be removed: {e}") from e
    return "Image deleted."


def delete_iteration(app: App, story_id: int, image_id: int, iteration_id: int) -> str:
    """Drop one version of an image — the image with its last — and the
    sentence. Raises as `delete_image` does."""
    _need_iteration(_need_image(app, story_id, image_id), iteration_id)
    try:
        gallery.delete_iteration(app._paths.gallery_dir, story_id, image_id, iteration_id)
    except OSError as e:
        raise Unavailable(f"Not deleted — the version could not be removed: {e}") from e
    return "Version deleted."


def _need_image(app: App, story_id: int, image_id: int | None) -> StoredImage:
    for image in list_images(app, story_id):
        if image.id == image_id:
            return image
    raise NotFound(_NO_SUCH_IMAGE)


def _need_iteration(image: StoredImage, iteration_id: int) -> StoredIteration:
    for iteration in image.iterations:
        if iteration.id == iteration_id:
            return iteration
    raise NotFound(_NO_SUCH_VERSION)


# ---------- what is asked of the models ----------


def select_scene(chain: Sequence[Message], count: int) -> tuple[Message, ...]:
    """The messages a scene is painted from: the last `count` of the
    chain's played ones — dialogue and narration, nothing else."""
    return tuple([row for row in chain if row.kind in _SCENE_KINDS][-count:])


def scene_digest(messages: Sequence[Message]) -> str:
    """A scene's fingerprint: the SHA-256 of its messages' ids and bodies,
    in order."""
    held = json.dumps([[row.id, row.body] for row in messages])
    return hashlib.sha256(held.encode("utf-8")).hexdigest()


def scene_text(
    cast: Sequence[Character],
    messages: Sequence[Message],
    *,
    locations: Sequence[tuple[str, str]] = (),
    art_style: str,
    positive: str,
    negative: str,
) -> str:
    """What the prompt model reads: the cast, the saved locations (name,
    description), the studio's texts, then the messages, each as
    `role: text`; what is empty left out."""
    parts = []
    if cast:
        lines = ["Cast:"]
        for each in cast:
            aliases = f" (also {', '.join(each.aliases)})" if each.aliases else ""
            described = f": {each.description}" if each.description else ""
            lines.append(f"- {each.name}{aliases}{described}")
        parts.append("\n".join(lines))
    if locations:
        lines = ["Saved locations:"]
        lines += [f"- {name}: {text}" if text else f"- {name}" for name, text in locations]
        parts.append("\n".join(lines))
    parts += _texts(art_style, positive, negative)
    parts.append("\n\n".join(f"{row.role}: {row.body}" for row in messages))
    return "\n\n".join(parts)


def compose_prompt(
    base: str, *, art_style: str, positive: str, negative: str, labels: Sequence[str]
) -> str:
    """The prompt the image model reads: `base`, the studio's texts that
    say something, and the attached images named in their order."""
    parts = [base.strip(), *_texts(art_style, positive, negative)]
    if labels:
        parts.append(f"Attached images, in order: {', '.join(labels)}.")
    return "\n\n".join(parts)


def edit_prompt(instruction: str) -> str:
    """An edit's instruction as the base of its prompt."""
    return (
        f"Edit the first attached image: {instruction.rstrip('.')}. Keep everything else unchanged."
    )


def location_prompt(description: str) -> str:
    """A place's description as the base of its background's prompt."""
    return (
        f"A background of {description.rstrip('.')}. The empty place only: no people, "
        "no characters, no creatures."
    )


def order_references(
    *,
    edited: tuple[int, int] | None = None,
    settings: Sequence[int] = (),
    location: str = "",
    portraits: Sequence[tuple[str, str]] = (),
    previous: tuple[int, int] | None = None,
    uploads: Sequence[str] = (),
) -> tuple[list[dict[str, object]], int]:
    """The pictures to send, in their order, as an image's record names
    them: the version being edited (image id, version id), the settings'
    references (their ids), the scene's location (its slug), the portraits
    (file, character's name), the previous image, the uploads (their
    digests) — cut at the most one request takes, and how many were left
    out."""

    def version(found: tuple[int, int]) -> dict[str, object]:
        return {"kind": "iteration", "image_id": found[0], "iteration_id": found[1]}

    records: list[dict[str, object]] = [version(edited)] if edited else []
    records += [{"kind": "setting", "id": each} for each in settings]
    records += [{"kind": "location", "slug": location}] if location else []
    records += [{"kind": "portrait", "file": file, "name": name} for file, name in portraits]
    records += [version(previous)] if previous else []
    records += [{"kind": "upload", "file": each} for each in uploads]
    return records[:MAX_REFERENCES], max(0, len(records) - MAX_REFERENCES)


def _texts(art_style: str, positive: str, negative: str) -> list[str]:
    """The studio's three texts as paragraphs, the empty ones left out."""
    named = (("Art style", art_style), ("Include", positive), ("Avoid", negative))
    return [f"{label}: {text.strip()}" for label, text in named if text.strip()]


# ---------- the job ----------


def _work(app: App, request: _Request, report: Report) -> None:
    """A job's work, on the queue's thread. Whatever ends it early is
    raised as the sentence to show; a bug is recorded too."""
    try:
        _paint(app, request, report)
    except (Refused, StoppingError):  # a closing app is nobody's fault
        raise
    except IntegrationError as e:
        raise Unavailable(f"Not painted: {e}.") from e
    except Exception as e:
        path = app.record_crash("image job", e)
        where = f" — the details are in {path}" if path else ""
        raise Unavailable(f"The image failed unexpectedly{where}.") from e


def _paint(app: App, request: _Request, report: Report) -> None:
    reads = app.run(lambda: _read(app, request.story_id))
    painting = reads.held.painting
    uploads = {gallery.upload_digest(data): data for data in request.uploads}
    instruction = request.prompt if request.source == "edit" else ""
    left_out = 0
    location = None
    if request.source == "regenerate":
        meta = app.run(lambda: _newest_meta(app, request))
        base, instruction, records = _stored_ask(meta)
    else:
        names: Sequence[str] = ()
        base = request.prompt
        if request.source == "scene":
            report(stage="Writing the prompt")
            written = _written_prompt(app, request, reads)
            base, names = written.prompt, written.names
            location = _location(app, request, reads, written, report)
        elif request.source == "edit":
            base = edit_prompt(request.prompt)
        slug = location.slug if location else ""
        records, left_out = app.run(
            lambda: _references(app, request, reads.held, names, slug, tuple(uploads))
        )
    found = app.run(lambda: _load(app, request, records, uploads))
    if request.source == "edit" and (not found or found[0][0] != records[0]):
        raise NotFound(_NO_SUCH_VERSION)
    sent = [record for record, _ in found]
    prompt = base
    if request.source != "regenerate":
        prompt = _composed(base, reads, sent, location)
    report(stage="Painting the image", notice=_notice(left_out, len(records) - len(sent)))
    png = _generated(reads, prompt, found)
    meta = {
        "prompt": prompt,
        "instruction": instruction,
        "resolution": painting.resolution,
        "aspect_ratio": painting.aspect_ratio,
        "created_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "references": sent,
    }
    image_id, iteration_id = app.run(lambda: _save(app, request, png, meta))
    report(image_id=image_id, iteration_id=iteration_id)


def _read(app: App, story_id: int) -> _Reads:
    if not app._store.stories.exists(story_id):  # deleted while waiting: nothing is asked
        raise NotFound(NO_SUCH_STORY)
    key = studio.get_key(app)[0]
    if not key:
        raise Conflict(_NO_KEY)
    return _Reads(
        studio.get_studio(app),
        key,
        app._integrations.get(ImageGeneration),
        tuple(gallery.list_locations(app._paths.gallery_dir, story_id)),
    )


def _written_prompt(app: App, request: _Request, reads: _Reads) -> _Written:
    """The scene as the prompt model reads it."""
    cast = app.run(lambda: list_characters(app, request.story_id))
    text = scene_text(
        cast,
        request.messages,
        locations=[
            (_said(each.meta, "name") or each.slug, _said(each.meta, "description"))
            for each in reads.locations
        ],
        art_style=reads.held.art_style,
        positive=reads.held.positive,
        negative=reads.held.negative,
    )
    answer = reads.service.complete_json(_SCENE_SYSTEM, text, _SCENE_SCHEMA, api_key=reads.key)
    prompt, names = answer.get("prompt"), answer.get("characters")
    if not isinstance(prompt, str) or not prompt.strip():
        raise Unavailable("Not painted: the prompt model wrote no prompt.")
    if not isinstance(names, list):
        names = []
    return _Written(
        prompt,
        tuple(name for name in names if isinstance(name, str)),
        _said(answer, "location_name").strip(),
        _said(answer, "location_description").strip(),
    )


def _said(held: Mapping[str, object], name: str) -> str:
    """The text held under `name`, "" where there is none."""
    value = held.get(name)
    return value if isinstance(value, str) else ""


def _location(
    app: App, request: _Request, reads: _Reads, written: _Written, report: Report
) -> _Location | None:
    """The place a scene is in: a saved one, or a new one, painted and saved
    now; None where its name leaves no slug."""
    slug = gallery.location_slug(written.location_name)
    if not slug:
        return None
    for each in reads.locations:
        if each.slug == slug:
            return _Location(slug, _said(each.meta, "name") or written.location_name)
    report(stage="Painting the location")
    records = app.run(lambda: order_references(settings=studio.list_references(app))[0])
    found = app.run(lambda: _load(app, request, records, {}))
    description = written.location_description or written.location_name
    prompt = _composed(location_prompt(description), reads, [record for record, _ in found])
    png = _generated(reads, prompt, found)
    app.run(
        lambda: _save_location(
            app, request.story_id, png, written.location_name, description, prompt
        )
    )
    return _Location(slug, written.location_name)


def _references(
    app: App,
    request: _Request,
    held: studio.Studio,
    names: Sequence[str],
    location: str,
    uploads: Sequence[str],
) -> tuple[list[dict[str, object]], int]:
    """The pictures a new prompt sends, and how many were left out
    (`order_references`). A custom image sends its uploads alone."""
    if request.source == "custom":
        return order_references(uploads=uploads)
    settings = studio.list_references(app)
    if request.source == "edit":
        assert request.image_id is not None and request.iteration_id is not None
        return order_references(edited=(request.image_id, request.iteration_id), settings=settings)
    portraits: dict[int, tuple[str, str]] = {}  # by character: one named twice rides once
    for name in names if held.painting.with_avatars else ():
        for each in list_characters(app, request.story_id, name=name):
            card = app._store.cards.get(each.card_id) if each.card_id is not None else None
            if card is not None and card.portraits:
                portraits[each.id] = (card.portraits[0].file, each.name)
    images = gallery.list_images(app._paths.gallery_dir, request.story_id)
    newest = (images[0].id, images[0].iterations[-1].id) if images else None
    return order_references(
        settings=settings,
        location=location,
        portraits=tuple(portraits.values()),
        previous=newest if held.painting.with_last_image else None,
    )


def _newest_meta(app: App, request: _Request) -> dict[str, object]:
    """What made the newest version of the image a regeneration paints."""
    return _need_image(app, request.story_id, request.image_id).iterations[-1].meta


def _stored_ask(meta: Mapping[str, object]) -> tuple[str, str, list[dict[str, object]]]:
    """A saved version's prompt, instruction and references. Raises
    Unavailable where it holds no prompt."""
    prompt, instruction, records = (
        meta.get("prompt"),
        meta.get("instruction"),
        meta.get("references"),
    )
    if not isinstance(prompt, str) or not prompt:
        raise Unavailable("Not painted: the image's newest version has no prompt saved.")
    return (
        prompt,
        instruction if isinstance(instruction, str) else "",
        [each for each in records if isinstance(each, dict)] if isinstance(records, list) else [],
    )


def _load(
    app: App,
    request: _Request,
    records: Sequence[dict[str, object]],
    uploads: Mapping[str, bytes],
) -> list[tuple[dict[str, object], bytes]]:
    """Each record's picture, in order; one that is gone is passed over."""
    root, story_id = app._paths.gallery_dir, request.story_id
    found = []
    for record in records:
        data: bytes | None = None
        match record:
            case {"kind": "setting", "id": int(reference_id)}:
                data = gallery.read_reference(root, reference_id)
            case {"kind": "location", "slug": str(slug)}:
                place = gallery.read_location(root, story_id, slug)
                data = place[0] if place is not None else None
            case {"kind": "portrait", "file": str(file)}:
                picture = app._store.files.get_picture(file)
                data = picture[0] if picture is not None else None
            case {"kind": "iteration", "image_id": int(image), "iteration_id": int(version)}:
                iteration = gallery.read_iteration(root, story_id, image, version)
                data = iteration[0] if iteration is not None else None
            case {"kind": "upload", "file": str(name)}:
                data = uploads.get(name)
                if data is None and request.image_id is not None:
                    data = gallery.read_upload(root, story_id, request.image_id, name)
        if data is not None:
            found.append((record, data))
    return found


def _composed(
    base: str,
    reads: _Reads,
    sent: Sequence[Mapping[str, object]],
    location: _Location | None = None,
) -> str:
    """`base` finished with the studio's texts and the names of what is sent
    (`compose_prompt`)."""
    return compose_prompt(
        base,
        art_style=reads.held.art_style,
        positive=reads.held.positive,
        negative=reads.held.negative,
        labels=[_label(record, location.name if location else "") for record in sent],
    )


def _generated(
    reads: _Reads, prompt: str, found: Sequence[tuple[dict[str, object], bytes]]
) -> bytes:
    """One picture painted over `found`'s, in the settings' shape and size,
    as a PNG."""
    answered = reads.service.generate(
        prompt,
        aspect_ratio=reads.held.painting.aspect_ratio,
        resolution=reads.held.painting.resolution,
        references=[(reference_copy(data), "image/jpeg") for _, data in found],
        api_key=reads.key,
    )
    try:
        return studio.as_png(answered)
    except (OSError, ValueError, SyntaxError) as e:
        raise Unavailable("Not painted: the service answered with no readable picture.") from e


def _label(record: Mapping[str, object], location: str) -> str:
    """What a reference is called in the prompt; `location` is the name of
    the scene's place."""
    if record["kind"] == "location":
        return f"the location, {location}"
    if record["kind"] == "portrait":
        return f"portrait of {record.get('name', '')}"
    return _LABELS[str(record["kind"])]


def _notice(left_out: int, gone: int) -> str:
    """What the request goes without, "" for nothing."""
    said = []
    if left_out:
        said.append(f"Left out {_pictures(left_out)}: at most {MAX_REFERENCES} are sent.")
    if gone:
        said.append(f"Skipped {_pictures(gone)} no longer there.")
    return " ".join(said)


def _pictures(count: int) -> str:
    return f"{count} reference picture{'' if count == 1 else 's'}"


def _save_location(
    app: App, story_id: int, png: bytes, name: str, description: str, prompt: str
) -> None:
    """A place's background saved, where its story still stands."""
    if not app._store.stories.exists(story_id):
        raise NotFound(NO_SUCH_STORY)
    try:
        gallery.add_location(
            app._paths.gallery_dir,
            story_id,
            png,
            name=name,
            description=description,
            prompt=prompt,
        )
    except OSError as e:
        raise Unavailable(f"Not saved — the location could not be written: {e}") from e


def _save(app: App, request: _Request, png: bytes, meta: Mapping[str, object]) -> tuple[int, int]:
    """The version saved, where its story — and for a new version its image
    — still stands; the image's id and the version's."""
    if request.image_id is not None:
        _need_image(app, request.story_id, request.image_id)
    elif not app._store.stories.exists(request.story_id):
        raise NotFound(NO_SUCH_STORY)
    try:
        return gallery.add_iteration(
            app._paths.gallery_dir,
            request.story_id,
            request.image_id,
            png,
            meta,
            request.uploads,
        )
    except OSError as e:
        raise Unavailable(f"Not saved — the image could not be written: {e}") from e
