from pathlib import Path

from q25ctl.cli import main
from q25ctl.types import EXIT_SUCCESS, EXIT_USAGE_ERROR


def test_guided_menu_renders(tmp_path: Path):
    rc = main(["--state-path", str(tmp_path / "state.json"), "guided"])
    assert rc == EXIT_SUCCESS


def test_guided_valid_selection(tmp_path: Path):
    rc = main(["--state-path", str(tmp_path / "state.json"), "guided", "--select", "1"])
    assert rc == EXIT_SUCCESS


def test_guided_invalid_selection(tmp_path: Path):
    rc = main(["--state-path", str(tmp_path / "state.json"), "guided", "--select", "999"])
    assert rc == EXIT_USAGE_ERROR
