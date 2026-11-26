"""What an image asks the models: the scene it paints and its
fingerprint, what the prompt model reads, the prompt the image model
reads, and which reference pictures go with it, in what order."""

import pytest

from nevrland.backend.story.images.services import (
    compose_prompt,
    edit_prompt,
    location_prompt,
    order_references,
    scene_digest,
    scene_text,
    select_scene,
)
from nevrland.store.schema import Character, Message


class TestSelectScene:
    def test_the_last_played_messages_are_taken_in_order(self) -> None:
        chain = [_message(n, kind="dialogue" if n % 2 else "narration") for n in range(1, 6)]
        assert [row.id for row in select_scene(chain, 3)] == [3, 4, 5]
        assert select_scene(chain, 10) == tuple(chain)

    @pytest.mark.parametrize("kind", ["ooc", "tool", "card", "chapter"])
    def test_what_is_not_played_is_passed_over_and_not_counted(self, kind: str) -> None:
        chain = [_message(1), _message(2), _message(3, kind=kind)]
        assert [row.id for row in select_scene(chain, 2)] == [1, 2]

    def test_a_chain_with_nothing_played_gives_nothing(self) -> None:
        assert select_scene([], 5) == ()
        assert select_scene([_message(1, kind="card")], 5) == ()


class TestSceneDigest:
    def test_the_same_ids_and_bodies_give_the_same_digest(self) -> None:
        digest = scene_digest([_message(1), _message(2)])
        assert digest == scene_digest([_message(1), _message(2, kind="narration")])
        assert len(digest) == 64

    def test_an_id_a_body_the_order_or_the_count_changes_it(self) -> None:
        held = [_message(1, "a"), _message(2, "b")]
        others = [
            [_message(1, "a"), _message(3, "b")],
            [_message(1, "a"), _message(2, "c")],
            [_message(2, "b"), _message(1, "a")],
            [_message(1, "a")],
            [_message(1, "ab"), _message(2, "")],
        ]
        assert all(scene_digest(other) != scene_digest(held) for other in others)


class TestSceneText:
    def test_the_cast_the_texts_then_the_messages(self) -> None:
        cast = [
            Character(id=1, name="Mira", aliases=("M", "the guest"), description="red hair"),
            Character(id=2, name="Keeper"),
        ]
        text = scene_text(
            cast,
            [_message(1, "I knock."), Message(role="assistant", body="It opens.")],
            art_style="Ink.",
            positive="",
            negative="text",
        )
        assert text == (
            "Cast:\n- Mira (also M, the guest): red hair\n- Keeper\n\n"
            "Art style: Ink.\n\nAvoid: text\n\n"
            "user: I knock.\n\nassistant: It opens."
        )

    def test_the_saved_locations_follow_the_cast(self) -> None:
        text = scene_text(
            [Character(id=1, name="Keeper")],
            [_message(1, "Hi.")],
            locations=[("The Hall", "cold stone"), ("Attic", "")],
            art_style="Ink.",
            positive="",
            negative="",
        )
        assert text == (
            "Cast:\n- Keeper\n\nSaved locations:\n- The Hall: cold stone\n- Attic\n\n"
            "Art style: Ink.\n\nuser: Hi."
        )

    def test_with_no_cast_and_no_texts_the_messages_alone(self) -> None:
        text = scene_text([], [_message(1, "Hi.")], art_style="", positive=" ", negative="")
        assert text == "user: Hi."


class TestComposePrompt:
    def test_every_part_has_its_paragraph(self) -> None:
        prompt = compose_prompt(
            " A door. ",
            art_style="Ink.",
            positive="rain",
            negative="text",
            labels=["style reference", "portrait of Mira"],
        )
        assert prompt == (
            "A door.\n\nArt style: Ink.\n\nInclude: rain\n\nAvoid: text\n\n"
            "Attached images, in order: style reference, portrait of Mira."
        )

    @pytest.mark.parametrize("empty", ["", "  \n "])
    def test_what_is_empty_is_left_out(self, empty: str) -> None:
        prompt = compose_prompt("A door.", art_style=empty, positive=empty, negative="x", labels=[])
        assert prompt == "A door.\n\nAvoid: x"

    @pytest.mark.parametrize("instruction", ["make it night", "make it night."])
    def test_an_edit_names_the_first_picture_and_keeps_the_rest(self, instruction: str) -> None:
        assert edit_prompt(instruction) == (
            "Edit the first attached image: make it night. Keep everything else unchanged."
        )


class TestLocationPrompt:
    @pytest.mark.parametrize("description", ["a stone hall", "a stone hall."])
    def test_the_place_is_asked_for_empty(self, description: str) -> None:
        assert location_prompt(description) == (
            "A background of a stone hall. The empty place only: no people, no characters, "
            "no creatures."
        )


class TestOrderReferences:
    def test_each_kind_in_its_place(self) -> None:
        records, left_out = order_references(
            edited=(1, 2),
            settings=[3],
            location="the-hall",
            portraits=[("pic-a", "Mira")],
            previous=(4, 5),
            uploads=["abc"],
        )
        assert records == [
            {"kind": "iteration", "image_id": 1, "iteration_id": 2},
            {"kind": "setting", "id": 3},
            {"kind": "location", "slug": "the-hall"},
            {"kind": "portrait", "file": "pic-a", "name": "Mira"},
            {"kind": "iteration", "image_id": 4, "iteration_id": 5},
            {"kind": "upload", "file": "abc"},
        ]
        assert left_out == 0

    def test_nothing_gives_nothing(self) -> None:
        assert order_references() == ([], 0)

    def test_fourteen_settings_leave_the_location_out(self) -> None:
        records, left_out = order_references(settings=list(range(14)), location="the-hall")
        assert (len(records), left_out) == (14, 1)
        assert all(record["kind"] == "setting" for record in records)

    @pytest.mark.parametrize(("portraits", "left_out"), [(1, 0), (2, 1), (5, 4)])
    def test_the_cut_is_at_fourteen_and_counted(self, portraits: int, left_out: int) -> None:
        records, found = order_references(
            settings=list(range(13)), portraits=[("pic", str(n)) for n in range(portraits)]
        )
        assert (len(records), found) == (14, left_out)
        assert records[-1] == {"kind": "portrait", "file": "pic", "name": "0"}


def _message(message_id: int, body: str = "a line", *, kind: str = "dialogue") -> Message:
    return Message(id=message_id, role="user", kind=kind, body=body)
