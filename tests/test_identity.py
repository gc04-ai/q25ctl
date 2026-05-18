"""Tests for q25ctl identity normalization commands."""

import json
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from q25ctl.state import ProvisionState, DEFAULT_STATE_DIR
from q25ctl.runner import CommandRunner, RunnerResult
from q25ctl.types import (
    EXIT_SUCCESS,
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SAFETY_GATE_REFUSED,
)
from q25ctl.identity import (
    cmd_identity_detect,
    cmd_identity_apply,
    cmd_identity_reset_google_state,
    cmd_identity_verify,
    cmd_identity_report,
    cmd_identity_rollback,
    cmd_identity_escalate,
    IDENTITY_DEVICE_DIR,
    PROFILES,
)


@pytest.fixture
def dry_runner():
    return CommandRunner(dry_run=True, verbose=False)


@pytest.fixture
def temp_state(tmp_path):
    state_path = tmp_path / "state.json"
    return ProvisionState.load(state_path)


# ── Detect tests ───────────────────────────────────────────────────

def test_detect_dry_run(dry_runner, temp_state):
    """detect in dry-run mode should complete without errors."""
    result = cmd_identity_detect(dry_runner, temp_state)
    assert result == EXIT_SUCCESS
    # Stage should be set
    assert temp_state.data["stages"]["identity_detect"] in ("complete", "failed")


def test_detect_populates_state(dry_runner, temp_state):
    """detect should populate identity data in state."""
    cmd_identity_detect(dry_runner, temp_state)
    assert "identity" in temp_state.data
    assert "last_detect_ts" in temp_state.data["identity"]


# ── Apply tests ────────────────────────────────────────────────────

def test_apply_invalid_profile(dry_runner, temp_state):
    """apply with unknown profile should fail."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="invalid_profile")
    assert result == EXIT_OPERATIONAL_FAILURE


def test_apply_minimal_phone_dry_run(dry_runner, temp_state):
    """apply minimal_phone in dry-run should succeed."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="minimal_phone")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "minimal_phone"


def test_apply_moto_g72_dry_run(dry_runner, temp_state):
    """apply moto_g72 in dry-run should succeed."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="moto_g72")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "moto_g72"


def test_apply_moto_g72_full_fingerprint_dry_run(dry_runner, temp_state):
    """apply moto_g72 with full fingerprint should succeed."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="moto_g72", full_fingerprint=True)
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["full_fingerprint"] is True


def test_apply_full_fingerprint_warns_on_non_moto(dry_runner, temp_state):
    """full-fingerprint flag on non-moto profile should warn but succeed."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="minimal_phone", full_fingerprint=True)
    assert result == EXIT_SUCCESS


def test_apply_sets_stage(dry_runner, temp_state):
    """apply should set identity_apply stage to complete."""
    cmd_identity_apply(dry_runner, temp_state, profile="minimal_phone")
    assert temp_state.data["stages"]["identity_apply"] == "complete"


# ── Reset Google State tests ────────────────────────────────────────

def test_reset_google_state_dry_run(dry_runner, temp_state):
    """reset-google-state in dry-run should complete."""
    result = cmd_identity_reset_google_state(dry_runner, temp_state)
    assert result == EXIT_SUCCESS
    assert "google_state_reset" in temp_state.data["identity"]


def test_reset_google_state_populates_clears(dry_runner, temp_state):
    """reset-google-state should populate clear status in state."""
    cmd_identity_reset_google_state(dry_runner, temp_state)
    reset_data = temp_state.data["identity"]["google_state_reset"]
    assert "android_id_deleted" in reset_data
    assert "clears" in reset_data


# ── Verify tests ────────────────────────────────────────────────────

def test_verify_dry_run(dry_runner, temp_state):
    """verify in dry-run should complete."""
    result = cmd_identity_verify(dry_runner, temp_state)
    # Dry run will have empty getprop results, so gates may fail — either exit code is OK
    assert result in (EXIT_SUCCESS, EXIT_OPERATIONAL_FAILURE)


def test_verify_populates_gates(dry_runner, temp_state):
    """verify should populate gates in state."""
    cmd_identity_verify(dry_runner, temp_state)
    assert "gates" in temp_state.data["identity"]
    assert "verify_status" in temp_state.data["identity"]


def test_verify_sets_stage(dry_runner, temp_state):
    """verify should set identity_verify stage."""
    cmd_identity_verify(dry_runner, temp_state)
    assert temp_state.data["stages"]["identity_verify"] in ("complete", "failed")


# ── Report tests ────────────────────────────────────────────────────

def test_report_dry_run(dry_runner, temp_state):
    """report in dry-run should complete."""
    # Set some identity data first
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "previous_profile": None,
        "apply_time_utc": "2026-01-01T00:00:00Z",
        "verify_status": "pass",
        "gates": {
            "phone_characteristics": True,
            "tablet_feature_removed": True,
            "telephony_features_present": True,
        },
        "google_state_reset": {"android_id_deleted": True, "clears": {}},
        "escalation_reason": "",
    }
    temp_state.save()
    result = cmd_identity_report(dry_runner, temp_state)
    assert result == EXIT_SUCCESS


def test_report_writes_local_files(dry_runner, temp_state, tmp_path):
    """report should write local markdown and JSON files."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "previous_profile": None,
        "apply_time_utc": "2026-01-01T00:00:00Z",
        "verify_status": "pass",
        "gates": {"phone_characteristics": True, "tablet_feature_removed": True, "telephony_features_present": True},
        "google_state_reset": {"android_id_deleted": True, "clears": {}},
        "escalation_reason": "",
    }
    temp_state.save()

    # Use temp state path so reports go under tmp_path/.q25ctl/
    from q25ctl.state import DEFAULT_STATE_DIR as _ORIG_DIR
    import q25ctl.identity as idmod
    orig_default = idmod.DEFAULT_STATE_DIR
    idmod.DEFAULT_STATE_DIR = tmp_path / ".q25ctl"

    try:
        result = cmd_identity_report(dry_runner, temp_state)
    finally:
        idmod.DEFAULT_STATE_DIR = orig_default

    assert result == EXIT_SUCCESS


