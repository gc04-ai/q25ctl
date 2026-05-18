from pathlib import Path

from q25ctl.cli import main
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_SUCCESS


def test_integrity_audit_dry_run_succeeds_and_sets_stage(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path), "integrity", "audit"])
    assert rc == EXIT_SUCCESS
    state = ProvisionState.load(state_path)
    assert state.data["stages"]["integrity_audit"] == "complete"

