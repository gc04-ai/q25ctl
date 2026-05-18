from pathlib import Path
from unittest.mock import patch

from q25ctl.attestation_state import DeploymentRecord, save_deployment
from q25ctl.cli import main
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_SUCCESS, EXIT_USAGE_ERROR


def test_attestation_help(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "attestation", "--help"])
    assert rc == EXIT_SUCCESS


def test_attestation_deploy_help(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "attestation", "deploy", "--help"])
    assert rc == EXIT_SUCCESS


def test_attestation_assist_help(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "attestation", "assist", "--help"])
    assert rc == EXIT_SUCCESS


def test_attestation_verify_help(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "attestation", "verify", "--help"])
    assert rc == EXIT_SUCCESS


def test_attestation_rollback_help(tmp_path: Path):
    rc = main(["--dry-run", "--state-path", str(tmp_path / "state.json"), "attestation", "rollback", "--help"])
    assert rc == EXIT_SUCCESS


def test_attestation_deploy_ben_fix(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path), "attestation", "deploy", "--mode", "ben-fix"])
    assert rc == EXIT_SUCCESS


def test_attestation_deploy_baseline_with_keybox(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main([
        "--dry-run", "--state-path", str(state_path),
        "attestation", "deploy", "--mode", "baseline", "--keybox", "/tmp/keybox.xml",
    ])
    assert rc == EXIT_SUCCESS


def test_attestation_deploy_baseline_without_keybox_fails(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main([
        "--dry-run", "--state-path", str(state_path),
        "attestation", "deploy", "--mode", "baseline",
    ])
    assert rc == EXIT_USAGE_ERROR


def test_attestation_deploy_ben_fix_with_playcurlnext(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main([
        "--dry-run", "--state-path", str(state_path),
        "attestation", "deploy", "--mode", "ben-fix", "--enable-playcurlnext",
    ])
    assert rc == EXIT_SUCCESS


def test_attestation_deploy_invalid_mode_fails(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main([
        "--dry-run", "--state-path", str(state_path),
        "attestation", "deploy", "--mode", "invalid",
    ])
    assert rc == EXIT_USAGE_ERROR


def test_attestation_assist_ben_fix(tmp_path: Path):
    from q25ctl import attestation_assist as aam
    orig_dir = aam.ASSIST_LOG_DIR
    aam.ASSIST_LOG_DIR = tmp_path / "assist_logs"
    state_path = tmp_path / "state.json"
    try:
        with patch("builtins.input", return_value="y"):
            rc = main(["--dry-run", "--state-path", str(state_path), "attestation", "assist", "--mode", "ben-fix"])
        assert rc == EXIT_SUCCESS
    finally:
        aam.ASSIST_LOG_DIR = orig_dir


def test_attestation_assist_yes_mode(tmp_path: Path):
    from q25ctl import attestation_assist as aam
    orig_dir = aam.ASSIST_LOG_DIR
    aam.ASSIST_LOG_DIR = tmp_path / "assist_logs"
    state_path = tmp_path / "state.json"
    try:
        rc = main(["--dry-run", "--state-path", str(state_path), "attestation", "assist", "--mode", "ben-fix", "--yes"])
        assert rc == EXIT_SUCCESS
    finally:
        aam.ASSIST_LOG_DIR = orig_dir


def test_attestation_assist_invalid_mode_fails(tmp_path: Path):
    rc = main([
        "--dry-run", "--state-path", str(Path(tmp_path) / "state.json"),
        "attestation", "assist", "--mode", "invalid",
    ])
    assert rc == EXIT_USAGE_ERROR


def test_attestation_verify_ben_fix(tmp_path: Path):
    from q25ctl.attestation_verify import VerifyReport
    state_path = tmp_path / "state.json"
    report = VerifyReport(mode="ben-fix", verdict="PASS")
    with patch("q25ctl.attestation.run_attestation_verify", return_value=report):
        rc = main(["--dry-run", "--state-path", str(state_path), "attestation", "verify", "--mode", "ben-fix"])
    assert rc == EXIT_SUCCESS


def test_attestation_verify_baseline(tmp_path: Path):
    state_path = tmp_path / "state.json"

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
        rc = main(["--dry-run", "--state-path", str(state_path), "attestation", "verify", "--mode", "baseline"])
    assert rc == EXIT_SUCCESS


def test_attestation_rollback_requires_id(tmp_path: Path):
    state_path = tmp_path / "state.json"
    rc = main(["--dry-run", "--state-path", str(state_path), "attestation", "rollback"])
    assert rc == EXIT_USAGE_ERROR


def test_attestation_rollback_with_id(tmp_path: Path):
    from q25ctl import attestation_state as astate
    from q25ctl import state as _state
    _state.DEFAULT_STATE_DIR = tmp_path / ".q25ctl"
    astate.ATTESTATION_STATE_DIR = _state.DEFAULT_STATE_DIR / "attestation"
    astate.DEPLOYMENTS_FILE = astate.ATTESTATION_STATE_DIR / "deployments.json"

    save_deployment(DeploymentRecord(
        deployment_id="deploy-20260518-abc123",
        timestamp="2026-05-18T00:00:00",
        mode="ben-fix",
        artifact_keys=["busybox_ndk"],
        artifact_hashes={"busybox_ndk": "abc"},
        installed=["busybox_ndk"],
        skipped=[],
        status="success",
    ))
    state_path = tmp_path / "state.json"
    rc = main([
        "--dry-run", "--state-path", str(state_path),
        "attestation", "rollback", "--id", "deploy-20260518-abc123",
    ])
    assert rc == EXIT_SUCCESS
