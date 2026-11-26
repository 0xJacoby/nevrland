"""The image studio as a frontend reaches it: its settings, its key and
its reference photos, and the files it keeps.

What it paints with is state.toml's `[studio]`, the three texts the
database's, the images url and a saved key `[image_generation]`'s, the key
sealed. The key in force is the first of the saved one, the environment's
`LITELLM_API_KEY` and the checkout's `.env`'s — here a throwaway
checkout's (`conftest.checkout`) — and no answer carries it. A value the
studio cannot take is refused with nothing written. A reference photo is
kept as a PNG under the gallery folder, at most fourteen; a story's images
go with the story.
"""

import base64
import io
import json
import tomllib
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from nevrland import envvars
from nevrland.backend.api import Invalid, NotFound, Refused
from nevrland.backend.app import gallery
from nevrland.backend.app.studio.schemas import RawFile, Reference, StudioSettings
from nevrland.integrations import ImageGeneration
from nevrland.web import api as web_api
from scenarios.support.harness import App, launch
from scenarios.support.server import ModelServer

URL = "http://proxy.test:4000/openrouter/v1/images"


class TestSettings:
    def test_an_install_starts_at_the_defaults(self, app: App) -> None:
        found = app.api.studio.get()
        assert _stored(found) == ("1K", "16:9", 10, False, False, "", "", "")
        assert (found.url, found.key_source) == (ImageGeneration.endpoint, "")

    def test_what_is_saved_is_read_back_after_a_relaunch(
        self, app: App, server: ModelServer
    ) -> None:
        texts = ("Ink wash,\nmuted.\n\n  Grainy.", 'Rain "always"', "text,\r\nwatermarks \\ logos")
        app.api.studio.update(
            resolution="4K",
            aspect_ratio="2:3",
            scene_messages=100,
            with_last_image=True,
            with_avatars=True,
            art_style=texts[0],
            positive=texts[1],
            negative=texts[2],
            url=URL,
        )
        # a later write of state.toml keeps the studio's table
        app.api.settings.update(verbose=True)
        expected = ("4K", "2:3", 100, True, True, *texts)
        assert _stored(app.api.studio.get()) == expected
        relaunched = launch(app.paths.root, server)
        try:
            found = relaunched.api.studio.get()
            assert (_stored(found), found.url) == (expected, URL)
        finally:
            relaunched.close()

    def test_an_emptied_text_and_url_go_back_to_none_and_the_default(self, app: App) -> None:
        app.api.studio.update(art_style="Ink.", url=URL)
        app.api.studio.update(art_style="", url="  ")
        found = app.api.studio.get()
        assert (found.art_style, found.url) == ("", ImageGeneration.endpoint)
        assert _section(app)["url"] == ImageGeneration.endpoint

    def test_saving_what_already_stands_is_no_failure(self, app: App) -> None:
        for _ in range(2):
            app.api.studio.update(url=URL, api_key="", scene_messages=1)
        assert app.api.studio.get().url == URL

    def test_the_url_is_written_into_a_section_a_hand_edit_dropped(self, app: App) -> None:
        app.paths.integrations_file.write_text("# emptied by hand\n", encoding="utf-8")
        app.api.studio.update(url=URL)
        assert _section(app) == {"url": URL, "api_key": ""}

    @pytest.mark.parametrize(
        "row",
        [
            'resolution = "8K"',
            "resolution = 2",
            'aspect_ratio = "7:5"',
            'scene_messages = "five"',
            "scene_messages = true",
            "scene_messages = 0",
            'with_last_image = "yes"',
            "with_avatars = 1",
        ],
    )
    def test_a_bad_value_in_the_state_file_loads_as_its_default(self, app: App, row: str) -> None:
        defaults = _stored(app.api.studio.get())
        app.paths.state_file.write_text(f"[studio]\n{row}\n", encoding="utf-8")
        assert _stored(app.api.studio.get()) == defaults

    def test_each_refusal_changes_nothing(self, app: App) -> None:
        app.api.studio.update(resolution="2K", art_style="Ink.", url=URL, api_key="sk-held")
        before = _on_disk(app), app.api.studio.get()
        refused: list[dict[str, Any]] = [
            {},
            {"resolution": "8K"},
            {"aspect_ratio": "7:5"},
            {"scene_messages": 0},
            {"scene_messages": 101},
            {"art_style": "x" * 4001},
            {"positive": "x" * 4001},
            {"negative": "x" * 4001},
            {"url": "ftp://proxy.test/images"},
            {"url": "proxy.test/v1/images"},
            {"url": "http:///images"},
            {"url": "http://proxy.test/v1"},
            {"url": "http://proxy.test/v1/images/"},
            {"url": "http://proxy.test/v1?to=/images"},
            {"url": "http://[/images"},
            {"url": "http://proxy.test:port/images"},
        ]
        # beside a bad value, good ones are not written either
        good: dict[str, Any] = {"resolution": "4K", "positive": "Rain.", "api_key": "sk-other"}
        for fields in refused:
            beside = {**good, **fields} if fields else {}
            with pytest.raises(Invalid):
                app.api.studio.update(**beside)
            assert (_on_disk(app), app.api.studio.get()) == before, fields
        app.api.studio.update(positive="x" * 4000)  # at the limit, it goes


