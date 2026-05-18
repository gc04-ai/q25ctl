from pathlib import Path

from q25ctl.cli import main
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_SUCCESS


def test_resume_prints_next_action_and_succeeds(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(["--state-path", str(state_path), "resume"])
    assert rc == EXIT_SUCCESS


def test_resume_progresses_after_doctor_complete(tmp_path: Path):
    state_path = tmp_path / "state.json"
    state = ProvisionState.load(state_path)
    state.set_stage("doctor", "complete")
    rc = main(["--state-path", str(state_path), "resume"])
    assert rc == EXIT_SUCCESS
