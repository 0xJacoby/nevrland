"""Image generation, where the answer is pure: the images request, the
completions endpoint beside the images one, what a reply is read as and
what a refusal says. And no request at all without a key."""

import base64

import pytest

from nevrland.integrations import ImageGeneration, IntegrationConfig, IntegrationError
from nevrland.integrations.image_generation import (
    IMAGE_MODEL,
    chat_url,
    error_of,
    image_body,
    image_of,
    json_of,
)

PNG = b"\x89PNG-bytes"


class TestImageBody:
    def test_without_references_the_field_is_left_out(self) -> None:
        assert image_body("A cat.", aspect_ratio="16:9", resolution="1K", references=[]) == {
            "model": IMAGE_MODEL,
            "prompt": "A cat.",
            "aspect_ratio": "16:9",
            "resolution": "1K",
        }

    def test_each_reference_is_a_data_url_in_order(self) -> None:
        body = image_body(
            "A cat.",
            aspect_ratio="1:1",
            resolution="4K",
            references=[(b"one", "image/png"), (b"two", "image/jpeg")],
        )
        assert body["input_references"] == [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,b25l"}},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,dHdv"}},
        ]


class TestChatUrl:
    def test_the_final_images_is_replaced(self) -> None:
        assert (
            chat_url("http://localhost:4000/openrouter/v1/images")
            == "http://localhost:4000/openrouter/v1/chat/completions"
        )
        assert chat_url("https://x.test/images/v1/images") == (
            "https://x.test/images/v1/chat/completions"
        )


class TestReplies:
    def test_an_images_reply_is_its_first_image_decoded(self) -> None:
        reply = {"data": [{"b64_json": base64.b64encode(PNG).decode("ascii")}]}
        assert image_of(reply) == PNG

    @pytest.mark.parametrize(
        "reply",
        [
            None,
            [],
            {},
            {"data": []},
            {"data": [{}]},
            {"data": [{"b64_json": None}]},
            {"data": [{"b64_json": ""}]},
            {"data": [{"b64_json": "not base64!"}]},
            {"error": {"message": "no"}},
        ],
    )
    def test_an_images_reply_without_an_image_is_an_error(self, reply: object) -> None:
        with pytest.raises(IntegrationError):
            image_of(reply)

    def test_a_completion_is_its_content_read_as_an_object(self) -> None:
        reply = {"choices": [{"message": {"content": '{"prompt": "A cat."}'}}]}
        assert json_of(reply) == {"prompt": "A cat."}

    @pytest.mark.parametrize(
        "reply",
        [
            None,
            {},
            {"choices": []},
            {"choices": [{"message": {"content": None}}]},
            {"choices": [{"message": {"content": "A cat."}}]},
            {"choices": [{"message": {"content": "[1]"}}]},
        ],
    )
    def test_a_completion_without_an_object_is_an_error(self, reply: object) -> None:
        with pytest.raises(IntegrationError):
            json_of(reply)


class TestRefusals:
    def test_the_services_message_follows_the_status(self) -> None:
        reply = {"error": {"code": 400, "message": "Bad prompt"}, "detail": "other"}
        assert error_of(400, reply) == "the service answered 400: Bad prompt"

    def test_detail_stands_in_for_a_message(self) -> None:
        assert error_of(404, {"detail": "Not Found"}) == "the service answered 404: Not Found"

    @pytest.mark.parametrize("reply", [None, "<html>", [], {}, {"error": {}}, {"error": "x"}])
    def test_with_neither_the_status_stands_alone(self, reply: object) -> None:
        assert error_of(500, reply) == "the service answered 500"

    def test_a_long_message_is_cut(self) -> None:
        said = error_of(500, {"detail": "x" * 1000})
        assert said == "the service answered 500: " + "x" * 300

    def test_a_key_the_service_echoes_is_blotted_out(self) -> None:
        reply = {"error": {"message": "x" * 295 + "sk-secret is wrong"}}
        assert "sk-" not in error_of(401, reply, api_key="sk-secret")


class TestKey:
    @pytest.mark.parametrize("key", ["", "sk-a\nb", "sk-é"])
    def test_a_key_that_cannot_be_sent_asks_nothing(
        self, key: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("httpx.post", lambda *a, **kw: pytest.fail("a request was made"))
        service = ImageGeneration(IntegrationConfig("image_generation", ""))
        with pytest.raises(IntegrationError) as refused:
            service.generate(
                "A cat.", aspect_ratio="1:1", resolution="1K", references=[], api_key=key
            )
        assert not key or key not in str(refused.value)
        with pytest.raises(IntegrationError):
            service.complete_json("s", "u", {}, api_key=key)
