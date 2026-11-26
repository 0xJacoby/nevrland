"""The image studio's settings, operated. What it paints with is
state.toml's `[studio]` (`settings.state.StudioState`); the three texts
it adds to a prompt may need sealing, so they are the settings table's;
the images url and a saved key are `[image_generation]`'s in
integrations.toml, the key sealed. The key in force (`get_key`) is the
first of the saved one, the environment's and the `.env`'s in a git
checkout — read at each use, never kept, logged or answered. The
reference photos are the gallery's files (`app.gallery`), the images
being made the image queue's (`app.image_queue`)."""

import io
import os
from dataclasses import dataclass, replace
from typing import Any
from urllib.parse import urlsplit

from PIL import Image

from nevrland import envvars
from nevrland.backend.app import gallery
from nevrland.backend.app.core.services import App
from nevrland.backend.app.image_queue import Job as Job
from nevrland.backend.app.image_queue import Snapshot as Snapshot
from nevrland.backend.app.integrations.services import write_section
from nevrland.backend.app.pictures.services import RawFile, read_picture
from nevrland.backend.errors import Invalid, NotFound, Unavailable
from nevrland.integrations import ASPECT_RATIOS, MAX_REFERENCES, RESOLUTIONS, ImageGeneration
from nevrland.settings.state import StudioState
from nevrland.update import checkout_folder

_MAX_TEXT = 4000  # characters of one of the three texts
_MIN_MESSAGES, _MAX_MESSAGES = 1, 100
# The settings table's keys for the three texts.
_ART_STYLE_KEY = "studio_art_style"
_POSITIVE_KEY = "studio_positive"
_NEGATIVE_KEY = "studio_negative"
_NO_SUCH_REFERENCE = "No such reference photo."


@dataclass(frozen=True)
class Studio:
    """The studio's settings as they stand: what it paints with, its three
    texts, the images url in force and where the key comes from — "saved",
    "environment", "env file", "" for none — never the key."""

    painting: StudioState
    art_style: str
    positive: str
    negative: str
    url: str
    key_source: str


# ---------- the settings ----------


def get_studio(app: App) -> Studio:
    """The settings as their files and the store stand now."""
    return Studio(
        painting=_in_force(app._state_config().studio),
        art_style=app._store.settings.get(_ART_STYLE_KEY),
        positive=app._store.settings.get(_POSITIVE_KEY),
        negative=app._store.settings.get(_NEGATIVE_KEY),
        url=app._integrations.get(ImageGeneration).url,
        key_source=get_key(app)[1],
    )


def update_studio(
    app: App,
    *,
    resolution: str | None = None,
    aspect_ratio: str | None = None,
    scene_messages: int | None = None,
    with_last_image: bool | None = None,
    with_avatars: bool | None = None,
    art_style: str | None = None,
    positive: str | None = None,
    negative: str | None = None,
    url: str | None = None,
    api_key: str | None = None,
) -> str:
    """The settings given, written where each persists, and the sentence.
    An empty `url` restores the default; an empty `api_key` forgets the
    saved one. Every value is checked before any is written. Raises
    Invalid for a value it cannot take or nothing to change, Unavailable
    for a file that could not be written."""
    painting: dict[str, Any] = {
        name: value
        for name, value in (
            ("resolution", resolution),
            ("aspect_ratio", aspect_ratio),
            ("scene_messages", scene_messages),
            ("with_last_image", with_last_image),
            ("with_avatars", with_avatars),
        )
        if value is not None
    }
    texts = [
        (key, label, text)
        for key, label, text in (
            (_ART_STYLE_KEY, "art style", art_style),
            (_POSITIVE_KEY, "positive prompt", positive),
            (_NEGATIVE_KEY, "negative prompt", negative),
        )
        if text is not None
    ]
    if not painting and not texts and url is None and api_key is None:
        raise Invalid("Nothing to change.")
    if resolution is not None and resolution not in RESOLUTIONS:
        raise Invalid(f"Unknown resolution: {resolution}. One of {', '.join(RESOLUTIONS)}.")
    if aspect_ratio is not None and aspect_ratio not in ASPECT_RATIOS:
        raise Invalid(f"Unknown aspect ratio: {aspect_ratio}. One of {', '.join(ASPECT_RATIOS)}.")
    if scene_messages is not None and not _MIN_MESSAGES <= scene_messages <= _MAX_MESSAGES:
        raise Invalid(f"Scene messages must be from {_MIN_MESSAGES} to {_MAX_MESSAGES}.")
    for _, label, text in texts:
        if len(text) > _MAX_TEXT:
            raise Invalid(
                f"The {label} is {len(text):,} characters long; it can be at most {_MAX_TEXT:,}."
            )
    if url is not None:
        url = url.strip() or ImageGeneration.endpoint
        if not _is_images_url(url):
            raise Invalid("The images URL must be an http or https URL ending in /images.")
    # integrations.toml first: sealing a key is what is likeliest to fail
    if url is not None or api_key is not None:
        write_section(
            app, ImageGeneration, url=url, api_key=None if api_key is None else api_key.strip()
        )
    if painting:
        held = _in_force(app._state_config().studio)
        app._update_state_config(studio=replace(held, **painting))
    for key, _, text in texts:
        app._store.settings.set(key, text)
    return "Saved image studio settings."


