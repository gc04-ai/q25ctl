"""Integration-style tests verifying the attestation runbook commands are wired."""

from pathlib import Path
from unittest.mock import patch

import pytest

from q25ctl.cli import main
from q25ctl.types import EXIT_SUCCESS, EXIT_USAGE_ERROR


def test_runbook_deploy_ben_fix_help_works():
    rc = main(["attestation", "deploy", "--help"])
    assert rc == EXIT_SUCCESS


def test_runbook_deploy_baseline_help_works():
    rc = main(["attestation", "deploy", "--help"])
    assert rc == EXIT_SUCCESS


def test_runbook_assist_ben_fix_help_works():
    rc = main(["attestation", "assist", "--help"])
    assert rc == EXIT_SUCCESS


def test_runbook_verify_ben_fix_help_works():
    rc = main(["attestation", "verify", "--help"])
    assert rc == EXIT_SUCCESS


def test_runbook_verify_baseline_help_works():
    rc = main(["attestation", "verify", "--help"])
    assert rc == EXIT_SUCCESS


def test_runbook_rollback_help_works():
    rc = main(["attestation", "rollback", "--help"])
    assert rc == EXIT_SUCCESS


def test_runbook_harden_help_works():
    rc = main(["attestation", "harden", "--help"])
    assert rc == EXIT_SUCCESS


def test_runbook_deploy_ben_fix_dry_run(tmp_path: Path):
    state_path = tmp_path / "state.json"
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_pf, \
         patch("q25ctl.attestation.build_manifest") as mock_bm:
        mock_pf.return_value.passed = True
        mock_pf.return_value.print = lambda: None
        manifest = _fake_manifest()
        mock_bm.return_value = manifest
        rc = main(["--dry-run", "--state-path", str(state_path),
                   "attestation", "deploy", "--mode", "ben-fix"])
    assert rc == EXIT_SUCCESS


def test_runbook_deploy_baseline_dry_run(tmp_path: Path):
    state_path = tmp_path / "state.json"
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_pf, \
         patch("q25ctl.attestation.build_manifest") as mock_bm:
        mock_pf.return_value.passed = True
        mock_pf.return_value.print = lambda: None
        manifest = _fake_manifest()
        mock_bm.return_value = manifest
        rc = main(["--dry-run", "--state-path", str(state_path),
                   "attestation", "deploy", "--mode", "baseline", "--keybox", "/tmp/kb.xml"])
    assert rc == EXIT_SUCCESS


def test_runbook_assist_ben_fix_dry_run(tmp_path: Path):
    state_path = tmp_path / "state.json"
    with patch("builtins.input", return_value="y"):
        rc = main(["--dry-run", "--state-path", str(state_path),
                   "attestation", "assist", "--mode", "ben-fix"])
    assert rc == EXIT_SUCCESS


def test_runbook_assist_yes_dry_run(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path),
               "attestation", "assist", "--mode", "ben-fix", "--yes"])
    assert rc == EXIT_SUCCESS


def test_runbook_verify_baseline_dry_run(tmp_path: Path):
    state_path = tmp_path / "state.json"
    props = {
        "ro.build.characteristics": "phone",
        "ro.product.first_api_level": "31",
        "ro.board.first_api_level": "31",
        "ro.build.version.sdk": "34",
        "ro.board.platform": "mt6789",
        "ro.build.version.security_patch": "2025-03-01",
        "ro.vendor.build.version.security_patch": "2025-03-01",
    }

    def fake_getprop(_, name):
        return props.get(name)

    with patch("q25ctl.attestation._get_prop", side_effect=fake_getprop):
        rc = main(["--dry-run", "--state-path", str(state_path),
                   "attestation", "verify", "--mode", "baseline"])
    assert rc == EXIT_SUCCESS


def test_runbook_verify_ben_fix_dry_run(tmp_path: Path):
    from q25ctl.attestation_verify import VerifyReport
    state_path = tmp_path / "state.json"
    report = VerifyReport(mode="ben-fix", verdict="PASS")
    with patch("q25ctl.attestation.run_attestation_verify", return_value=report):
        rc = main(["--dry-run", "--state-path", str(state_path),
                   "attestation", "verify", "--mode", "ben-fix"])
    assert rc == EXIT_SUCCESS


def test_runbook_rollback_dry_run(tmp_path: Path):
    from q25ctl import attestation_state as astate
    from q25ctl import state as _state
    _state.DEFAULT_STATE_DIR = tmp_path / ".q25ctl"
    astate.ATTESTATION_STATE_DIR = _state.DEFAULT_STATE_DIR / "attestation"
    astate.DEPLOYMENTS_FILE = astate.ATTESTATION_STATE_DIR / "deployments.json"

    from q25ctl.attestation_state import DeploymentRecord, save_deployment
    save_deployment(DeploymentRecord(
        deployment_id="deploy-rollback-test",
        timestamp="2026-01-01T00:00:00",
        mode="ben-fix",
        artifact_keys=["busybox_ndk"],
        artifact_hashes={"busybox_ndk": "abc"},
        installed=["busybox_ndk"],
        skipped=[],
        status="success",
    ))

    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path),
               "attestation", "rollback", "--id", "deploy-rollback-test"])
    assert rc == EXIT_SUCCESS


def test_runbook_harden_dry_run(tmp_path: Path):
    from q25ctl.attestation_verify import VerifyReport
    state_path = tmp_path / "state.json"
    report = VerifyReport(mode="ben-fix", verdict="PASS")
    with patch("q25ctl.attestation._check_ksu_manager_installed", return_value=False), \
         patch("q25ctl.attestation.run_attestation_verify", return_value=report):
        rc = main(["--dry-run", "--state-path", str(state_path),
                   "attestation", "harden", "--uninstall-ksu-manager", "--confirm", "HARDEN"])
    assert rc == EXIT_SUCCESS


def test_runbook_deploy_baseline_missing_keybox_fails(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path),
               "attestation", "deploy", "--mode", "baseline"])
    assert rc == EXIT_USAGE_ERROR


def test_runbook_deploy_ben_fix_with_playcurlnext_dry_run(tmp_path: Path):
    state_path = tmp_path / "state.json"
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_pf, \
         patch("q25ctl.attestation.build_manifest") as mock_bm:
        mock_pf.return_value.passed = True
        mock_pf.return_value.print = lambda: None
        manifest = _fake_manifest(include_playcurl=True)
        mock_bm.return_value = manifest
        rc = main(["--dry-run", "--state-path", str(state_path),
                   "attestation", "deploy", "--mode", "ben-fix", "--enable-playcurlnext"])
    assert rc == EXIT_SUCCESS


# ── helpers ────────────────────────────────────────────────────────

def _fake_manifest(include_playcurl: bool = False):
    from unittest.mock import MagicMock
    from q25ctl.attestation_artifacts import ArtifactEntry
    m = MagicMock()
    e = lambda k, sha="abc", found=True: ArtifactEntry(key=k, filename=f"{k}.zip",
                                                        path=Path(f"/fake/{k}.zip") if found else None,
                                                        sha256=sha, found=found)
    m.required = [e("busybox_ndk"), e("zygisknext"), e("pif"), e("tricky_store"), e("tricky_addon")]
    m.optional = [e("playcurlnext")] if include_playcurl else [e("playcurlnext", found=False)]
    m.all_required_valid = True
    return m