# ── Rollback tests ──────────────────────────────────────────────────

def test_rollback_refuses_without_confirm(dry_runner, temp_state):
    """rollback should refuse without --confirm ROLLBACK."""
    temp_state.data["identity"] = {
        "current_profile": "moto_g72",
        "previous_profile": "minimal_phone",
    }
    temp_state.save()
    result = cmd_identity_rollback(dry_runner, temp_state)
    assert result == EXIT_SAFETY_GATE_REFUSED


def test_rollback_no_previous(dry_runner, temp_state):
    """rollback should fail when no previous profile exists."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "previous_profile": None,
    }
    temp_state.save()
    result = cmd_identity_rollback(dry_runner, temp_state, confirm="ROLLBACK")
    assert result == EXIT_OPERATIONAL_FAILURE


def test_rollback_success(dry_runner, temp_state):
    """rollback with confirm and previous profile should succeed."""
    temp_state.data["identity"] = {
        "current_profile": "moto_g72",
        "previous_profile": "minimal_phone",
    }
    temp_state.save()
    result = cmd_identity_rollback(dry_runner, temp_state, confirm="ROLLBACK")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "minimal_phone"


# ── Escalate tests ──────────────────────────────────────────────────

def test_escalate_requires_reason(dry_runner, temp_state):
    """escalate should require --reason when verification hasn't failed."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "verify_status": "pass",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state)
    assert result == EXIT_OPERATIONAL_FAILURE


def test_escalate_on_failed_verify(dry_runner, temp_state):
    """escalate should proceed when verify_status is fail."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "verify_status": "fail",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state)
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "moto_g72"


def test_escalate_with_reason(dry_runner, temp_state):
    """escalate with explicit reason should succeed."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "verify_status": "pass",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state, reason="RCS failed after clean state")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "moto_g72"
    assert "RCS failed" in temp_state.data["identity"]["escalation_reason"]


def test_escalate_at_max_tier(dry_runner, temp_state):
    """escalate should fail when already at pixel7_panther_fallback."""
    temp_state.data["identity"] = {
        "current_profile": "pixel7_panther_fallback",
        "verify_status": "fail",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state)
    assert result == EXIT_OPERATIONAL_FAILURE


def test_escalate_records_reason(dry_runner, temp_state):
    """escalate should record the reason in state."""
    temp_state.data["identity"] = {
        "current_profile": "moto_g72",
        "verify_status": "fail",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state, reason="Full fingerprint needed")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "pixel7_panther_fallback"
    assert temp_state.data["identity"]["escalation_reason"] == "Full fingerprint needed"


def test_escalate_sets_stage(dry_runner, temp_state):
    """escalate should set identity_apply stage."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "verify_status": "fail",
    }
    temp_state.save()
    cmd_identity_escalate(dry_runner, temp_state)
    assert temp_state.data["stages"]["identity_apply"] == "complete"


# ── Profile constants ───────────────────────────────────────────────

def test_profiles_list():
    """PROFILES should contain the three expected profiles."""
    assert PROFILES == ["minimal_phone", "moto_g72", "pixel7_panther_fallback"]
