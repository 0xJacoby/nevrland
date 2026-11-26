"""The image queue's rules: which job runs next, which new one is refused,
and what the badge reads."""

from dataclasses import replace

import pytest

from nevrland.backend.app.image_queue import Job, badge, next_job, refusal


class TestNextJob:
    def test_the_first_waiting_runs_where_none_is_running(self) -> None:
        first, second = _job(id=1), _job(id=2)
        assert next_job(None, [first, second]) == first

    def test_none_while_one_runs_or_nothing_waits(self) -> None:
        assert next_job(_job(id=1), [_job(id=2)]) is None
        assert next_job(None, []) is None


class TestRefusal:
    @pytest.mark.parametrize("place", ["running", "waiting"])
    def test_a_scene_of_the_same_story_and_messages_is_refused(self, place: str) -> None:
        held, new = _job("scene", digest="a"), _job("scene", digest="a")
        running, waiting = (held, []) if place == "running" else (None, [_job(), held])
        assert refusal(running, waiting, new)

    @pytest.mark.parametrize(
        "new",
        [
            Job(2, "", "scene", lambda report: None, digest="a"),  # another story
            Job(1, "", "scene", lambda report: None, digest="b"),  # other messages
            Job(1, "", "custom", lambda report: None),
        ],
    )
    def test_anything_else_is_queued_beside_a_scene(self, new: Job) -> None:
        held = _job("scene", digest="a")
        assert refusal(held, [held], new) == ""

    def test_two_custom_jobs_alike_are_both_queued(self) -> None:
        assert refusal(_job(), [_job()], _job()) == ""

    @pytest.mark.parametrize("source", ["edit", "regenerate"])
    def test_a_new_version_of_the_image_being_painted_is_refused(self, source: str) -> None:
        running = _job("regenerate", image_id=7)
        assert refusal(running, [], _job(source, image_id=7))
        assert refusal(running, [], _job(source, image_id=8)) == ""

    def test_a_waiting_job_does_not_lock_its_image(self) -> None:
        waiting = [_job("edit", image_id=7)]
        assert refusal(None, waiting, _job("edit", image_id=7)) == ""
        assert refusal(_job(), waiting, _job("regenerate", image_id=7)) == ""


class TestBadge:
    def test_painting_counts_the_jobs_waiting_beside_it(self) -> None:
        running = _job()
        assert badge(running, [], "") == "painting"
        assert badge(running, [_job(), _job()], "failed") == "painting +2"

    def test_a_job_about_to_run_reads_as_painting(self) -> None:
        assert badge(None, [_job()], "done") == "painting"
        assert badge(None, [_job(), _job()], "") == "painting +1"

    def test_another_processes_turn_reads_as_waiting(self) -> None:
        held = replace(_job(), stage="Waiting for another terminal")
        assert badge(None, [held, _job()], "") == "waiting"

    @pytest.mark.parametrize(
        ("ended", "read"), [("done", "image ready"), ("failed", "image failed"), ("", "")]
    )
    def test_with_nothing_asked_it_tells_how_the_last_ended(self, ended: str, read: str) -> None:
        assert badge(None, [], ended) == read


def _job(
    source: str = "custom", *, id: int = 0, image_id: int | None = None, digest: str = ""
) -> Job:
    return Job(1, "", source, lambda report: None, image_id=image_id, digest=digest, id=id)
