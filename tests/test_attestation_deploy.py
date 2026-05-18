from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from q25ctl.attestation import (
    BEN_FIX_ORDER,
    BASELINE_ORDER,
    cmd_attestation_deploy,
    cmd_attestation_rollback,
    _get_order,
)
from q25ctl.attestation_artifacts import (
    REQUIRED_ARTIFACTS,
    OPTIONAL_ARTIFACTS,
    ArtifactEntry,
)
from q25ctl.attestation_state import (
    DEPLOYMENTS_FILE,
    DeploymentRecord,
    generate_deployment_id,
    get_installed_hashes,
    load_deployments,
    save_deployment,
)
from q25ctl.runner import CommandRunner
from q25ctl.types import EXIT_SUCCESS, EXIT_OPERATIONAL_FAILURE, EXIT_USAGE_ERROR


@pytest.fixture
def dry_runner():
    return CommandRunner(dry_run=True, verbose=False)


@pytest.fixture(autouse=True)
def clean_deployments(tmp_path):
    """Redirect state dir to tmp_path and ensure clean state."""
    from q25ctl import attestation_state as astate
    from q25ctl import state

    orig_state = state.DEFAULT_STATE_DIR
    state.DEFAULT_STATE_DIR = tmp_path / ".q25ctl"
    astate.ATTESTATION_STATE_DIR = state.DEFAULT_STATE_DIR / "attestation"
    astate.DEPLOYMENTS_FILE = astate.ATTESTATION_STATE_DIR / "deployments.json"
    yield
    state.DEFAULT_STATE_DIR = orig_state


# ── Order helpers ──────────────────────────────────────────────────

def test_ben_fix_order():
    assert _get_order("ben-fix") == BEN_FIX_ORDER


def test_baseline_order():
    assert _get_order("baseline") == BASELINE_ORDER


def test_ben_fix_order_with_playcurlnext():
    order = _get_order("ben-fix")
    order_with_optional = order + ["playcurlnext"]
    assert order_with_optional[-1] == "playcurlnext"
    assert len(order_with_optional) == len(BEN_FIX_ORDER) + 1


def test_baseline_order_no_busybox():
    assert "busybox_ndk" not in BASELINE_ORDER


# ── Deployment record persistence ──────────────────────────────────

def test_save_and_load_deployment(tmp_path):
    record = DeploymentRecord(
        deployment_id="deploy-test-001",
        timestamp="2026-05-18T12:00:00",
        mode="ben-fix",
        artifact_keys=["busybox_ndk", "zygisknext"],
        artifact_hashes={"busybox_ndk": "abc", "zygisknext": "def"},
        installed=["busybox_ndk", "zygisknext"],
        skipped=[],
        status="success",
    )
    save_deployment(record)
    loaded = load_deployments()
    assert len(loaded) == 1
    assert loaded[0].deployment_id == "deploy-test-001"
    assert loaded[0].mode == "ben-fix"
    assert loaded[0].installed == ["busybox_ndk", "zygisknext"]


def test_multiple_deployments(tmp_path):
    for i in range(3):
        record = DeploymentRecord(
            deployment_id=f"deploy-{i}",
            timestamp="2026-01-01T00:00:00",
            mode="ben-fix",
            artifact_keys=[],
            artifact_hashes={},
            installed=[],
            skipped=[],
            status="success",
        )
        save_deployment(record)
    assert len(load_deployments()) == 3


def test_get_installed_hashes(tmp_path):
    save_deployment(DeploymentRecord(
        deployment_id="d1",
        timestamp="2026-01-01T00:00:00",
        mode="ben-fix",
        artifact_keys=["busybox_ndk"],
        artifact_hashes={"busybox_ndk": "hash1"},
        installed=["busybox_ndk"],
        skipped=[],
        status="success",
    ))
    hashes = get_installed_hashes()
    assert hashes.get("busybox_ndk") == "hash1"


