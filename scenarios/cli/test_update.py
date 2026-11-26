"""`nevrland update` — the self-updater. Offline, only one of its paths can
play: this suite runs from the source checkout, which the command points
at git instead of touching."""

from pathlib import Path

import pytest

from scenarios.support.harness import run_nevrland

pytestmark = pytest.mark.cli


class TestUpdate:
    def test_a_source_checkout_is_pointed_at_git(self, tmp_path: Path) -> None:
        result = run_nevrland(tmp_path / "state", "update")
        assert result.returncode == 0
        assert "git pull" in result.stdout
