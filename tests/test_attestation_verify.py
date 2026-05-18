from pathlib import Path
from unittest.mock import patch

import pytest

from q25ctl.attestation_verify import (
    BASELINE_EXPECTED_MODULES,
    BEN_FIX_EXPECTED_MODULES,
    VerifyCheck,
    VerifyReport,
    run_attestation_verify,
    _check_module_presence,
    _check_boot_persistence,
    _check_play_store_certification,
    _check_key_attestation_helper,
    _check_native_detector,
    _check_gsf_droidguard,
)
from q25ctl.runner import CommandRunner, RunnerResult


@pytest.fixture
def dry_runner():
    return CommandRunner(dry_run=True, verbose=False)


# ── VerifyCheck / VerifyReport ─────────────────────────────────────

def test_verify_check_defaults():
    c = VerifyCheck(name="test", status="PASS", message="ok")
    assert c.remediation is None


def test_verify_report_pass():
    r = VerifyReport(mode="ben-fix")
    r.checks = [VerifyCheck(name="a", status="PASS", message="ok"),
                VerifyCheck(name="b", status="PASS", message="ok")]
    assert r.verdict == "PASS"
    assert len(r.failures) == 0


def test_verify_report_hard_fail():
    r = VerifyReport(mode="ben-fix")
    r.checks = [VerifyCheck(name="a", status="PASS", message="ok"),
                VerifyCheck(name="b", status="FAIL", message="fail")]
    r.verdict = "HARD_FAIL"
    assert len(r.failures) == 1
    assert r.failures[0].name == "b"


def test_verify_report_soft_fail():
    r = VerifyReport(mode="ben-fix")
    r.checks = [VerifyCheck(name="a", status="PASS", message="ok"),
                VerifyCheck(name="b", status="WARN", message="warn")]
    assert len(r.warns) == 1


# ── Expected module constants ──────────────────────────────────────

def test_ben_fix_expected_modules():
    assert "busybox-ndk" in BEN_FIX_EXPECTED_MODULES
    assert "zygisknext" in BEN_FIX_EXPECTED_MODULES
    assert "pif" in BEN_FIX_EXPECTED_MODULES
    assert "tricky_store" in BEN_FIX_EXPECTED_MODULES
    assert "tricky_addon" in BEN_FIX_EXPECTED_MODULES
    assert len(BEN_FIX_EXPECTED_MODULES) == 5


def test_baseline_expected_modules():
    assert "busybox-ndk" not in BASELINE_EXPECTED_MODULES
    assert "zygisknext" in BASELINE_EXPECTED_MODULES
    assert len(BASELINE_EXPECTED_MODULES) == 4


# ── _check_module_presence ─────────────────────────────────────────

def test_module_present(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="exists")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_module_presence(dry_runner, "zygisknext")
    assert c.status == "PASS"
    assert "zygisknext" in c.message


def test_module_absent(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_module_presence(dry_runner, "missing_mod")
    assert c.status == "FAIL"
    assert c.remediation is not None


# ── _check_boot_persistence ────────────────────────────────────────

def test_boot_persistence_ok(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="mod_name\n")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_boot_persistence(dry_runner, "zygisknext")
    assert c.status == "PASS"


def test_boot_persistence_fail(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_boot_persistence(dry_runner, "missing_mod")
    assert c.status == "FAIL"
    assert c.remediation is not None


# ── _check_play_store_certification ────────────────────────────────

def test_play_store_certified(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="certified=true")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_play_store_certification(dry_runner)
    assert c.status == "PASS"


def test_play_store_not_found(dry_runner):
    side_effects = [
        RunnerResult(cmd=[], returncode=0, stdout="__not_found__"),
        RunnerResult(cmd=[], returncode=0, stdout="0"),
    ]
    with patch("q25ctl.attestation_verify.adb_shell", side_effect=side_effects):
        c = _check_play_store_certification(dry_runner)
    assert c.status == "FAIL"


def test_play_store_installed_but_not_parsed(dry_runner):
    side_effects = [
        RunnerResult(cmd=[], returncode=0, stdout="__not_found__"),
        RunnerResult(cmd=[], returncode=0, stdout="5\n"),
    ]
    with patch("q25ctl.attestation_verify.adb_shell", side_effect=side_effects):
        c = _check_play_store_certification(dry_runner)
    assert c.status == "SOFT_FAIL"


# ── _check_key_attestation_helper ──────────────────────────────────

def test_key_attestation_installed(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="package:/data/app/.../base.apk")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_key_attestation_helper(dry_runner)
    assert c.status == "PASS"


def test_key_attestation_missing(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="__not_found__")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_key_attestation_helper(dry_runner)
    assert c.status == "WARN"
    assert c.remediation is not None


# ── _check_native_detector ────────────────────────────────────────

def test_native_detector_installed(dry_runner):
    side_effects = [
        RunnerResult(cmd=[], returncode=0, stdout="__not_found__"),
        RunnerResult(cmd=[], returncode=0, stdout="package:/data/app/.../base.apk"),
    ]
    with patch("q25ctl.attestation_verify.adb_shell", side_effect=side_effects):
        c = _check_native_detector(dry_runner)
    assert c.status == "PASS"


def test_native_detector_missing(dry_runner):
    side_effects = [
        RunnerResult(cmd=[], returncode=0, stdout="__not_found__"),
        RunnerResult(cmd=[], returncode=0, stdout="__not_found__"),
        RunnerResult(cmd=[], returncode=0, stdout="__not_found__"),
    ]
    with patch("q25ctl.attestation_verify.adb_shell", side_effect=side_effects):
        c = _check_native_detector(dry_runner)
    assert c.status == "WARN"


# ── _check_gsf_droidguard ─────────────────────────────────────────

def test_gsf_activity_detected(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="3")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_gsf_droidguard(dry_runner)
    assert c.status == "PASS"


def test_gsf_no_activity(dry_runner):
    fake = RunnerResult(cmd=[], returncode=0, stdout="0")
    with patch("q25ctl.attestation_verify.adb_shell", return_value=fake):
        c = _check_gsf_droidguard(dry_runner)
    assert c.status == "WARN"


# ── run_attestation_verify ─────────────────────────────────────────

def test_run_verify_all_pass(dry_runner):
    def fake_shell(runner, cmd, **kw):
        if "exists" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="exists")
        if "module.prop" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="zygisknext")
        if "certified" in cmd or "grep" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="certified=true")
        if "pm path" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="package:/data/app/.../base.apk")
        if "dumpsys dropbox" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="3")
        return RunnerResult(cmd=[], returncode=0, stdout="")

    with patch("q25ctl.attestation_verify.adb_shell", side_effect=fake_shell), \
         patch.object(Path, "write_text"):
        report = run_attestation_verify(dry_runner, mode="ben-fix")
    assert report.verdict == "PASS"


