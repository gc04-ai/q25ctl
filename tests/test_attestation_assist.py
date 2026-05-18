import json
from pathlib import Path
from unittest.mock import patch

import pytest

from q25ctl.attestation_assist import (
    ASSIST_LOG_DIR,
    BEN_FIX_STEPS,
    AssistSession,
    AssistStep,
    run_attestation_assist,
)
from q25ctl.runner import CommandRunner


@pytest.fixture
def dry_runner():
    return CommandRunner(dry_run=True, verbose=False)


# ── AssistStep ─────────────────────────────────────────────────────

def test_assist_step_defaults():
    s = AssistStep(step_id="s1", title="Step 1", instructions="Do the thing")
    assert s.confirmed is False
    assert s.detail == ""
    assert "\u2713" in s.status_char or "\u25a0" in s.status_char


def test_assist_step_confirmed():
    s = AssistStep(step_id="s1", title="Step 1", instructions="Do the thing", confirmed=True)
    assert s.confirmed is True
    assert "\u2713" in s.status_char


def test_assist_step_not_confirmed():
    s = AssistStep(step_id="s1", title="Step 1", instructions="Do the thing", confirmed=False)
    assert s.confirmed is False
    assert "\u25a0" in s.status_char


# ── BEN_FIX_STEPS ──────────────────────────────────────────────────

def test_ben_fix_steps_have_expected_steps():
    step_ids = [s.step_id for s in BEN_FIX_STEPS]
    assert "open_tricky_store" in step_ids
    assert "bulk_select_packages" in step_ids
    assert "valid_keystore" in step_ids
    assert "security_patch_date" in step_ids
    assert "pif_refresh" in step_ids
    assert "play_store_debug" in step_ids
    assert "key_attestation_verify" in step_ids
    assert "playcurlnext_optional" in step_ids


def test_ben_fix_steps_count():
    assert len(BEN_FIX_STEPS) == 8


def test_ben_fix_steps_all_have_instructions():
    for s in BEN_FIX_STEPS:
        assert s.instructions, f"Step {s.step_id} missing instructions"
        assert s.title, f"Step {s.step_id} missing title"


# ── AssistSession ──────────────────────────────────────────────────

def test_assist_session_all_confirmed():
    session = AssistSession(
        mode="ben-fix",
        steps=[AssistStep(step_id="s1", title="S1", instructions="", confirmed=True),
               AssistStep(step_id="s2", title="S2", instructions="", confirmed=True)],
    )
    assert session.all_confirmed is True
    assert session.confirmed_count == 2


def test_assist_session_not_all_confirmed():
    session = AssistSession(
        mode="ben-fix",
        steps=[AssistStep(step_id="s1", title="S1", instructions="", confirmed=True),
               AssistStep(step_id="s2", title="S2", instructions="", confirmed=False)],
    )
    assert session.all_confirmed is False
    assert session.confirmed_count == 1


def test_assist_session_no_steps():
    session = AssistSession(mode="ben-fix")
    assert session.all_confirmed is True
    assert session.confirmed_count == 0


# ── run_attestation_assist — --yes mode ────────────────────────────

def test_assist_yes_mode_confirms_all(dry_runner):
    with patch.object(Path, "write_text"):
        rc = run_attestation_assist(dry_runner, mode="ben-fix", yes=True)
    assert rc == 0


def test_assist_yes_mode_logs_all_confirmed(dry_runner, tmp_path):
    from q25ctl import attestation_assist as aam
    orig_dir = aam.ASSIST_LOG_DIR
    aam.ASSIST_LOG_DIR = tmp_path / ".q25ctl" / "attestation" / "assist"

    try:
        rc = run_attestation_assist(dry_runner, mode="ben-fix", yes=True)
        assert rc == 0

        log_files = list(aam.ASSIST_LOG_DIR.glob("assist-*.json"))
        assert len(log_files) == 1
        log_data = json.loads(log_files[0].read_text(encoding="utf-8"))
        assert log_data["completed"] is True
        assert log_data["confirmed_count"] == len(BEN_FIX_STEPS)
        assert log_data["total_steps"] == len(BEN_FIX_STEPS)
        assert log_data["mode"] == "ben-fix"
        assert log_data["session_id"].startswith("assist-")
    finally:
        aam.ASSIST_LOG_DIR = orig_dir


# ── run_attestation_assist — interactive mode (mock input) ─────────

def test_assist_interactive_all_yes(dry_runner):
    with patch("builtins.input", return_value="y"), patch.object(Path, "write_text"):
        rc = run_attestation_assist(dry_runner, mode="ben-fix", yes=False)
    assert rc == 0


def test_assist_interactive_default_yes(dry_runner):
    with patch("builtins.input", return_value=""), patch.object(Path, "write_text"):
        rc = run_attestation_assist(dry_runner, mode="ben-fix", yes=False)
    assert rc == 0


def test_assist_interactive_skip(dry_runner):
    with patch("builtins.input", return_value="n"), patch.object(Path, "write_text"):
        rc = run_attestation_assist(dry_runner, mode="ben-fix", yes=False)
    assert rc == 0


def test_assist_interactive_mixed(dry_runner):
    answers = iter(["y", "n", "y", "n", "y", "n", "y", "n"])
    with patch("builtins.input", lambda _: next(answers)), patch.object(Path, "write_text"):
        rc = run_attestation_assist(dry_runner, mode="ben-fix", yes=False)
    assert rc == 0


# ── run_attestation_assist — mode validation ───────────────────────

def test_assist_invalid_mode(dry_runner):
    rc = run_attestation_assist(dry_runner, mode="invalid")
    assert rc == 1


def test_assist_baseline_not_supported(dry_runner):
    rc = run_attestation_assist(dry_runner, mode="baseline")
    assert rc == 1


# ── run_attestation_assist — log persistence ───────────────────────

def test_assist_log_contains_all_steps(dry_runner, tmp_path):
    from q25ctl import attestation_assist as aam
    orig_dir = aam.ASSIST_LOG_DIR
    aam.ASSIST_LOG_DIR = tmp_path / ".q25ctl" / "attestation" / "assist"

    try:
        with patch("builtins.input", side_effect=["y"] * len(BEN_FIX_STEPS)):
            rc = run_attestation_assist(dry_runner, mode="ben-fix", yes=False)
        assert rc == 0

        log_files = list(aam.ASSIST_LOG_DIR.glob("assist-*.json"))
        log_data = json.loads(log_files[0].read_text(encoding="utf-8"))
        assert len(log_data["steps"]) == len(BEN_FIX_STEPS)
        assert all(s["confirmed"] for s in log_data["steps"])
        assert log_data["confirmed_count"] == len(BEN_FIX_STEPS)
    finally:
        aam.ASSIST_LOG_DIR = orig_dir


def test_assist_log_skipped_steps(dry_runner, tmp_path):
    from q25ctl import attestation_assist as aam
    orig_dir = aam.ASSIST_LOG_DIR
    aam.ASSIST_LOG_DIR = tmp_path / ".q25ctl" / "attestation" / "assist"

    try:
        with patch("builtins.input", return_value="n"):
            rc = run_attestation_assist(dry_runner, mode="ben-fix", yes=False)
        assert rc == 0

        log_files = list(aam.ASSIST_LOG_DIR.glob("assist-*.json"))
        log_data = json.loads(log_files[0].read_text(encoding="utf-8"))
        assert log_data["confirmed_count"] == 0
        assert all(not s["confirmed"] for s in log_data["steps"])
    finally:
        aam.ASSIST_LOG_DIR = orig_dir
