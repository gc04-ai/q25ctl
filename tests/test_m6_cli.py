from pathlib import Path

from q25ctl.cli import main
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SUCCESS


def test_google_verify_dry_run_returns_failure_without_packages(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "google", "verify"])
    assert rc == EXIT_OPERATIONAL_FAILURE


def test_daily_driver_apply_sets_stage(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(["--state-path", str(state_path), "daily-driver", "apply"])
    assert rc == EXIT_SUCCESS
    state = ProvisionState.load(state_path)
    assert state.data["stages"]["daily_driver"] == "requires_user_action"


def test_support_bundle_collect_writes_file(tmp_path: Path):
    out_dir = tmp_path / "bundles"
    rc = main(["--state-path", str(tmp_path / "state.json"), "support-bundle", "--out-dir", str(out_dir)])
    assert rc == EXIT_SUCCESS
    files = list(out_dir.glob("bundle-*.json"))
    assert files
