"""A story's images as a frontend reaches them: asked for, painted in the
background one at a time, listed, served and deleted.

An image is asked of `[image_generation]`'s url — here the scripted
server's — under the key in force: a scene's prompt written first by the
prompt model, from the story's last played messages and its cast; a custom
prompt over the reader's own pictures alone; an edit over the version it
changes; a regeneration the newest version's prompt and pictures again.
Each is saved as a PNG with the record of what made it, and no message is
added to the story. A scene's place the story has no background of is
painted first and saved. A job that fails writes nothing and stops nothing.
Every process over one home folder paints in turns, by a lock file.
"""

import base64
import importlib
import io
import json
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from nevrland import envvars
from nevrland.backend.api import Conflict, Invalid, NotFound
from nevrland.backend.app.studio.schemas import ImageJob, ImageQueueReport
from nevrland.backend.story.images.schemas import Image as StoryImage
from nevrland.backend.story.images.schemas import RawFile
from nevrland.integrations import ImageGeneration, IntegrationError
from nevrland.web import api as web_api
from nevrland.web.server import Hooks
from scenarios.support.harness import App
from scenarios.support.server import ModelServer
from scenarios.web.conftest import serving

KEY = "sk-fake-studio"
IMAGES = "/openrouter/v1/images"
CHAT = "/openrouter/v1/chat/completions"
SERAPHINA = Path(__file__).parents[2] / "fixtures" / "seraphina.png"