def test_get_installed_hashes_ignores_failed(tmp_path):
    save_deployment(DeploymentRecord(
        deployment_id="d1",
        timestamp="2026-01-01T00:00:00",
        mode="ben-fix",
        artifact_keys=["busybox_ndk"],
        artifact_hashes={"busybox_ndk": "hash1"},
        installed=["busybox_ndk"],
        skipped=[],
        status="failed",
    ))
    hashes = get_installed_hashes()
    assert "busybox_ndk" not in hashes


# ── generate_deployment_id ─────────────────────────────────────────

def test_generate_deployment_id_format():
    did = generate_deployment_id()
    assert did.startswith("deploy-")
    assert len(did) > 10


# ── cmd_attestation_deploy — validation ────────────────────────────

def test_deploy_invalid_mode(dry_runner):
    rc = cmd_attestation_deploy(dry_runner, mode="invalid")
    assert rc == EXIT_USAGE_ERROR


def test_deploy_baseline_requires_keybox(dry_runner):
    rc = cmd_attestation_deploy(dry_runner, mode="baseline")
    assert rc == EXIT_USAGE_ERROR


def test_deploy_baseline_with_keybox(dry_runner):
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_preflight:
        mock_preflight.return_value.passed = True
        mock_preflight.return_value.print = lambda: None
        rc = cmd_attestation_deploy(dry_runner, mode="baseline", keybox_path="/tmp/kb.xml")
    assert rc == EXIT_SUCCESS


# ── cmd_attestation_deploy — preflight failure ─────────────────────

def test_deploy_preflight_fails(dry_runner):
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_preflight:
        mock_preflight.return_value.passed = False
        mock_preflight.return_value.print = lambda: None
        rc = cmd_attestation_deploy(dry_runner, mode="ben-fix")
    assert rc == EXIT_OPERATIONAL_FAILURE


# ── cmd_attestation_deploy — install order ─────────────────────────

def _entry(key: str, sha: str = "abc", found: bool = True) -> ArtifactEntry:
    return ArtifactEntry(
        key=key,
        filename=f"{key}.zip",
        path=Path(f"/fake/{key}.zip") if found else None,
        sha256=sha if found else None,
        found=found,
    )


def test_deploy_ben_fix_all_installed(dry_runner):
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_preflight, \
         patch("q25ctl.attestation.build_manifest") as mock_build:
        mock_preflight.return_value.passed = True
        mock_preflight.return_value.print = lambda: None
        manifest = MagicMock()
        manifest.all_required_valid = True
        manifest.required = [_entry("busybox_ndk"), _entry("zygisknext"),
                             _entry("pif"), _entry("tricky_store"), _entry("tricky_addon")]
        manifest.optional = [_entry("playcurlnext", found=False)]
        mock_build.return_value = manifest
        with patch("q25ctl.attestation.get_installed_hashes", return_value={}):
            with patch("q25ctl.attestation._install_module_zip", return_value=True) as mock_install:
                rc = cmd_attestation_deploy(dry_runner, mode="ben-fix")

    assert rc == EXIT_SUCCESS


def test_playcurlnext_is_last_when_enabled(dry_runner):
    recorded_order = []

    def tracking_install(runner, key, path):
        recorded_order.append(key)
        return True

    with patch("q25ctl.attestation.run_attestation_preflight") as mock_preflight, \
         patch("q25ctl.attestation.build_manifest") as mock_build:
        mock_preflight.return_value.passed = True
        mock_preflight.return_value.print = lambda: None
        manifest = MagicMock()
        manifest.all_required_valid = True
        manifest.required = [_entry("busybox_ndk"), _entry("zygisknext"),
                             _entry("pif"), _entry("tricky_store"), _entry("tricky_addon")]
        manifest.optional = [_entry("playcurlnext")]
        mock_build.return_value = manifest
        with patch("q25ctl.attestation.get_installed_hashes", return_value={}):
            with patch("q25ctl.attestation._install_module_zip", side_effect=tracking_install):
                rc = cmd_attestation_deploy(dry_runner, mode="ben-fix", enable_playcurlnext=True)

    assert rc == EXIT_SUCCESS
    assert recorded_order[-1] == "playcurlnext"
    assert len(recorded_order) == len(BEN_FIX_ORDER) + 1