def test_run_verify_module_missing(dry_runner):
    call_count = [0]

    def fake_shell(runner, cmd, **kw):
        call_count[0] += 1
        if "exists" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="")
        if "module.prop" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="zygisknext")
        if "certified" in cmd or "grep" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="certified=true")
        if "pm path" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="package:/data/app/.../base.apk")
        if "dumpsys dropbox" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="3")
        return RunnerResult(cmd=[], returncode=0, stdout="")

    with patch("q25ctl.attestation_verify.adb_shell", side_effect=fake_shell), \
         patch.object(Path, "write_text"):
        report = run_attestation_verify(dry_runner, mode="ben-fix")
    assert report.verdict == "HARD_FAIL"


def test_run_verify_baseline_mode(dry_runner):
    def fake_shell(runner, cmd, **kw):
        if "exists" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="exists")
        if "module.prop" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="zygisknext")
        if "certified" in cmd or "grep" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="certified=true")
        if "pm path" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="package:/data/app/.../base.apk")
        if "dumpsys dropbox" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="3")
        return RunnerResult(cmd=[], returncode=0, stdout="")

    with patch("q25ctl.attestation_verify.adb_shell", side_effect=fake_shell), \
         patch.object(Path, "write_text"):
        report = run_attestation_verify(dry_runner, mode="baseline")
    assert report.verdict == "PASS"


def test_run_verify_custom_modules(dry_runner):
    def fake_shell(runner, cmd, **kw):
        if "exists" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="exists")
        if "module.prop" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="custom")
        if "certified" in cmd or "grep" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="certified=true")
        if "pm path" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="package:/data/app/.../base.apk")
        if "dumpsys dropbox" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="3")
        return RunnerResult(cmd=[], returncode=0, stdout="")

    with patch("q25ctl.attestation_verify.adb_shell", side_effect=fake_shell), \
         patch.object(Path, "write_text"):
        report = run_attestation_verify(dry_runner, mode="ben-fix", expected_modules=["custom_mod"])
    assert report.verdict == "PASS"
    assert any("custom_mod" in c.message for c in report.checks)


def test_run_verify_persists_raw_logs(dry_runner, tmp_path):
    from q25ctl import attestation_verify as avm
    orig_dir = avm.VERIFY_LOG_DIR
    avm.VERIFY_LOG_DIR = tmp_path / "verify_logs"

    def fake_shell(runner, cmd, **kw):
        if "exists" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="exists")
        if "module.prop" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="zygisknext")
        if "certified" in cmd or "grep" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="certified=true")
        if "pm path" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="package:/data/app/.../base.apk")
        if "dumpsys dropbox" in cmd:
            return RunnerResult(cmd=[], returncode=0, stdout="3")
        return RunnerResult(cmd=[], returncode=0, stdout="")

    try:
        with patch("q25ctl.attestation_verify.adb_shell", side_effect=fake_shell):
            report = run_attestation_verify(dry_runner, mode="ben-fix")
        assert len(report.raw_logs) > 0
        log_files = list(avm.VERIFY_LOG_DIR.glob("verify-*.json"))
        assert len(log_files) >= 1
    finally:
        avm.VERIFY_LOG_DIR = orig_dir
