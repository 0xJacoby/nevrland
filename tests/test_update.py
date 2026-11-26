"""The update dispatcher — what updates and uninstalls this nevrland.

The contract: a git checkout is updated and removed by git, so there is no
command for it; an install is updated and uninstalled by pip in the
running interpreter.
"""

import sys
from pathlib import Path

import pytest

from nevrland import update


class TestCommands:
    def test_a_source_checkout_has_none(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(update, "checkout_folder", lambda: Path("/src/nevrland"))
        assert update.upgrade_command() is None
        assert update.uninstall_command() is None

    def test_an_install_goes_by_pip(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(update, "checkout_folder", lambda: None)
        for command in (update.upgrade_command(), update.uninstall_command()):
            assert command is not None
            assert command[:3] == [sys.executable, "-m", "pip"]
