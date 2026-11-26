"""The image studio's files: plain files under the gallery folder, which
every function here takes — never an App.

    references/<reference_id>.png                       a reference photo
    stories/<story_id>/generated-images/<image_id>/     one image of a story
        <iteration_id>.png + .json                      a version of it, and what made it
        uploads/<digest>.jpg                            the pictures uploaded for it
    stories/<story_id>/generated-locations/             the places its scenes are in
        <slug>.png + .json                              a background, and what made it

An id is milliseconds since the epoch, raised by one until unused, and
never issued twice: the page keeps an image's bytes for a year. Every
file is written to a temporary beside it and renamed over it, a PNG after
its JSON, so a listing sees whole iterations and locations alone. Every
path is composed of integers, of upload names checked to be a digest made
here and of slugs checked to be `location_slug`'s, never of raw text.
"""

import json
import os
import re
import secrets
import shutil
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from nevrland.store.files import digest

_REFERENCES = "references"
_STORIES = "stories"
_IMAGES = "generated-images"
_UPLOADS = "uploads"
_LOCATIONS = "generated-locations"
_SLUG_LENGTH = 60  # characters: with its ending, within a file name's 255 bytes
_UPLOAD_NAME = re.compile(r"[0-9a-f]{8}")  # what `upload_digest` makes

_last_id = 0  # the newest id issued by this process


@dataclass(frozen=True)
class StoredIteration:
    """One version of an image: its id, and what was saved about it."""

    id: int
    meta: dict[str, object]


@dataclass(frozen=True)
class StoredImage:
    """One image of a story: its id and its versions, oldest first."""

    id: int
    iterations: tuple[StoredIteration, ...]


@dataclass(frozen=True)
class StoredLocation:
    """A place of a story: its slug, and what was saved about it."""

    slug: str
    meta: dict[str, object]


# ---------- the references ----------


def add_reference(root: Path, png: bytes) -> int:
    """Keep a reference photo; its id."""
    folder = root / _REFERENCES
    reference_id = _new_id(lambda found: _reference(root, found).exists())
    _write(folder / f"{reference_id}.png", png)
    return reference_id


def list_references(root: Path) -> list[int]:
    """The references' ids, oldest first."""
    return sorted(_ids_in(root / _REFERENCES, ".png"))


def read_reference(root: Path, reference_id: int) -> bytes | None:
    """A reference's PNG; None where there is none."""
    return _read(_reference(root, reference_id))


def delete_reference(root: Path, reference_id: int) -> bool:
    """Drop a reference; False where there was none."""
    try:
        _reference(root, reference_id).unlink()
    except FileNotFoundError:
        return False
    return True


# ---------- a story's images ----------


def upload_digest(data: bytes) -> str:
    """The name an uploaded picture is kept under, so what is saved about
    an iteration can name it."""
    return digest(data)


def add_iteration(
    root: Path,
    story_id: int,
    image_id: int | None,
    png: bytes,
    meta: Mapping[str, object],
    uploads: Sequence[bytes] = (),
) -> tuple[int, int]:
    """Save a version of an image — a new image where `image_id` is None —
    with what made it (`meta`, JSON) and the JPEGs uploaded for it; the
    image's id and the version's."""
    if image_id is None:
        image_id = _new_id(lambda found: _image(root, story_id, found).exists())
    folder = _image(root, story_id, image_id)
    iteration_id = _new_id(
        lambda found: any((folder / f"{found}{end}").exists() for end in (".png", ".json"))
    )
    for upload in uploads:
        _write(folder / _UPLOADS / f"{upload_digest(upload)}.jpg", upload)
    sidecar = json.dumps(meta, ensure_ascii=False, indent=2)
    _write(folder / f"{iteration_id}.json", sidecar.encode("utf-8"))
    _write(folder / f"{iteration_id}.png", png)
    return image_id, iteration_id


def list_images(root: Path, story_id: int) -> list[StoredImage]:
    """A story's images, newest first, each with its versions oldest
    first. A version whose PNG or JSON is missing or unreadable is passed
    over, and an image with none left."""
    found = []
    for image_id in sorted(_ids_in(_story(root, story_id) / _IMAGES), reverse=True):
        folder = _image(root, story_id, image_id)
        iterations = []
        for iteration_id in sorted(_ids_in(folder, ".json")):
            meta = _read_meta(folder / f"{iteration_id}.json")
            if meta is not None and _is_readable(folder / f"{iteration_id}.png"):
                iterations.append(StoredIteration(iteration_id, meta))
        if iterations:
            found.append(StoredImage(image_id, tuple(iterations)))
    return found


def read_iteration(
    root: Path, story_id: int, image_id: int, iteration_id: int
) -> tuple[bytes, dict[str, object]] | None:
    """A version's PNG and what was saved about it; None where either is
    missing or unreadable."""
    folder = _image(root, story_id, image_id)
    png = _read(folder / f"{iteration_id}.png")
    meta = _read_meta(folder / f"{iteration_id}.json")
    return (png, meta) if png and meta is not None else None