def test_deploy_skips_already_installed(dry_runner):
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_preflight, \
         patch("q25ctl.attestation.build_manifest") as mock_build:
        mock_preflight.return_value.passed = True
        mock_preflight.return_value.print = lambda: None
        manifest = MagicMock()
        manifest.all_required_valid = True
        manifest.required = [_entry("busybox_ndk"), _entry("zygisknext", sha="def"),
                             _entry("pif"), _entry("tricky_store"), _entry("tricky_addon")]
        manifest.optional = [_entry("playcurlnext", found=False)]
        mock_build.return_value = manifest
        with patch("q25ctl.attestation.get_installed_hashes", return_value={"busybox_ndk": "abc"}):
            with patch("q25ctl.attestation._install_module_zip", return_value=True) as mock_install:
                rc = cmd_attestation_deploy(dry_runner, mode="ben-fix")

    assert rc == EXIT_SUCCESS
    installed_calls = [call[0][1] for call in mock_install.call_args_list]
    assert "busybox_ndk" not in installed_calls
    assert "zygisknext" in installed_calls


def test_deploy_all_already_installed_nothing_to_do(dry_runner):
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_preflight, \
         patch("q25ctl.attestation.build_manifest") as mock_build:
        mock_preflight.return_value.passed = True
        mock_preflight.return_value.print = lambda: None
        manifest = MagicMock()
        manifest.all_required_valid = True
        manifest.required = [_entry("busybox_ndk"), _entry("zygisknext"),
                             _entry("pif"), _entry("tricky_store"), _entry("tricky_addon")]
        manifest.optional = [_entry("playcurlnext", found=False)]
        mock_build.return_value = manifest
        with patch("q25ctl.attestation.get_installed_hashes",
                   return_value={"busybox_ndk": "abc", "zygisknext": "abc", "pif": "abc",
                                 "tricky_store": "abc", "tricky_addon": "abc"}):
            with patch("q25ctl.attestation._install_module_zip", return_value=True) as mock_install:
                rc = cmd_attestation_deploy(dry_runner, mode="ben-fix")

    assert rc == EXIT_SUCCESS
    mock_install.assert_not_called()


def test_deploy_install_failure(dry_runner):
    with patch("q25ctl.attestation.run_attestation_preflight") as mock_preflight, \
         patch("q25ctl.attestation.build_manifest") as mock_build:
        mock_preflight.return_value.passed = True
        mock_preflight.return_value.print = lambda: None
        manifest = MagicMock()
        manifest.all_required_valid = True
        manifest.required = [_entry("busybox_ndk"), _entry("zygisknext")]
        manifest.optional = [_entry("playcurlnext", found=False)]
        mock_build.return_value = manifest
        with patch("q25ctl.attestation.get_installed_hashes", return_value={}):
            with patch("q25ctl.attestation._install_module_zip", side_effect=[True, False]):
                rc = cmd_attestation_deploy(dry_runner, mode="ben-fix")

    assert rc == EXIT_OPERATIONAL_FAILURE


# ── cmd_attestation_rollback ────────────────────────────────────────

def test_rollback_no_id(dry_runner):
    rc = cmd_attestation_rollback(dry_runner, deployment_id="")
    assert rc == EXIT_USAGE_ERROR


def test_rollback_not_found(dry_runner):
    rc = cmd_attestation_rollback(dry_runner, deployment_id="nonexistent")
    assert rc == EXIT_OPERATIONAL_FAILURE


def test_rollback_success(dry_runner):
    record = DeploymentRecord(
        deployment_id="deploy-rollback-test",
        timestamp="2026-01-01T00:00:00",
        mode="ben-fix",
        artifact_keys=["busybox_ndk", "zygisknext"],
        artifact_hashes={"busybox_ndk": "abc", "zygisknext": "def"},
        installed=["busybox_ndk", "zygisknext"],
        skipped=[],
        status="success",
    )
    save_deployment(record)

    with patch("q25ctl.attestation._remove_module", return_value=True):
        rc = cmd_attestation_rollback(dry_runner, deployment_id="deploy-rollback-test")
    assert rc == EXIT_SUCCESS
