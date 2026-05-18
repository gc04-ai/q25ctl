from pathlib import Path
from unittest.mock import patch

import pytest

from q25ctl.attestation import (
    COHERENCE_RULES,
    MT6789_BOARD_PREFIXES,
    CoherenceCheck,
    check_baseline_coherence,
    cmd_attestation_verify,
)
from q25ctl.runner import CommandRunner, RunnerResult
from q25ctl.types import EXIT_SUCCESS, EXIT_OPERATIONAL_FAILURE, EXIT_USAGE_ERROR
from q25ctl.attestation_verify import VerifyReport


@pytest.fixture
def dry_runner():
    return CommandRunner(dry_run=True, verbose=False)


# ── CoherenceCheck dataclass ───────────────────────────────────────

def test_coherence_check_pass():
    c = CoherenceCheck(name="test", passed=True, actual="phone", expected="phone")
    assert c.status == "PASS"
    assert c.passed is True


def test_coherence_check_fail():
    c = CoherenceCheck(name="test", passed=False, actual="tablet", expected="phone")
    assert c.status == "FAIL"
    assert c.passed is False


# ── COHERENCE_RULES constants ──────────────────────────────────────

def test_coherence_rules_have_expected_entries():
    names = [r[0] for r in COHERENCE_RULES]
    assert "characteristics" in names
    assert "product_first_api_level" in names
    assert "board_first_api_level" in names
    assert "runtime_sdk" in names


def test_mt6789_board_prefixes():
    assert "mt6789" in MT6789_BOARD_PREFIXES


# ── check_baseline_coherence — all pass ────────────────────────────

def test_check_baseline_coherence_all_pass(dry_runner):
    props = {
        "ro.build.characteristics": "phone",
        "ro.product.first_api_level": "31",
        "ro.board.first_api_level": "31",
        "ro.build.version.sdk": "34",
        "ro.board.platform": "mt6789",
        "ro.build.version.security_patch": "2025-03-01",
        "ro.vendor.build.version.security_patch": "2025-03-01",
    }

    def fake_getprop(runner, name):
        return props.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        checks = check_baseline_coherence(dry_runner)

    assert len(checks) == len(COHERENCE_RULES) + 2
    for c in checks:
        assert c.passed is True, f"{c.name} failed: {c.message}"


# ── check_baseline_coherence — specific failures ───────────────────

def test_check_characteristics_fail(dry_runner):
    def fake_getprop(runner, name):
        return {"ro.build.characteristics": "tablet"}.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        checks = check_baseline_coherence(dry_runner)
    chars = [c for c in checks if c.name == "characteristics"][0]
    assert chars.passed is False


def test_check_product_first_api_level_fail(dry_runner):
    def fake_getprop(runner, name):
        return {"ro.build.characteristics": "phone",
                "ro.product.first_api_level": "34"}.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        checks = check_baseline_coherence(dry_runner)
    rule = [c for c in checks if c.name == "product_first_api_level"][0]
    assert rule.passed is False


def test_check_board_first_api_level_fail(dry_runner):
    def fake_getprop(runner, name):
        return {"ro.build.characteristics": "phone",
                "ro.product.first_api_level": "31",
                "ro.board.first_api_level": "35"}.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        checks = check_baseline_coherence(dry_runner)
    rule = [c for c in checks if c.name == "board_first_api_level"][0]
    assert rule.passed is False


def test_check_runtime_sdk_fail(dry_runner):
    def fake_getprop(runner, name):
        return {"ro.build.characteristics": "phone",
                "ro.product.first_api_level": "31",
                "ro.board.first_api_level": "31",
                "ro.build.version.sdk": "35"}.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        checks = check_baseline_coherence(dry_runner)
    rule = [c for c in checks if c.name == "runtime_sdk"][0]
    assert rule.passed is False


def test_check_board_platform_fail(dry_runner):
    def fake_getprop(runner, name):
        return {"ro.build.characteristics": "phone",
                "ro.product.first_api_level": "31",
                "ro.board.first_api_level": "31",
                "ro.build.version.sdk": "34",
                "ro.board.platform": "sm8450"}.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        checks = check_baseline_coherence(dry_runner)
    rule = [c for c in checks if c.name == "board_platform"][0]
    assert rule.passed is False


def test_check_patch_coherence_fail(dry_runner):
    def fake_getprop(runner, name):
        return {"ro.build.characteristics": "phone",
                "ro.product.first_api_level": "31",
                "ro.board.first_api_level": "31",
                "ro.build.version.sdk": "34",
                "ro.board.platform": "mt6789",
                "ro.build.version.security_patch": "2025-03-01",
                "ro.vendor.build.version.security_patch": "2025-01-01"}.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        checks = check_baseline_coherence(dry_runner)
    rule = [c for c in checks if c.name == "patch_coherence"][0]
    assert rule.passed is False


def test_check_missing_props(dry_runner):
    def fake_getprop(runner, name):
        return None

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        checks = check_baseline_coherence(dry_runner)

    assert all(not c.passed for c in checks)


# ── cmd_attestation_verify ─────────────────────────────────────────

def test_verify_invalid_mode(dry_runner):
    rc = cmd_attestation_verify(dry_runner, mode="invalid")
    assert rc == EXIT_USAGE_ERROR


def test_verify_baseline_all_pass(dry_runner):
    def fake_getprop(runner, name):
        props = {
            "ro.build.characteristics": "phone",
            "ro.product.first_api_level": "31",
            "ro.board.first_api_level": "31",
            "ro.build.version.sdk": "34",
            "ro.board.platform": "mt6789",
            "ro.build.version.security_patch": "2025-03-01",
            "ro.vendor.build.version.security_patch": "2025-03-01",
        }
        return props.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        rc = cmd_attestation_verify(dry_runner, mode="baseline")
    assert rc == EXIT_SUCCESS


def test_verify_baseline_fails(dry_runner):
    def fake_getprop(runner, name):
        props = {
            "ro.build.characteristics": "tablet",
            "ro.product.first_api_level": "34",
            "ro.board.first_api_level": "35",
            "ro.build.version.sdk": "35",
            "ro.board.platform": "sm8450",
        }
        return props.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        rc = cmd_attestation_verify(dry_runner, mode="baseline")
    assert rc == EXIT_OPERATIONAL_FAILURE


def test_verify_ben_fix_all_pass(dry_runner):
    report = VerifyReport(mode="ben-fix", verdict="PASS")
    with patch("q25ctl.attestation.run_attestation_verify", return_value=report), \
         patch.object(Path, "write_text"):
        rc = cmd_attestation_verify(dry_runner, mode="ben-fix")
    assert rc == EXIT_SUCCESS


def test_verify_ben_fix_hard_fail(dry_runner):
    report = VerifyReport(mode="ben-fix", verdict="HARD_FAIL")
    with patch("q25ctl.attestation.run_attestation_verify", return_value=report), \
         patch.object(Path, "write_text"):
        rc = cmd_attestation_verify(dry_runner, mode="ben-fix")
    assert rc == EXIT_OPERATIONAL_FAILURE