# ---------- the key ----------


def get_key(app: App) -> tuple[str, str]:
    """The key in force and where it comes from: the one saved in
    `[image_generation]` ("saved"), the environment variable's
    ("environment"), the checkout's `.env`'s ("env file"); ("", "") with
    none."""
    if saved := app._integrations.get(ImageGeneration).api_key:
        return saved, "saved"
    if key := os.environ.get(envvars.LITELLM_API_KEY, "").strip():
        return key, "environment"
    if (folder := checkout_folder()) is not None:
        try:
            text = (folder / ".env").read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError):
            text = ""
        if key := parse_env(text).get(envvars.LITELLM_API_KEY, ""):
            return key, "env file"
    return "", ""


def parse_env(text: str) -> dict[str, str]:
    """A `.env` file's `KEY=VALUE` lines: `export ` before a key passed
    over, `#` opening a comment (a line's, or after a blank following a
    value), matching single or double quotes taken off. Any other line is
    passed over."""
    found: dict[str, str] = {}
    for line in text.splitlines():
        key, equals, value = line.strip().removeprefix("export ").partition("=")
        key, value = key.strip(), value.strip()
        if not equals or not key or key.startswith("#"):
            continue
        quote = value[:1]
        end = value.find(quote, 1) if quote in ("'", '"') else -1
        if end > 0 and value[end + 1 :].lstrip()[:1] in ("", "#"):
            value = value[1:end]
        elif quote == "#":
            value = ""
        else:
            value = value.split(" #")[0].split("\t#")[0].rstrip()
        found[key] = value
    return found


# ---------- the references ----------


def list_references(app: App) -> list[int]:
    """The reference photos' ids, oldest first."""
    return gallery.list_references(app._paths.gallery_dir)


def create_reference(app: App, file: RawFile) -> tuple[int, str]:
    """Keep a picture as a reference photo — read as every picture coming
    in is, saved as PNG — its id and the sentence. Raises Invalid where
    the studio holds its fill or the picture cannot be taken, Unavailable
    where it could not be written."""
    if len(list_references(app)) >= MAX_REFERENCES:
        raise Invalid(f"At most {MAX_REFERENCES} reference photos.")
    picture = read_picture(file)
    data = picture.data if picture.media_type == "image/png" else as_png(picture.data)
    try:
        reference_id = gallery.add_reference(app._paths.gallery_dir, data)
    except OSError as e:
        raise Unavailable(f"Not saved — the reference photo could not be written: {e}") from e
    return reference_id, "Reference photo added."


def get_reference(app: App, reference_id: int) -> bytes:
    """A reference photo's PNG. Raises NotFound where there is none."""
    data = gallery.read_reference(app._paths.gallery_dir, reference_id)
    if data is None:
        raise NotFound(_NO_SUCH_REFERENCE)
    return data


def delete_reference(app: App, reference_id: int) -> str:
    """Drop a reference photo, and the sentence. Raises NotFound where
    there is none, Unavailable where it could not be removed."""
    try:
        found = gallery.delete_reference(app._paths.gallery_dir, reference_id)
    except OSError as e:
        raise Unavailable(f"Not deleted — the reference photo could not be removed: {e}") from e
    if not found:
        raise NotFound(_NO_SUCH_REFERENCE)
    return "Reference photo deleted."


# ---------- the queue ----------


def get_queue(app: App) -> Snapshot:
    """The image queue as it stands. Safe from any thread: it reads the
    lock-guarded queue alone, never the store."""
    return app._image_queue.snapshot()


def as_png(data: bytes) -> bytes:
    """A picture's bytes as a PNG's, its colour profile kept. Raises
    OSError or ValueError for bytes that are no picture."""
    out = io.BytesIO()
    with Image.open(io.BytesIO(data)) as opened:
        image: Image.Image = opened if opened.mode != "CMYK" else opened.convert("RGB")
        image.save(out, "PNG", icc_profile=opened.info.get("icc_profile"))
    return out.getvalue()


def _in_force(held: StudioState) -> StudioState:
    """The settings as the studio takes them: a value of the right type
    it still cannot take (a hand edit's) read as its default."""
    default = StudioState()
    return replace(
        held,
        resolution=held.resolution if held.resolution in RESOLUTIONS else default.resolution,
        aspect_ratio=(
            held.aspect_ratio if held.aspect_ratio in ASPECT_RATIOS else default.aspect_ratio
        ),
        scene_messages=(
            held.scene_messages
            if _MIN_MESSAGES <= held.scene_messages <= _MAX_MESSAGES
            else default.scene_messages
        ),
    )


def _is_images_url(url: str) -> bool:
    if not url.endswith("/images") or any(c.isspace() or not c.isprintable() for c in url):
        return False
    try:
        parts = urlsplit(url)
        _ = parts.port  # raises for a port that is none
    except ValueError:
        return False
    return (
        parts.scheme in ("http", "https")
        and bool(parts.hostname)
        and not parts.query
        and not parts.fragment
    )
