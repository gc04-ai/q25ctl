from pathlib import Path

from q25ctl.cli import main
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SUCCESS


def test_rcs_provision_requires_valid_e164(tmp_path: Path):
    rc = main(
        [
            "--state-path",
            str(tmp_path / "state.json"),
            "rcs",
            "provision",
            "--phone-number",
            "4805551234",
        ]
    )
    assert rc == EXIT_OPERATIONAL_FAILURE


def test_rcs_provision_sets_requires_user_action(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(
        [
            "--state-path",
            str(state_path),
            "rcs",
            "provision",
            "--phone-number",
            "+14805551234",
        ]
    )
    assert rc == EXIT_SUCCESS
    state = ProvisionState.load(state_path)
    assert state.data["stages"]["rcs_provision"] == "requires_user_action"


def test_rcs_verify_dry_run_not_confirmed(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "rcs", "verify"])
    assert rc == EXIT_OPERATIONAL_FAILURE