class TestSources:
    def test_a_scene_is_written_into_a_prompt_and_painted(
        self, app: App, server: ModelServer
    ) -> None:
        app.api.studio.update(
            resolution="2K",
            aspect_ratio="2:3",
            art_style="Ink wash.",
            positive="rain",
            negative="text",
        )
        server.scene_answer = {"prompt": "A door swings open.", "characters": ["nobody"]}
        job = _paint(app, source="scene")
        assert (job.status, job.error) == ("done", "")
        (written, painted) = server.studio_calls
        assert [path for path, _, _ in server.studio_calls] == [CHAT, IMAGES]
        for _, headers, _ in server.studio_calls:
            assert headers["Authorization"] == f"Bearer {KEY}"
        asked = written[2]
        schema = asked["response_format"]["json_schema"]["schema"]
        assert schema["required"] == [
            "prompt",
            "characters",
            "location_name",
            "location_description",
        ]
        assert schema["additionalProperties"] is False
        read = asked["messages"][-1]["content"]
        assert "user: I push the door." in read and "assistant: " in read
        assert all(text in read for text in ("Ink wash.", "rain", "text"))
        body = painted[2]
        assert body["prompt"] == (
            "A door swings open.\n\nArt style: Ink wash.\n\nInclude: rain\n\nAvoid: text"
        )
        assert (body["resolution"], body["aspect_ratio"]) == ("2K", "2:3")
        assert "input_references" not in body
        (image,) = _images(app)
        (version,) = image.iterations
        assert (job.image_id, job.iteration_id) == (image.id, version.id)
        assert (version.prompt, version.instruction) == (body["prompt"], "")
        assert (version.resolution, version.aspect_ratio) == ("2K", "2:3")
        png = app.api.stories.images.iterations.get(app.story_id, image.id, version.id)
        assert png.media_type == "image/png"
        assert Image.open(io.BytesIO(png.data)).format == "PNG"
        folder = _folder(app, image.id)
        assert (folder / f"{version.id}.png").read_bytes() == png.data
        sidecar = json.loads((folder / f"{version.id}.json").read_text(encoding="utf-8"))
        assert sidecar["prompt"] == body["prompt"] and sidecar["references"] == []
        assert sidecar["created_at"] == version.created_at != ""

    def test_a_scene_sends_the_last_played_messages_alone(
        self, app: App, server: ModelServer
    ) -> None:
        app.play("/ooc What genre is this?")
        app.play("/chapter The Flood")
        app.play("I climb the stairs.")
        app.play("I light the lamp.")
        app.api.studio.update(scene_messages=3)
        _paint(app, source="scene")
        read = server.studio_calls[0][2]["messages"][-1]["content"]
        assert "I light the lamp." in read and "I climb the stairs." not in read
        assert read.count("assistant: ") == 2 and read.count("user: ") == 1
        # however many are asked for, only what was played counts
        app.api.studio.update(scene_messages=100)
        _paint(app, source="scene")
        read = server.studio_calls[2][2]["messages"][-1]["content"]
        assert read.count("user: ") == 3 and read.count("assistant: ") == 3
        assert "genre" not in read and "Flood" not in read

    def test_a_custom_image_sends_its_own_pictures_alone(
        self, app: App, server: ModelServer
    ) -> None:
        app.api.studio.references.create(file=RawFile(_picture("PNG", "red"), "style.png"))
        wide = RawFile(_picture("PNG", "blue", (2600, 10)), "wide.png")
        job = _paint(app, source="custom", prompt="  A red kite.  ", files=[wide])
        assert job.status == "done", job.error
        ((path, _, body),) = server.studio_calls
        assert path == IMAGES
        assert body["prompt"] == "A red kite.\n\nAttached images, in order: reference."
        ((kind, picture),) = _sent(body)
        assert kind == "image/jpeg" and picture.format == "JPEG"
        assert max(picture.size) <= 2048
        (image,) = _images(app)
        (upload,) = _sidecar(app, image.id, image.iterations[0].id)["references"]
        assert upload["kind"] == "upload"
        assert (_folder(app, image.id) / "uploads" / f"{upload['file']}.jpg").is_file()

    def test_an_edit_adds_a_version_over_the_one_it_changes(
        self, app: App, server: ModelServer
    ) -> None:
        app.api.studio.references.create(file=RawFile(_picture("PNG", "red"), "style.png"))
        first = _paint(app, source="custom", prompt="A red kite.")
        server.image = _picture("PNG", "navy")
        job = _paint(
            app,
            source="edit",
            prompt="make it night.",
            image_id=first.image_id,
            iteration_id=first.iteration_id,
        )
        assert (job.status, job.image_id) == ("done", first.image_id), job.error
        body = server.studio_calls[-1][2]
        assert body["prompt"] == (
            "Edit the first attached image: make it night. Keep everything else unchanged."
            "\n\nAttached images, in order: previous image, style reference."
        )
        edited, style = (picture for _, picture in _sent(body))
        assert _is_close(edited, "teal") and _is_close(style, "red")
        (image,) = _images(app)
        assert [each.instruction for each in image.iterations] == ["", "make it night."]
        records = _sidecar(app, image.id, image.iterations[-1].id)["references"]
        assert records[0] == {
            "kind": "iteration",
            "image_id": image.id,
            "iteration_id": first.iteration_id,
        }
        assert records[1]["kind"] == "setting"
        assert [path for path, _, _ in server.studio_calls] == [IMAGES, IMAGES]

    def test_a_regeneration_sends_the_same_prompt_and_pictures_again(
        self, app: App, server: ModelServer
    ) -> None:
        file = RawFile(_picture("PNG", "blue"), "kite.png")
        first = _paint(app, source="custom", prompt="A red kite.", files=[file])
        app.api.studio.update(resolution="4K", aspect_ratio="1:1", art_style="Oil.")
        job = _paint(app, source="regenerate", image_id=first.image_id)
        assert (job.status, job.notice) == ("done", ""), job.error
        before, after = (body for _, _, body in server.studio_calls)
        assert after["prompt"] == before["prompt"]  # no second composing
        assert after["input_references"] == before["input_references"]
        assert (after["resolution"], after["aspect_ratio"]) == ("4K", "1:1")
        (image,) = _images(app)
        assert [each.resolution for each in image.iterations] == ["1K", "4K"]

    def test_a_regeneration_skips_a_picture_no_longer_there_and_keeps_the_instruction(
        self, app: App, server: ModelServer
    ) -> None:
        style = app.api.studio.references.create(file=RawFile(_picture("PNG", "red"), "s.png"))
        first = _paint(app, source="custom", prompt="A red kite.")
        _paint(app, source="edit", prompt="make it night", image_id=first.image_id)
        app.api.studio.references.delete(style.value.id)
        job = _paint(app, source="regenerate", image_id=first.image_id)
        assert job.status == "done" and job.notice, job.error
        edit, again = (body for _, _, body in server.studio_calls[1:])
        assert again["prompt"] == edit["prompt"]
        assert again["input_references"] == edit["input_references"][:1]
        (image,) = _images(app)
        assert image.iterations[-1].instruction == "make it night"

    def test_the_toggles_add_portraits_and_the_previous_image(
        self, app: App, server: ModelServer
    ) -> None:
        app.api.studio.references.create(file=RawFile(_picture("PNG", "red"), "style.png"))
        app.play(f"/card {SERAPHINA}")
        server.scene_answer = {"prompt": "She waits.", "characters": ["SERAPHINA", "Seraphina"]}
        _paint(app, source="scene")
        app.play("I wave.")
        _paint(app, source="scene")
        app.api.studio.update(with_avatars=True, with_last_image=True)
        app.play("I bow.")
        job = _paint(app, source="scene")
        assert job.status == "done", job.error
        plain, both = server.studio_calls[3][2], server.studio_calls[-1][2]
        assert len(plain["input_references"]) == 1
        assert len(both["input_references"]) == 3
        assert both["prompt"].endswith(
            "Attached images, in order: style reference, portrait of Seraphina, previous image."
        )
        newest = _images(app)[0]
        kinds = _sidecar(app, newest.id, newest.iterations[0].id)["references"]
        assert [each["kind"] for each in kinds] == ["setting", "portrait", "iteration"]

    def test_no_message_is_added_to_the_story(self, app: App) -> None:
        before = app.messages
        first = _paint(app, source="scene")
        _paint(app, source="custom", prompt="A kite.")
        _paint(app, source="edit", prompt="night", image_id=first.image_id)
        _paint(app, source="regenerate", image_id=first.image_id)
        assert app.messages == before