class TestKey:
    def test_the_first_of_the_saved_the_environments_and_the_env_files_holds(
        self, app: App, checkout: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert _source(app) == ""
        (checkout / ".env").write_text('export LITELLM_API_KEY="sk-file"\n', encoding="utf-8")
        assert _source(app) == "env file"
        monkeypatch.setenv(envvars.LITELLM_API_KEY, "sk-shell")
        assert _source(app) == "environment"
        app.api.studio.update(api_key="sk-saved")
        assert _source(app) == "saved"
        # forgotten, the next one holds again — read at each use
        app.api.studio.update(api_key="")
        assert _source(app) == "environment"
        monkeypatch.delenv(envvars.LITELLM_API_KEY)
        assert _source(app) == "env file"
        (checkout / ".env").write_text("LITELLM_API_KEY=\n", encoding="utf-8")
        assert _source(app) == ""

    def test_an_env_file_that_cannot_be_read_holds_no_key(self, app: App, checkout: Path) -> None:
        (checkout / ".env").write_bytes(b"LITELLM_API_KEY=\xff\xfe\n")
        assert _source(app) == ""
        (checkout / ".env").unlink()
        (checkout / ".env").mkdir()
        assert _source(app) == ""

    def test_a_saved_key_is_sealed_and_read_back_after_a_relaunch(
        self, app: App, server: ModelServer
    ) -> None:
        app.api.studio.update(api_key=" sk-saved ")
        assert _section(app)["api_key"].startswith("sealed:")
        assert not [f for f in _files(app.paths.root) if b"sk-saved" in f.read_bytes()]
        relaunched = launch(app.paths.root, server)
        try:
            assert _source(relaunched) == "saved"
        finally:
            relaunched.close()
        # a url saved afterwards keeps it
        app.api.studio.update(url=URL)
        assert _source(app) == "saved"
        assert _section(app)["api_key"].startswith("sealed:")

    @pytest.mark.parametrize("place", ["saved", "environment", "env file"])
    def test_no_answer_carries_a_key(
        self, app: App, checkout: Path, monkeypatch: pytest.MonkeyPatch, place: str
    ) -> None:
        key = "sk-very-secret"
        if place == "environment":
            monkeypatch.setenv(envvars.LITELLM_API_KEY, key)
        if place == "env file":
            (checkout / ".env").write_text(f"LITELLM_API_KEY={key}\n", encoding="utf-8")
        saved = app.api.studio.update(
            resolution="2K", **({"api_key": key} if place == "saved" else {})
        )
        assert app.api.studio.get().key_source == place
        route = web_api.ROUTES[("GET", "/api/studio")]
        page = route(app.api, web_api.Ask())
        assert key not in f"{saved} {app.api.studio.get()} {json.dumps(page)}"


class TestReferences:
    def test_a_photo_is_added_listed_served_and_deleted(self, app: App) -> None:
        assert app.api.studio.references.list() == ()
        first = app.api.studio.references.create(file=_photo("JPEG")).value
        second = app.api.studio.references.create(file=_photo("PNG")).value
        assert app.api.studio.references.list() == (first, second)
        for each in (first, second):
            served = app.api.studio.references.get(each.id)
            assert served.media_type == "image/png"
            assert Image.open(io.BytesIO(served.data)).format == "PNG"
            file = app.paths.root / "gallery" / "references" / f"{each.id}.png"
            assert file.read_bytes() == served.data
        app.api.studio.references.delete(first.id)
        assert app.api.studio.references.list() == (second,)
        # an id is never issued again
        assert app.api.studio.references.create(file=_photo("PNG")).value.id > second.id

    def test_an_unknown_photo_is_not_found(self, app: App) -> None:
        with pytest.raises(NotFound):
            app.api.studio.references.get(1)
        with pytest.raises(NotFound):
            app.api.studio.references.delete(1)

    def test_a_fifteenth_photo_and_no_picture_are_refused(self, app: App) -> None:
        with pytest.raises(Refused):
            app.api.studio.references.create(file=RawFile(b"words", "note.png"))
        assert app.api.studio.references.list() == ()
        for _ in range(14):
            app.api.studio.references.create(file=_photo("PNG"))
        held = app.api.studio.references.list()
        with pytest.raises(Invalid):
            app.api.studio.references.create(file=_photo("PNG"))
        assert app.api.studio.references.list() == held

    def test_the_page_adds_and_reads_one(self, app: App) -> None:
        body = {"file": {"name": "a.png", "data": base64.b64encode(_photo("PNG").data).decode()}}
        made = web_api.ROUTES[("POST", "/api/studio/references")](app.api, web_api.Ask(body=body))
        assert isinstance(made, web_api.Created)
        (held,) = app.api.studio.references.list()
        assert made.location == f"/api/studio/references/{held.id}" and held == Reference(held.id)
        read = web_api.ROUTES[("GET", "/api/studio/references/{reference}")](
            app.api, web_api.Ask(params={"reference": str(held.id)})
        )
        assert read.media_type == "image/png"


class TestGallery:
    """The files a story's images are kept in (`backend.app.gallery`)."""

    def test_images_come_newest_first_their_versions_oldest_first(self, tmp_path: Path) -> None:
        old, first = gallery.add_iteration(tmp_path, 1, None, b"png-1", {"prompt": "a\nb"})
        _, second = gallery.add_iteration(tmp_path, 1, old, b"png-2", {}, uploads=[b"jpg"])
        new, _ = gallery.add_iteration(tmp_path, 1, None, b"png-3", {})
        found = gallery.list_images(tmp_path, 1)
        assert [image.id for image in found] == [new, old]
        assert [each.id for each in found[1].iterations] == [first, second]
        assert found[1].iterations[0].meta == {"prompt": "a\nb"}
        assert gallery.read_iteration(tmp_path, 1, old, first) == (b"png-1", {"prompt": "a\nb"})
        assert gallery.read_upload(tmp_path, 1, old, gallery.upload_digest(b"jpg")) == b"jpg"
        assert gallery.read_upload(tmp_path, 1, old, "../../x") is None
        assert gallery.list_images(tmp_path, 2) == []

    def test_a_broken_version_is_passed_over(self, tmp_path: Path) -> None:
        image, whole = gallery.add_iteration(tmp_path, 1, None, b"png", {})
        broken = [gallery.add_iteration(tmp_path, 1, image, b"png", {})[1] for _ in range(4)]
        folder = tmp_path / "stories" / "1" / "generated-images" / str(image)
        (folder / f"{broken[0]}.png").unlink()
        (folder / f"{broken[1]}.json").unlink()
        (folder / f"{broken[2]}.json").write_bytes(b"{\xff")
        (folder / f"{broken[3]}.json").write_text("[]", encoding="utf-8")
        (folder / "notes.json").write_text("{}", encoding="utf-8")
        (listed,) = gallery.list_images(tmp_path, 1)
        assert [each.id for each in listed.iterations] == [whole]
        assert gallery.read_iteration(tmp_path, 1, image, broken[0]) is None

    def test_the_last_version_takes_the_images_folder(self, tmp_path: Path) -> None:
        image, first = gallery.add_iteration(tmp_path, 1, None, b"png", {})
        _, second = gallery.add_iteration(tmp_path, 1, image, b"png", {}, uploads=[b"jpg"])
        folder = tmp_path / "stories" / "1" / "generated-images" / str(image)
        assert gallery.delete_iteration(tmp_path, 1, image, first)
        assert folder.is_dir()
        assert not gallery.delete_iteration(tmp_path, 1, image, first)
        assert gallery.delete_iteration(tmp_path, 1, image, second)
        assert not folder.exists()
        assert not gallery.delete_image(tmp_path, 1, image)


class TestStoryDeleted:
    def test_a_storys_images_go_with_it(self, app: App) -> None:
        app.play("I push the door.")
        gone = app.ensure_story()
        kept = gone + 1
        for story in (gone, kept):
            gallery.add_iteration(app.paths.gallery_dir, story, None, b"png", {})
        app.api.stories.delete(gone)
        assert not (app.paths.root / "gallery" / "stories" / str(gone)).exists()
        assert (app.paths.root / "gallery" / "stories" / str(kept)).is_dir()


def _stored(found: StudioSettings) -> tuple[object, ...]:
    """The eight fields a reader sets, in order."""
    return (
        found.resolution,
        found.aspect_ratio,
        found.scene_messages,
        found.with_last_image,
        found.with_avatars,
        found.art_style,
        found.positive,
        found.negative,
    )


def _source(app: App) -> str:
    return app.api.studio.get().key_source


def _section(app: App) -> dict[str, str]:
    file = tomllib.loads(app.paths.integrations_file.read_text(encoding="utf-8"))
    return dict(file["image_generation"])


def _on_disk(app: App) -> tuple[bytes, bytes]:
    return app.paths.integrations_file.read_bytes(), app.paths.state_file.read_bytes()


def _files(root: Path) -> list[Path]:
    return [path for path in root.rglob("*") if path.is_file()]


def _photo(kind: str) -> RawFile:
    out = io.BytesIO()
    Image.new("RGB", (32, 24), "teal").save(out, kind)
    return RawFile(out.getvalue(), f"photo.{kind.lower()}")
