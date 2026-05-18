from pathlib import Path

from q25ctl.cli import main
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SUCCESS


def test_keyboard_firmware_requires_file_arg(tmp_path: Path):
    rc = main(["--state-path", str(tmp_path / "state.json"), "keyboard", "firmware"])
    assert rc == EXIT_OPERATIONAL_FAILURE


def test_keyboard_firmware_validates_existing_non_empty_file(tmp_path: Path):
    state_path = tmp_path / "state.json"
    fw = tmp_path / "keyboard.bin"
    fw.write_bytes(b"\x01\x02")
    rc = main(["--state-path", str(state_path), "keyboard", "firmware", "--file", str(fw)])
    assert rc == EXIT_SUCCESS
    state = ProvisionState.load(state_path)
    assert state.data["stages"]["keyboard_firmware"] == "requires_user_action"


def test_keyboard_firmware_rejects_empty_file(tmp_path: Path):
    fw = tmp_path / "keyboard.bin"
    fw.write_bytes(b"")
    rc = main(["--state-path", str(tmp_path / "state.json"), "keyboard", "firmware", "--file", str(fw)])
    assert rc == EXIT_OPERATIONAL_FAILURE
