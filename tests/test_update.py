"""The update dispatcher — the install detection.

The contract: "source" wins over everything (a git checkout is updated
by git, wherever its venv lives); otherwise the interpreter's prefix
names the installer — uv's tools dir, pipx's venvs —
and anything unrecognized falls back to pip.
"""

import sys
from pathlib import Path

import pytest

from nevrland import update
from nevrland.update import install_kind


class TestInstallKind:
    def test_a_source_checkout_wins(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _runs_from(
            monkeypatch, "/home/u/.local/share/uv/tools/nevrland", checkout=Path("/src/nevrland")
        )
        assert install_kind() == "source"

    def test_uv_by_its_tools_dir(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _runs_from(monkeypatch, "/home/u/.local/share/uv/tools/nevrland")
        assert install_kind() == "uv"

    def test_pipx_by_its_venvs(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _runs_from(monkeypatch, "/home/u/.local/pipx/venvs/nevrland")
        assert install_kind() == "pipx"

    def test_anything_else_is_pip(self, monkeypatch: pytest.MonkeyPatch) -> None:
        _runs_from(monkeypatch, "/opt/miniconda3/envs/play")
        assert install_kind() == "pip"


def _runs_from(monkeypatch: pytest.MonkeyPatch, prefix: str, checkout: Path | None = None) -> None:
    """This nevrland as if run by the interpreter at `prefix`, from the git
    checkout `checkout` or from an install."""
    monkeypatch.setattr(sys, "prefix", prefix)
    monkeypatch.setattr(update, "checkout_folder", lambda: checkout)