class TestLocations:
    def test_a_new_place_is_painted_empty_first_and_saved_then_sent_again(
        self, app: App, server: ModelServer
    ) -> None:
        app.api.studio.references.create(file=RawFile(_picture("PNG", "red"), "style.png"))
        app.api.studio.update(
            resolution="2K", aspect_ratio="2:3", art_style="Ink.", positive="rain", negative="text"
        )
        server.scene_answer = _scene("The Old Hall", "a cold stone hall.")
        job = _paint(app, source="scene")
        assert job.status == "done", job.error
        assert [path for path, _, _ in server.studio_calls] == [CHAT, IMAGES, IMAGES]
        written, background, scene = (body for _, _, body in server.studio_calls)
        assert "The Old Hall" not in written["messages"][-1]["content"]
        assert background["prompt"] == (
            "A background of a cold stone hall. The empty place only: no people, no "
            "characters, no creatures.\n\nArt style: Ink.\n\nInclude: rain\n\nAvoid: text"
            "\n\nAttached images, in order: style reference."
        )
        assert (background["resolution"], background["aspect_ratio"]) == ("2K", "2:3")
        ((_, style),) = _sent(background)
        assert _is_close(style, "red")
        assert scene["prompt"].endswith(
            "Attached images, in order: style reference, the location, The Old Hall."
        )
        assert _is_close(_sent(scene)[1][1], "teal")
        folder = _places(app)
        assert sorted(file.name for file in folder.iterdir()) == [
            "the-old-hall.json",
            "the-old-hall.png",
        ]
        assert Image.open(folder / "the-old-hall.png").format == "PNG"
        saved = json.loads((folder / "the-old-hall.json").read_text(encoding="utf-8"))
        assert saved == {
            "name": "The Old Hall",
            "description": "a cold stone hall.",
            "prompt": background["prompt"],
        }
        (image,) = _images(app)  # a background is no image of the story
        records = _sidecar(app, image.id, image.iterations[0].id)["references"]
        assert records[1] == {"kind": "location", "slug": "the-old-hall"}

        # there again, however the name is spelled: nothing painted but the scene
        server.studio_calls.clear()
        server.image = _picture("PNG", "navy")
        server.scene_answer = _scene("the old hall!", "changed")
        app.play("I sit down.")
        job = _paint(app, source="scene")
        assert job.status == "done", job.error
        assert [path for path, _, _ in server.studio_calls] == [CHAT, IMAGES]
        written, scene = (body for _, _, body in server.studio_calls)
        read = written["messages"][-1]["content"]
        assert "- The Old Hall: a cold stone hall." in read
        assert scene["prompt"].endswith("the location, The Old Hall.")
        assert _is_close(_sent(scene)[1][1], "teal")

        # painted again, it sends the saved background and asks for none
        server.studio_calls.clear()
        again = _paint(app, source="regenerate", image_id=job.image_id)
        assert (again.status, again.notice) == ("done", ""), again.error
        ((path, _, body),) = server.studio_calls
        assert path == IMAGES and body["input_references"] == scene["input_references"]

    def test_the_location_goes_between_the_settings_pictures_and_the_rest(
        self, app: App, server: ModelServer
    ) -> None:
        app.api.studio.references.create(file=RawFile(_picture("PNG", "red"), "style.png"))
        app.play(f"/card {SERAPHINA}")
        _paint(app, source="scene")
        app.api.studio.update(with_avatars=True, with_last_image=True)
        server.scene_answer = _scene("Glade", "a glade", "Seraphina")
        app.play("I bow.")
        job = _paint(app, source="scene")
        assert job.status == "done", job.error
        assert server.studio_calls[-1][2]["prompt"].endswith(
            "Attached images, in order: style reference, the location, Glade, "
            "portrait of Seraphina, previous image."
        )
        newest = _images(app)[0]
        records = _sidecar(app, newest.id, newest.iterations[0].id)["references"]
        assert [each["kind"] for each in records] == [
            "setting",
            "location",
            "portrait",
            "iteration",
        ]

    def test_a_different_place_adds_a_second_one(self, app: App, server: ModelServer) -> None:
        for name in ("Hall", "Attic"):
            server.scene_answer = _scene(name, "")
            app.play(f"I enter the {name}.")
            assert _paint(app, source="scene").status == "done"
        assert [path for path, _, _ in server.studio_calls] == [CHAT, IMAGES, IMAGES] * 2
        assert server.studio_calls[4][2]["prompt"].startswith("A background of Attic.")
        assert sorted(file.stem for file in _places(app).glob("*.png")) == ["attic", "hall"]

    @pytest.mark.parametrize("name", ["", "  ", "../.."])
    def test_an_unknown_place_paints_the_scene_alone(
        self, app: App, server: ModelServer, name: str
    ) -> None:
        server.scene_answer = _scene(name, "somewhere")
        job = _paint(app, source="scene")
        assert job.status == "done", job.error
        assert [path for path, _, _ in server.studio_calls] == [CHAT, IMAGES]
        assert "input_references" not in server.studio_calls[-1][2]
        assert not _places(app).exists()

    def test_a_queued_scene_sees_the_place_an_earlier_one_saved(
        self, app: App, server: ModelServer
    ) -> None:
        server.scene_answer = _scene("Hall", "a hall")
        server.image_gate = threading.Event()
        _ask(app, source="scene")
        app.play("I stay.")
        _ask(app, source="scene")  # asked before the hall is saved
        server.image_gate.set()
        assert [job.status for job in _idle(app).finished] == ["done", "done"]
        assert [path for path, _, _ in server.studio_calls] == [CHAT, IMAGES, IMAGES, CHAT, IMAGES]

    def test_a_place_without_its_picture_is_painted_again(
        self, app: App, server: ModelServer
    ) -> None:
        server.scene_answer = _scene("Hall", "a hall")
        _paint(app, source="scene")
        (_places(app) / "hall.png").unlink()
        server.studio_calls.clear()
        app.play("I stay.")
        assert _paint(app, source="scene").status == "done"
        assert "Saved locations" not in server.studio_calls[0][2]["messages"][-1]["content"]
        assert len(server.studio_calls) == 3 and (_places(app) / "hall.png").is_file()

    def test_places_are_a_storys_own_and_go_with_it(self, app: App, server: ModelServer) -> None:
        server.scene_answer = _scene("Hall", "a hall")
        _paint(app, source="scene")
        first, places = app.story_id, _places(app)
        app.chat.leave()
        app.play("I push another door.")
        assert app.story_id != first
        server.studio_calls.clear()
        assert _paint(app, source="scene").status == "done"
        assert "Saved locations" not in server.studio_calls[0][2]["messages"][-1]["content"]
        assert len(server.studio_calls) == 3 and _places(app) != places
        assert (_places(app) / "hall.png").is_file()
        app.api.stories.delete(first)
        assert not places.exists() and (_places(app) / "hall.png").is_file()

    def test_a_failed_background_fails_the_job(self, app: App, server: ModelServer) -> None:
        server.scene_answer = _scene("Hall", "a hall")
        server.image_error = "no credit left"
        job = _paint(app, source="scene")
        assert job.status == "failed" and "no credit left" in job.error
        assert [path for path, _, _ in server.studio_calls] == [CHAT, IMAGES]
        assert not _places(app).exists() and _images(app) == []

    def test_a_background_saved_before_a_later_failure_is_kept(
        self, app: App, server: ModelServer, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        painted = ImageGeneration.generate

        def background_only(self: ImageGeneration, prompt: str, **asked: Any) -> bytes:
            if not prompt.startswith("A background of"):
                raise IntegrationError("no credit left")
            return painted(self, prompt, **asked)

        monkeypatch.setattr(ImageGeneration, "generate", background_only)
        server.scene_answer = _scene("Hall", "a hall")
        assert _paint(app, source="scene").status == "failed"
        assert (_places(app) / "hall.png").is_file() and _images(app) == []

    def test_a_story_deleted_while_its_place_is_painted_leaves_no_folder(
        self, app: App, server: ModelServer
    ) -> None:
        story = app.story_id
        server.scene_answer = _scene("Hall", "a hall")
        server.image_gate = threading.Event()
        _ask(app, source="scene")
        _wait(lambda: len(server.studio_calls) == 2)
        app.api.stories.delete(story)
        server.image_gate.set()
        assert _idle(app).finished[0].status == "failed"
        assert len(server.studio_calls) == 2  # the scene is not asked for
        assert not (app.paths.gallery_dir / "stories" / str(story)).exists()


class TestFailures:
    def test_a_refusing_service_fails_the_job_and_writes_nothing(
        self, app: App, server: ModelServer
    ) -> None:
        server.image_error = "no credit left"
        job = _paint(app, source="custom", prompt="A kite.")
        assert job.status == "failed" and "no credit left" in job.error
        assert _images(app) == []
        assert not (app.paths.gallery_dir / "stories" / str(app.story_id)).exists()
        assert "no credit left" in app.api.studio.queue.get().text()

    @pytest.mark.parametrize("answer", [b"words", b""])
    def test_an_answer_that_is_no_picture_fails_the_job(
        self, app: App, server: ModelServer, answer: bytes
    ) -> None:
        server.image = answer
        job = _paint(app, source="custom", prompt="A kite.")
        assert job.status == "failed" and job.error
        assert not (app.paths.gallery_dir / "stories" / str(app.story_id)).exists()

    def test_an_empty_written_prompt_fails_the_job_before_painting(
        self, app: App, server: ModelServer
    ) -> None:
        server.scene_answer = {"prompt": "  ", "characters": []}
        assert _paint(app, source="scene").status == "failed"
        assert [path for path, _, _ in server.studio_calls] == [CHAT]

    def test_a_bug_is_recorded_and_the_queue_goes_on(
        self, app: App, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def broken(*args: object, **kwargs: object) -> str:
            raise RuntimeError("boom")

        with monkeypatch.context() as patched:
            patched.setattr("nevrland.backend.story.images.services.compose_prompt", broken)
            job = _paint(app, source="custom", prompt="A kite.")
        assert job.status == "failed" and job.error
        assert any(b"boom" in file.read_bytes() for file in app.paths.logs_dir.rglob("*.log"))
        assert _paint(app, source="custom", prompt="A kite.").status == "done"

    def test_each_refusal_queues_nothing(
        self, app: App, server: ModelServer, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        made = _paint(app, source="custom", prompt="A kite.")
        server.studio_calls.clear()
        story = app.story_id
        jobs = app.api.stories.image_jobs
        empty = app.api.stories.create(title="Empty").value.id
        picture = RawFile(_picture("PNG", "red"), "a.png")
        with pytest.raises(NotFound):
            jobs.create(story + 100, source="scene")
        for source in ("edit", "regenerate"):
            with pytest.raises(NotFound):
                jobs.create(story, source=source, prompt="night")
            with pytest.raises(NotFound):
                jobs.create(story, source=source, prompt="night", image_id=1)
            with pytest.raises(NotFound):
                jobs.create(
                    story, source=source, prompt="n", image_id=made.image_id, iteration_id=1
                )
        refused: list[dict[str, Any]] = [
            {"source": "sketch", "prompt": "A kite."},
            {"source": "custom", "prompt": "   "},
            {"source": "edit", "image_id": made.image_id},
            {"source": "custom", "prompt": "A kite.", "files": [picture] * 15},
            {"source": "custom", "prompt": "A kite.", "files": [RawFile(b"words", "a.png")]},
        ]
        for fields in refused:
            with pytest.raises(Invalid):
                jobs.create(story, **fields)
        with pytest.raises(Invalid):
            jobs.create(empty, source="scene")
        monkeypatch.delenv(envvars.LITELLM_API_KEY)
        with pytest.raises(Conflict):
            jobs.create(story, source="scene")
        queue = app.api.studio.queue.get()
        assert (queue.running, queue.waiting, len(queue.finished)) == (None, (), 1)
        assert server.studio_calls == []


class TestQueue:
    def test_one_image_is_painted_at_a_time_and_the_next_follows(
        self, app: App, server: ModelServer
    ) -> None:
        server.image_gate = threading.Event()
        first = _ask(app, source="custom", prompt="One.")
        second = _ask(app, source="custom", prompt="Two.")
        _wait(lambda: len(server.studio_calls) == 1)
        queue = app.api.studio.queue.get()
        assert queue.running is not None and queue.running.id == first.id
        assert [(job.id, job.status) for job in queue.waiting] == [(second.id, "waiting")]
        assert queue.badge == "painting +1"
        assert len(server.studio_calls) == 1
        server.image_gate.set()
        done = _idle(app)
        assert [(job.id, job.status) for job in done.finished] == [
            (second.id, "done"),
            (first.id, "done"),
        ]
        assert done.badge == "image ready"
        assert [body["prompt"] for _, _, body in server.studio_calls] == ["One.", "Two."]

    def test_a_failed_job_does_not_stop_the_next(self, app: App, server: ModelServer) -> None:
        server.image_gate = threading.Event()
        server.image = b"words"
        _ask(app, source="custom", prompt="One.")
        _ask(app, source="custom", prompt="Two.")
        server.image_gate.set()
        done = _idle(app)
        assert [job.status for job in done.finished] == ["failed", "failed"]
        assert done.badge == "image failed" and len(server.studio_calls) == 2

    def test_a_job_waits_for_another_process_and_sends_nothing(
        self, app: App, server: ModelServer
    ) -> None:
        fcntl = pytest.importorskip("fcntl")
        lock = app.paths.image_queue_lock
        lock.parent.mkdir(parents=True, exist_ok=True)
        with lock.open("ab") as held:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            job = _ask(app, source="scene")
            _wait(lambda: app.api.studio.queue.get().badge == "waiting")
            time.sleep(0.7)  # past a retry
            queue = app.api.studio.queue.get()
            assert queue.running is None
            assert [(each.id, each.status) for each in queue.waiting] == [(job.id, "waiting")]
            assert queue.waiting[0].stage
            assert server.studio_calls == []
            # the app answers meanwhile: neither lock is held on its thread
            assert app.api.stories.images.list(app.story_id) == []
        assert _idle(app).finished[0].status == "done"
        assert len(server.studio_calls) == 2 and lock.is_file()

    def test_an_unchanged_scene_is_refused_until_a_new_message(
        self, app: App, server: ModelServer
    ) -> None:
        server.image_gate = threading.Event()
        _ask(app, source="scene")
        with pytest.raises(Conflict):
            _ask(app, source="scene")  # while it runs
        app.play("I step in.")
        _ask(app, source="scene")
        with pytest.raises(Conflict):
            _ask(app, source="scene")  # while it waits
        server.image_gate.set()
        _idle(app)
        _ask(app, source="scene")  # finished ones refuse nothing
        assert _idle(app).finished[0].status == "done"

    def test_an_image_being_painted_takes_no_second_version_a_waiting_one_does(
        self, app: App, server: ModelServer
    ) -> None:
        kite = _paint(app, source="custom", prompt="A kite.").image_id
        boat = _paint(app, source="custom", prompt="A boat.").image_id
        server.image_gate = threading.Event()
        _ask(app, source="regenerate", image_id=kite)
        _wait(lambda: len(server.studio_calls) == 3)
        for source in ("edit", "regenerate"):
            with pytest.raises(Conflict):
                _ask(app, source=source, prompt="night", image_id=kite)
        _ask(app, source="regenerate", image_id=boat)
        _ask(app, source="edit", prompt="night", image_id=boat)
        server.image_gate.set()
        assert [job.status for job in _idle(app).finished] == ["done"] * 5

    @pytest.mark.parametrize("source", ["custom", "regenerate"])
    def test_a_story_deleted_mid_job_leaves_no_folder(
        self, app: App, server: ModelServer, source: str
    ) -> None:
        image = _paint(app, source="custom", prompt="A kite.").image_id
        story = app.story_id
        server.image_gate = threading.Event()
        _ask(app, source=source, prompt="A boat.", image_id=image)
        _wait(lambda: len(server.studio_calls) == 2)
        app.api.stories.delete(story)
        server.image_gate.set()
        assert _idle(app).finished[0].status == "failed"
        assert not (app.paths.gallery_dir / "stories" / str(story)).exists()

    def test_a_story_deleted_while_waiting_asks_nothing(
        self, app: App, server: ModelServer
    ) -> None:
        server.image_gate = threading.Event()
        first = app.story_id
        _ask(app, source="custom", prompt="One.")
        _wait(lambda: len(server.studio_calls) == 1)
        other = app.api.stories.create(title="Another").value.id
        app.api.stories.image_jobs.create(other, source="custom", prompt="Two.")
        app.api.stories.delete(other)
        server.image_gate.set()
        assert [job.status for job in _idle(app).finished] == ["failed", "done"]
        assert len(server.studio_calls) == 1 and _images(app) and app.story_id == first

    def test_a_lock_file_that_cannot_be_used_fails_the_job_alone(
        self, app: App, server: ModelServer
    ) -> None:
        lock = app.paths.image_queue_lock
        lock.mkdir(parents=True)
        job = _paint(app, source="custom", prompt="One.")
        assert job.status == "failed" and job.error and server.studio_calls == []
        lock.rmdir()
        assert _paint(app, source="custom", prompt="Two.").status == "done"

    def test_an_image_deleted_mid_job_is_not_made_again(
        self, app: App, server: ModelServer
    ) -> None:
        image = _paint(app, source="custom", prompt="A kite.").image_id
        assert image is not None
        server.image_gate = threading.Event()
        _ask(app, source="regenerate", image_id=image)
        _wait(lambda: len(server.studio_calls) == 2)
        app.api.stories.images.delete(app.story_id, image)
        server.image_gate.set()
        assert _idle(app).finished[0].status == "failed"
        assert not _folder(app, image).exists()

    def test_closing_the_app_does_not_wait_for_the_image(
        self, app: App, server: ModelServer
    ) -> None:
        server.image_gate = threading.Event()
        _ask(app, source="custom", prompt="One.")
        _wait(lambda: len(server.studio_calls) == 1)
        began = time.monotonic()
        app.backend.close()
        assert time.monotonic() - began < 5
        server.image_gate.set()
        _wait(lambda: app.api.studio.queue.get().running is None)


class TestDelete:
    def test_a_version_then_the_last_take_the_images_folder(self, app: App) -> None:
        first = _paint(app, source="custom", prompt="A kite.")
        second = _paint(app, source="regenerate", image_id=first.image_id)
        other = _paint(app, source="custom", prompt="A boat.")
        story, image = app.story_id, first.image_id
        assert image is not None and first.iteration_id is not None
        assert second.iteration_id is not None and other.image_id is not None
        assert [each.id for each in _images(app)] == [other.image_id, image]
        iterations = app.api.stories.images.iterations
        iterations.delete(story, image, first.iteration_id)
        assert [each.id for each in _images(app)[1].iterations] == [second.iteration_id]
        for gone in (iterations.get, iterations.delete):
            with pytest.raises(NotFound):
                gone(story, image, first.iteration_id)
        iterations.delete(story, image, second.iteration_id)
        assert not _folder(app, image).exists()
        app.api.stories.images.delete(story, other.image_id)
        assert _images(app) == [] and not _folder(app, other.image_id).exists()
        with pytest.raises(NotFound):
            app.api.stories.images.delete(story, other.image_id)
        with pytest.raises(NotFound):
            app.api.stories.images.list(story + 100)


class TestPage:
    def test_the_page_asks_polls_reads_and_deletes(self, app: App) -> None:
        story = str(app.story_id)
        body = {
            "source": "custom",
            "prompt": "A kite.",
            "files": [{"name": "a.png", "data": base64.b64encode(_picture("PNG", "red")).decode()}],
        }
        made = _route(app, "POST", "/api/stories/{story}/image-jobs", story=story, body=body)
        assert isinstance(made.answer, web_api.Accepted)
        assert made.answer.location == "/api/studio/queue"
        _idle(app)
        queue = _route(app, "GET", "/api/studio/queue")
        assert queue["finished"][0]["status"] == "done" and queue["text"]
        listed = _route(app, "GET", "/api/stories/{story}/images", story=story)
        (image,) = listed.answer["items"]
        named = {
            "story": story,
            "image": str(image["id"]),
            "iteration": str(image["iterations"][0]["id"]),
        }
        template = "/api/stories/{story}/images/{image}/iterations/{iteration}"
        assert _route(app, "GET", template, **named).media_type == "image/png"
        _route(app, "DELETE", template, **named)
        assert _images(app) == []

    def test_what_the_page_polls_is_a_terminal_line_only_where_it_fails(
        self, server: ModelServer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        lines: list[str] = []
        served = importlib.import_module("nevrland.web.run")  # `nevrland.web.run` names a function
        monkeypatch.setattr(
            served, "Hooks", lambda **hooks: Hooks(**{**hooks, "show": lines.append})
        )
        with serving(server, tmp_path / "served") as page:
            story = page.post("/api/stories")["value"]["id"]
            lines.clear()
            for path in ("/api/settings", "/api/studio/queue", f"/api/stories/{story}/images"):
                page.get(path)
            assert lines == []
            assert page.status(f"/api/stories/{story + 9}/images") == 404
            page.get("/api/stories")
            page.patch("/api/settings", {"verbose": True})
        told = " | ".join(lines)
        assert len(lines) == 3, told
        assert f"/api/stories/{story + 9}/images" in lines[0] and "/api/settings" in lines[2]


class TestCommands:
    def test_img_gen_queues_the_scene_and_img_queue_prints_it(
        self, app: App, server: ModelServer, capsys: pytest.CaptureFixture[str]
    ) -> None:
        server.image_gate = threading.Event()
        played, replies = app.messages, len(server.requests)
        app.play("/img-gen")  # answered while the image is held
        _wait(lambda: len(server.studio_calls) == 2)
        app.play("/img-gen")  # nothing has changed: refused
        queue = app.api.studio.queue.get()
        assert queue.running is not None and queue.running.source == "scene"
        assert not queue.waiting and not queue.finished
        capsys.readouterr()
        app.play("/img-queue")
        printed = capsys.readouterr().out
        assert queue.text() in printed
        assert len(server.studio_calls) == 2 and len(server.requests) == replies
        server.image_gate.set()
        assert _idle(app).finished[0].status == "done"
        assert app.messages == played
        app.play("I step inside.")
        sent = json.dumps(server.requests[-1]["messages"])
        assert "I step inside." in sent
        assert "/img" not in sent and "Painting started" not in sent
        assert queue.running.stage not in sent

    def test_without_a_story_img_gen_asks_for_nothing(self, app: App, server: ModelServer) -> None:
        app.chat.leave()
        app.play("/img-gen")
        queue = app.api.studio.queue.get()
        assert queue.running is None and not queue.waiting and not queue.finished
        assert server.studio_calls == [] and app.story_id is None


@pytest.fixture(autouse=True)
def studio(app: App, server: ModelServer, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The studio pointed at the scripted server under a fake key, with a
    story to paint; a held answer is let go at the end whatever happened."""
    monkeypatch.setenv(envvars.LITELLM_API_KEY, KEY)
    app.api.studio.update(url=server.url.removesuffix("/v1") + IMAGES)
    server.image = _picture("JPEG", "teal")
    app.play("I push the door.")
    yield
    if server.image_gate is not None:
        server.image_gate.set()


def _ask(app: App, **fields: Any) -> ImageJob:
    return app.api.stories.image_jobs.create(app.story_id, **fields).value


def _paint(app: App, **fields: Any) -> ImageJob:
    """An image asked for and waited out: the job as it ended."""
    asked = _ask(app, **fields)
    return next(job for job in _idle(app).finished if job.id == asked.id)


def _idle(app: App) -> ImageQueueReport:
    def settled() -> bool:
        queue = app.api.studio.queue.get()
        return queue.running is None and not queue.waiting

    _wait(settled)
    return app.api.studio.queue.get()


def _wait(until: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 10
    while not until():
        assert time.monotonic() < deadline, "the queue never got there"
        time.sleep(0.01)


def _images(app: App) -> list[StoryImage]:
    return app.api.stories.images.list(app.story_id)


def _folder(app: App, image_id: int) -> Path:
    story = app.paths.gallery_dir / "stories" / str(app.story_id)
    return story / "generated-images" / str(image_id)


def _places(app: App) -> Path:
    return app.paths.gallery_dir / "stories" / str(app.story_id) / "generated-locations"


def _scene(name: str, description: str, *characters: str) -> dict[str, Any]:
    """What the prompt model answers for a scene at a place."""
    return {
        "prompt": "She waits.",
        "characters": list(characters),
        "location_name": name,
        "location_description": description,
    }


def _sidecar(app: App, image_id: int, iteration_id: int) -> dict[str, Any]:
    file = _folder(app, image_id) / f"{iteration_id}.json"
    return dict(json.loads(file.read_text(encoding="utf-8")))


def _sent(body: dict[str, Any]) -> list[tuple[str, Image.Image]]:
    """The references of a recorded request: each its media type and
    picture."""
    found = []
    for row in body["input_references"]:
        head, data = row["image_url"]["url"].split(",", 1)
        media_type = head.removeprefix("data:").removesuffix(";base64")
        found.append((media_type, Image.open(io.BytesIO(base64.b64decode(data)))))
    return found


def _is_close(picture: Image.Image, colour: str) -> bool:
    """Whether a picture is that one colour, as near as a JPEG keeps it."""
    wanted = Image.new("RGB", (1, 1), colour).getpixel((0, 0))
    found = picture.convert("RGB").getpixel((0, 0))
    assert isinstance(wanted, tuple) and isinstance(found, tuple)
    return all(abs(a - b) <= 4 for a, b in zip(wanted, found, strict=True))


def _route(
    app: App, method: str, template: str, *, body: dict[str, Any] | None = None, **params: str
) -> Any:
    ask = web_api.Ask(params=params, body=body or {})
    return web_api.ROUTES[(method, template)](app.api, ask)


def _picture(kind: str, colour: str, size: tuple[int, int] = (32, 24)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, kind)
    return out.getvalue()
