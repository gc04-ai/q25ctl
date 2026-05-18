from pathlib import Path

from q25ctl.cli import main
import q25ctl.m4 as m4
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SAFETY_GATE_REFUSED, EXIT_SUCCESS


def test_imei_remediate_requires_confirmations(tmp_path: Path):
    rc = main(
        [
            "--dry-run",
            "--state-path",
            str(tmp_path / "state.json"),
            "imei",
            "remediate",
            "--new-imei1",
            "123456789012345",
            "--new-imei2",
            "123456789012346",
        ]
    )
    assert rc == EXIT_SAFETY_GATE_REFUSED


def test_imei_remediate_requires_valid_format(tmp_path: Path):
    rc = main(
        [
            "--dry-run",
            "--state-path",
            str(tmp_path / "state.json"),
            "imei",
            "remediate",
            "--new-imei1",
            "1234",
            "--new-imei2",
            "123456789012346",
            "--confirm-factory-defect",
            "FACTORY-DEFECT",
            "--confirm-apply",
            "APPLY-IMEI",
        ]
    )
    assert rc == EXIT_OPERATIONAL_FAILURE


def test_imei_remediate_success_sets_stage(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(
        [
            "--dry-run",
            "--state-path",
            str(state_path),
            "imei",
            "remediate",
            "--new-imei1",
            "123456789012345",
            "--new-imei2",
            "123456789012346",
            "--confirm-factory-defect",
            "FACTORY-DEFECT",
            "--confirm-apply",
            "APPLY-IMEI",
        ]
    )
    assert rc == EXIT_SUCCESS
    state = ProvisionState.load(state_path)
    assert state.data["stages"]["imei_remediation"] == "complete"


def test_imei_check_masks_and_saves(tmp_path: Path, monkeypatch):
    state_path = tmp_path / "state.json"

    def fake_read(_runner, slot: str):
        return "123456789012345" if slot == "0" else "123456789012346"

    monkeypatch.setattr(m4, "_read_imei_slot", fake_read)
    rc = main(["--state-path", str(state_path), "imei", "check"])
    assert rc == EXIT_SUCCESS
    state = ProvisionState.load(state_path)
    assert state.data["imei"]["lastCheck"]["slot0Masked"].startswith("12")
