from pathlib import Path
from unittest.mock import patch

import pytest

from q25ctl.attestation import (
    KSU_MANAGER_PACKAGES,
    HARDEN_CONFIRM_TOKEN,
    cmd_attestation_harden,
    _check_ksu_manager_installed,
    _uninstall_ksu_manager,
)
from q25ctl.attestation_verify import VerifyReport
from q25ctl.runner import CommandRunner, RunnerResult
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SAFETY_GATE_REFUSED,
    EXIT_SUCCESS,
    EXIT_USAGE_ERROR,
)


@pytest.fixture
def dry_runner():
    return CommandRunner(dry_run=True, verbose=False)


# ── Constants ──────────────────────────────────────────────────────

def test_harden_confirm_token():
    assert HARDEN_CONFIRM_TOKEN == "HARDEN"


def test_ksu_manager_packages():
    assert "me.weishu.kernelsu" in KSU_MANAGER_PACKAGES


# ── _check_ksu_manager_installed ───────────────────────────────────

def test_ksu_manager_found(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="package:/data/app/.../base.apk")
    with patch("q25ctl.adb.adb_shell", return_value=fake):
        result = _check_ksu_manager_installed(dry_runner)
    assert result is True


def test_ksu_manager_not_found(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="__not_found__")
    with patch("q25ctl.adb.adb_shell", return_value=fake):
        result = _check_ksu_manager_installed(dry_runner)
    assert result is False


# ── _uninstall_ksu_manager ─────────────────────────────────────────

def test_uninstall_ksu_manager_success(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="Success")
    with patch("q25ctl.adb.adb_shell", return_value=fake):
        result = _uninstall_ksu_manager(dry_runner)
    assert result is True


def test_uninstall_ksu_manager_fail(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="__fail__")
    with patch("q25ctl.adb.adb_shell", return_value=fake):
        result = _uninstall_ksu_manager(dry_runner)
    assert result is False


# ── cmd_attestation_harden — gate validation ───────────────────────

def test_harden_no_action_requested(dry_runner):
    rc = cmd_attestation_harden(dry_runner)
    assert rc == EXIT_USAGE_ERROR


def test_harden_refuses_without_confirm(dry_runner):
    rc = cmd_attestation_harden(dry_runner, uninstall_ksu_manager=True)
    assert rc == EXIT_SAFETY_GATE_REFUSED


def test_harden_refuses_wrong_confirm(dry_runner):
    rc = cmd_attestation_harden(dry_runner, uninstall_ksu_manager=True, confirm="WRONG")
    assert rc == EXIT_SAFETY_GATE_REFUSED


# ── cmd_attestation_harden — successful flow ───────────────────────

def test_harden_ksu_not_installed(dry_runner):
    report = VerifyReport(mode="ben-fix", verdict="PASS")
    with patch("q25ctl.attestation._check_ksu_manager_installed", return_value=False), \
         patch("q25ctl.attestation._uninstall_ksu_manager", return_value=True), \
         patch("q25ctl.attestation.run_attestation_verify", return_value=report):
        rc = cmd_attestation_harden(dry_runner, uninstall_ksu_manager=True, confirm="HARDEN")
    assert rc == EXIT_SUCCESS


def test_harden_ksu_installed_and_uninstalled(dry_runner):
    report = VerifyReport(mode="ben-fix", verdict="PASS")
    with patch("q25ctl.attestation._check_ksu_manager_installed", return_value=True), \
         patch("q25ctl.attestation._uninstall_ksu_manager", return_value=True), \
         patch("q25ctl.attestation.run_attestation_verify", return_value=report):
        rc = cmd_attestation_harden(dry_runner, uninstall_ksu_manager=True, confirm="HARDEN")
    assert rc == EXIT_SUCCESS


def test_harden_post_verify_hard_fail(dry_runner):
    report = VerifyReport(mode="ben-fix", verdict="HARD_FAIL")
    with patch("q25ctl.attestation._check_ksu_manager_installed", return_value=True), \
         patch("q25ctl.attestation._uninstall_ksu_manager", return_value=True), \
         patch("q25ctl.attestation.run_attestation_verify", return_value=report):
        rc = cmd_attestation_harden(dry_runner, uninstall_ksu_manager=True, confirm="HARDEN")
    assert rc == EXIT_OPERATIONAL_FAILURE


# ── CLI integration ────────────────────────────────────────────────

def test_harden_cli_refuses_without_confirm(tmp_path: Path):
    from q25ctl.cli import main
    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path), "attestation", "harden", "--uninstall-ksu-manager"])
    assert rc == EXIT_SAFETY_GATE_REFUSED


def test_harden_cli_refuses_wrong_confirm(tmp_path: Path):
    from q25ctl.cli import main
    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path),
               "attestation", "harden", "--uninstall-ksu-manager", "--confirm", "WRONG"])
    assert rc == EXIT_SAFETY_GATE_REFUSED


def test_harden_cli_with_confirm(tmp_path: Path):
    from q25ctl.cli import main
    from q25ctl.attestation_verify import VerifyReport
    state_path = tmp_path / "state.json"
    report = VerifyReport(mode="ben-fix", verdict="PASS")
    with patch("q25ctl.attestation._check_ksu_manager_installed", return_value=False), \
         patch("q25ctl.attestation.run_attestation_verify", return_value=report):
        rc = main(["--dry-run", "--state-path", str(state_path),
                   "attestation", "harden", "--uninstall-ksu-manager", "--confirm", "HARDEN"])
    assert rc == EXIT_SUCCESS


def test_harden_cli_help(tmp_path: Path):
    from q25ctl.cli import main
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "attestation", "harden", "--help"])
    assert rc == EXIT_SUCCESS
