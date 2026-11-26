"""What `app.pictures.resources` answers: its schemas."""

from __future__ import annotations

from nevrland.backend.base import Schema


class ServedPicture(Schema):
    """A picture's bytes as stored, and its media type."""

    data: bytes
    media_type: str
