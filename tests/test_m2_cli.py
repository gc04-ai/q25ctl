from pathlib import Path

from q25ctl.cli import main
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_SUCCESS, EXIT_SAFETY_GATE_REFUSED


def test_factory_reset_requires_confirmation(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "factory-reset"])
    assert rc == EXIT_SAFETY_GATE_REFUSED


def test_factory_reset_sets_requires_user_action(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path), "factory-reset", "--confirm", "ERASE"])
    assert rc == EXIT_SUCCESS
    state = ProvisionState.load(state_path)
    assert state.data["stages"]["factory_reset_after_ota"] == "requires_user_action"


def test_bootloader_unlock_requires_confirmation(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "bootloader", "unlock"])
    assert rc == EXIT_SAFETY_GATE_REFUSED


def test_root_prepare_records_artifact(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(
        [
            "--dry-run",
            "--state-path",
            str(state_path),
            "root",
            "prepare",
            "--boot-image",
            "/tmp/boot.img",
        ]
    )
    assert rc == EXIT_SUCCESS
    state = ProvisionState.load(state_path)
    assert state.data["artifacts"]["bootImage"] == "/tmp/boot.img"


def test_root_verify_dry_run_fails_uid0_check(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "root", "verify"])
    assert rc != EXIT_SUCCESS
