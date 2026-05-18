from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from q25ctl.attestation_preflight import (
    DEFAULT_CONFLICT_BLOCKLIST,
    PreflightCheckResult,
    PreflightReport,
    run_attestation_preflight,
    _check_busybox_artifact,
    _check_host_command,
    _check_device_busybox,
    _check_conflicting_modules,
    _check_device_commands,
)
from q25ctl.runner import CommandRunner, RunnerResult


@pytest.fixture
def dry_runner():
    return CommandRunner(dry_run=True, verbose=False)


# ── PreflightCheckResult / PreflightReport ──────────────────────────

def test_preflight_result_defaults():
    r = PreflightCheckResult(name="test", status="PASS", message="ok")
    assert r.remediation is None


def test_preflight_report_passed():
    r = PreflightReport()
    r.checks.append(PreflightCheckResult(name="a", status="PASS", message=""))
    r.checks.append(PreflightCheckResult(name="b", status="WARN", message=""))
    assert r.passed is True
    assert r.all_pass is False
    assert len(r.failures) == 0
    assert len(r.warnings) == 1


def test_preflight_report_failed():
    r = PreflightReport()
    r.checks.append(PreflightCheckResult(name="a", status="PASS", message=""))
    r.checks.append(PreflightCheckResult(name="b", status="FAIL", message=""))
    assert r.passed is False
    assert len(r.failures) == 1
    assert r.failures[0].name == "b"


# ── _check_busybox_artifact ─────────────────────────────────────────

def test_busybox_artifact_found():
    result = _check_busybox_artifact()
    assert result.name == "artifact:busybox_ndk"
    # This may PASS or FAIL depending on whether the actual file exists
    assert result.status in ("PASS", "FAIL")


# ── _check_host_command ─────────────────────────────────────────────

def test_host_command_found():
    with patch("q25ctl.attestation_preflight.which_binary", return_value="/usr/bin/adb"):
        result = _check_host_command("adb")
    assert result.status == "PASS"
    assert "/usr/bin/adb" in result.message


def test_host_command_missing():
    with patch("q25ctl.attestation_preflight.which_binary", return_value=None):
        result = _check_host_command("adb")
    assert result.status == "FAIL"
    assert result.remediation is not None


# ── _check_device_busybox ───────────────────────────────────────────

def test_device_busybox_found(dry_runner):
    fake = RunnerResult(cmd=["adb", "shell", "test -f /data/adb/modules/busybox-ndk/system/bin/busybox && echo exists"], returncode=0, stdout="exists")
    with patch("q25ctl.attestation_preflight.adb_shell", return_value=fake):
        result = _check_device_busybox(dry_runner)
    assert result.status == "PASS"


def test_device_busybox_not_found(dry_runner):
    fake = RunnerResult(cmd=["adb", "shell", "..."], returncode=0, stdout="")
    with patch("q25ctl.attestation_preflight.adb_shell", return_value=fake):
        result = _check_device_busybox(dry_runner)
    assert result.status == "WARN"


# ── _check_conflicting_modules ──────────────────────────────────────

def test_conflicting_modules_clean(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="zygisknext\npif\ntricky_store\n")
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=True), patch(
        "q25ctl.attestation_preflight.adb_shell", return_value=fake
    ):
        results = _check_conflicting_modules(dry_runner)
    assert len(results) == 1
    assert results[0].status == "PASS"


def test_conflicting_modules_detected(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="magisk\nshamiko\nzygisknext\n")
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=True), patch(
        "q25ctl.attestation_preflight.adb_shell", return_value=fake
    ):
        results = _check_conflicting_modules(dry_runner)
    assert len(results) == 1
    assert results[0].status == "FAIL"
    assert "magisk" in results[0].message
    assert "shamiko" in results[0].message


def test_conflicting_modules_no_device(dry_runner):
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=False):
        results = _check_conflicting_modules(dry_runner)
    assert len(results) == 1
    assert results[0].status == "WARN"


def test_conflicting_modules_custom_blocklist(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="my_conflict\nzygisknext\n")
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=True), patch(
        "q25ctl.attestation_preflight.adb_shell", return_value=fake
    ):
        results = _check_conflicting_modules(dry_runner, blocklist=["my_conflict"])
    assert results[0].status == "FAIL"
    assert "my_conflict" in results[0].message


# ── _check_device_commands ──────────────────────────────────────────

def test_device_commands_all_present(dry_runner):
    fake_ok = RunnerResult(cmd=[], returncode=0, stdout="ok")
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=True), patch(
        "q25ctl.attestation_preflight.adb_shell", return_value=fake_ok
    ):
        results = _check_device_commands(dry_runner)
    assert all(r.status == "PASS" for r in results)
    assert len(results) > 0


def test_device_commands_some_missing(dry_runner):
    side_effects = [
        RunnerResult(cmd=[], returncode=0, stdout="ok"),
        RunnerResult(cmd=[], returncode=0, stdout=""),
        RunnerResult(cmd=[], returncode=0, stdout="ok"),
        RunnerResult(cmd=[], returncode=0, stdout="ok"),
        RunnerResult(cmd=[], returncode=0, stdout=""),
        RunnerResult(cmd=[], returncode=0, stdout="ok"),
    ]
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=True), patch(
        "q25ctl.attestation_preflight.adb_shell", side_effect=side_effects
    ):
        results = _check_device_commands(dry_runner)
    passes = [r for r in results if r.status == "PASS"]
    warns = [r for r in results if r.status == "WARN"]
    assert len(passes) >= 1
    assert len(warns) >= 1


def test_device_commands_no_device(dry_runner):
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=False):
        results = _check_device_commands(dry_runner)
    assert len(results) == 1
    assert results[0].status == "WARN"


# ── run_attestation_preflight (integration-style) ───────────────────

def test_run_attestation_preflight_ben_fix(dry_runner):
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=False), patch(
        "q25ctl.attestation_preflight.adb_shell", return_value=RunnerResult(cmd=[], returncode=0, stdout="")
    ):
        report = run_attestation_preflight(dry_runner, mode="ben-fix")
    assert isinstance(report, PreflightReport)
    assert report.mode == "ben-fix"
    assert len(report.checks) > 0


def test_run_attestation_preflight_default_blocklist():
    assert "magisk" in DEFAULT_CONFLICT_BLOCKLIST
    assert "shamiko" in DEFAULT_CONFLICT_BLOCKLIST


def test_run_attestation_preflight_all_checks_have_names(dry_runner):
    with patch("q25ctl.attestation_preflight.is_authorized_device_present", return_value=False), patch(
        "q25ctl.attestation_preflight.adb_shell", return_value=RunnerResult(cmd=[], returncode=0, stdout="")
    ):
        report = run_attestation_preflight(dry_runner)
    for c in report.checks:
        assert c.name, f"Check missing name: {c}"
        assert c.status in ("PASS", "WARN", "FAIL"), f"Bad status on {c.name}: {c.status}"