def read_upload(root: Path, story_id: int, image_id: int, name: str) -> bytes | None:
    """An uploaded picture by its digest; None where there is none, or
    the name is no digest."""
    if not _UPLOAD_NAME.fullmatch(name):
        return None
    return _read(_image(root, story_id, image_id) / _UPLOADS / f"{name}.jpg")


def delete_iteration(root: Path, story_id: int, image_id: int, iteration_id: int) -> bool:
    """Drop one version, and the image's folder with its last; False where
    there was none."""
    folder = _image(root, story_id, image_id)
    # the PNG first: a listing passes over what is left
    files = [folder / f"{iteration_id}{end}" for end in (".png", ".json")]
    if not any(file.exists() for file in files):
        return False
    for file in files:
        file.unlink(missing_ok=True)
    if not any(folder.glob("*.json")):
        shutil.rmtree(folder)
    return True


def delete_image(root: Path, story_id: int, image_id: int) -> bool:
    """Drop an image and every version of it; False where there was
    none."""
    try:
        shutil.rmtree(_image(root, story_id, image_id))
    except FileNotFoundError:
        return False
    return True


# ---------- a story's locations ----------


def location_slug(name: str) -> str:
    """The name a place is kept under: casefolded, every run of characters
    that are neither letters nor digits one `-`, trimmed, at most 60
    characters; "" where nothing is left."""
    words = "".join(each if each.isalnum() else " " for each in name.casefold()).split()
    return "-".join(words)[:_SLUG_LENGTH].rstrip("-")


def add_location(
    root: Path, story_id: int, png: bytes, *, name: str, description: str, prompt: str
) -> str:
    """Save a place's background under its name's slug, with what made it;
    the slug. Raises ValueError for a name that leaves none."""
    slug = location_slug(name)
    if not slug:
        raise ValueError(f"no slug in the location's name: {name!r}")
    folder = _story(root, story_id) / _LOCATIONS
    meta = {"name": name, "description": description, "prompt": prompt}
    sidecar = json.dumps(meta, ensure_ascii=False, indent=2)
    _write(folder / f"{slug}.json", sidecar.encode("utf-8"))
    _write(folder / f"{slug}.png", png)
    return slug


def list_locations(root: Path, story_id: int) -> list[StoredLocation]:
    """A story's places, in their slugs' order. One whose PNG or JSON is
    missing or unreadable is passed over."""
    folder = _story(root, story_id) / _LOCATIONS
    found = []
    for path in sorted(folder.glob("*.json")):
        meta = _read_meta(path)
        if meta is None or location_slug(path.stem) != path.stem:
            continue
        if _is_readable(path.with_suffix(".png")):
            found.append(StoredLocation(path.stem, meta))
    return found


def read_location(root: Path, story_id: int, slug: str) -> tuple[bytes, dict[str, object]] | None:
    """A place's PNG and what was saved about it; None where either is
    missing or unreadable, or `slug` is no slug."""
    if not slug or location_slug(slug) != slug:
        return None
    folder = _story(root, story_id) / _LOCATIONS
    png = _read(folder / f"{slug}.png")
    meta = _read_meta(folder / f"{slug}.json")
    return (png, meta) if png and meta is not None else None


# ---------- a story's end ----------


def delete_story(root: Path, story_id: int) -> None:
    """Drop everything painted for a story. Best effort: the story is gone
    already, and a file that will not go is no reason to say it is not."""
    shutil.rmtree(_story(root, story_id), ignore_errors=True)


# ---------- the files ----------


def _reference(root: Path, reference_id: int) -> Path:
    return root / _REFERENCES / f"{reference_id}.png"


def _story(root: Path, story_id: int) -> Path:
    return root / _STORIES / str(story_id)


def _image(root: Path, story_id: int, image_id: int) -> Path:
    return _story(root, story_id) / _IMAGES / str(image_id)


def _new_id(is_used: Callable[[int], bool]) -> int:
    global _last_id
    found = max(time.time_ns() // 1_000_000, _last_id + 1)
    while is_used(found):
        found += 1
    _last_id = found
    return found


def _ids_in(folder: Path, suffix: str = "") -> list[int]:
    """The ids a folder's names carry — those that are digits before
    `suffix`; none where it cannot be read."""
    try:
        names = [path.name for path in folder.iterdir()]
    except OSError:
        return []
    stems = (name.removesuffix(suffix) for name in names if name.endswith(suffix))
    return [int(stem) for stem in stems if stem.isascii() and stem.isdigit()]


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def _read_meta(path: Path) -> dict[str, object] | None:
    try:
        meta = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    return meta if isinstance(meta, dict) else None


def _is_readable(path: Path) -> bool:
    try:
        with path.open("rb") as file:
            return bool(file.read(1))
    except OSError:
        return False


def _write(path: Path, data: bytes) -> None:
    """Landed whole: a temporary beside the target, renamed over it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / f".{secrets.token_hex(8)}.tmp"
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
