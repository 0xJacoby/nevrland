"""Image generation: a picture painted from a prompt and reference
pictures, and a structured completion that writes such a prompt, over one
endpoint in OpenRouter's images format (`ImageGeneration`). Its section's
url is the images endpoint, asked exactly as written; the completions
endpoint is derived from it (`chat_url`). The key is the caller's, handed
to each ask (`backend.app.studio` decides which one holds)."""

import base64
import json
from collections.abc import Sequence

import httpx

from nevrland.integrations.base import Integration, IntegrationError

IMAGE_MODEL = "google/gemini-nano-banana-2.1"
PROMPT_MODEL = "google/gemini-3.8-flash"
# What the image model takes.
RESOLUTIONS = ("1K", "2K", "4K")
ASPECT_RATIOS = (
    "1:1",
    "1:4",
    "1:8",
    "2:3",
    "3:2",
    "3:4",
    "4:1",
    "4:3",
    "4:5",
    "5:4",
    "8:1",
    "9:16",
    "16:9",
    "21:9",
)
MAX_REFERENCES = 14  # pictures sent along with one prompt
# An image takes minutes; a connection that takes seconds is not coming.
_TIMEOUT = httpx.Timeout(600.0, connect=10.0)
_MAX_MESSAGE = 300  # characters of the service's own error message kept


class ImageGeneration(Integration):
    """Image generation as an integration: its section holds the images
    url, the reader's to edit, and a key where one was saved."""

    id = "image_generation"
    label = "Image generation"
    endpoint = "http://localhost:4000/openrouter/v1/images"

    def generate(
        self,
        prompt: str,
        *,
        aspect_ratio: str,
        resolution: str,
        references: Sequence[tuple[bytes, str]],
        api_key: str,
    ) -> bytes:
        """One image for `prompt`, as the bytes the service answered;
        each reference its bytes and media type. Raises IntegrationError —
        no request at all without a key."""
        body = image_body(
            prompt, aspect_ratio=aspect_ratio, resolution=resolution, references=references
        )
        return image_of(_post(self.url, body, api_key))

    def complete_json(
        self, system: str, user: str, schema: dict[str, object], *, api_key: str
    ) -> dict[str, object]:
        """The prompt model's answer to `system` and `user`, a JSON object
        held to `schema`. Raises IntegrationError as `generate` does."""
        body: dict[str, object] = {
            "model": PROMPT_MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": True, "schema": schema},
            },
            "provider": {"require_parameters": True},
        }
        return json_of(_post(chat_url(self.url), body, api_key))


def image_body(
    prompt: str,
    *,
    aspect_ratio: str,
    resolution: str,
    references: Sequence[tuple[bytes, str]],
) -> dict[str, object]:
    """The images request: each reference (bytes, media type) as a base64
    data URL, the field left out where there is none."""
    body: dict[str, object] = {
        "model": IMAGE_MODEL,
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
    }
    if references:
        body["input_references"] = [
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{media_type};base64,{base64.b64encode(data).decode('ascii')}"
                },
            }
            for data, media_type in references
        ]
    return body


def chat_url(images_url: str) -> str:
    """The completions endpoint beside the images one: its final `/images`
    replaced by `/chat/completions`."""
    return f"{images_url.removesuffix('/images')}/chat/completions"


def image_of(reply: object) -> bytes:
    """The image an images reply carries (`data[0].b64_json`), decoded."""
    try:
        data = base64.b64decode(reply["data"][0]["b64_json"], validate=True)  # type: ignore[index]
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise IntegrationError("the service answered without an image") from e
    if not data:
        raise IntegrationError("the service answered without an image")
    return data


def json_of(reply: object) -> dict[str, object]:
    """The JSON object a completion's reply carries as its first choice's
    content."""
    try:
        answer = json.loads(reply["choices"][0]["message"]["content"])  # type: ignore[index]
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise IntegrationError("the service answered without a JSON object") from e
    if not isinstance(answer, dict):
        raise IntegrationError("the service answered without a JSON object")
    return answer


def error_of(status: int, reply: object, *, api_key: str = "") -> str:
    """The sentence for a reply that is no success: the status, and the
    service's own message where the body (`reply`, parsed) has one —
    `error.message`, else `detail` — cut short, `api_key` blotted out
    where the service echoed it."""
    found: object = None
    if isinstance(reply, dict):
        error = reply.get("error")
        found = error.get("message") if isinstance(error, dict) else None
        found = found or reply.get("detail")
    said = f"the service answered {status}"
    if not found:
        return said
    message = found if isinstance(found, str) else json.dumps(found)
    if api_key:
        message = message.replace(api_key, "***")
    return f"{said}: {message[:_MAX_MESSAGE]}"


def _post(url: str, body: dict[str, object], api_key: str) -> object:
    """POST `body` as JSON under `api_key` and parse the answer. Its own
    transport: `base.post_json` waits seconds and drops the service's
    message."""
    if not api_key:
        raise IntegrationError("the key is missing")
    # What no header can carry, refused here: the transport's own error
    # would quote the key.
    if not (api_key.isascii() and api_key.isprintable()):
        raise IntegrationError("the key is not valid")
    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        reply = httpx.post(url, json=body, headers=headers, timeout=_TIMEOUT)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as e:
        raise IntegrationError(f"could not reach the service ({e})") from e
    try:
        parsed = reply.json()
    except ValueError as e:
        if reply.is_success:
            raise IntegrationError("the service's answer was not JSON") from e
        parsed = None
    if not reply.is_success:
        raise IntegrationError(error_of(reply.status_code, parsed, api_key=api_key))
    return parsed
