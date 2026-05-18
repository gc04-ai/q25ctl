from pathlib import Path

import pytest

from q25ctl.attestation_artifacts import (
    REQUIRED_ARTIFACTS,
    OPTIONAL_ARTIFACTS,
    ArtifactEntry,
    ArtifactManifest,
    BEN_FIX_DIR,
    build_manifest,
    validate_manifest,
    iter_artifact_paths,
)


@pytest.fixture
def real_manifest() -> ArtifactManifest:
    return build_manifest()


def test_real_manifest_has_expected_artifacts(real_manifest: ArtifactManifest):
    assert len(real_manifest.required) == len(REQUIRED_ARTIFACTS)
    assert len(real_manifest.optional) == len(OPTIONAL_ARTIFACTS)
    keys = [e.key for e in real_manifest.required]
    assert "busybox_ndk" in keys
    assert "zygisknext" in keys
    assert "pif" in keys
    assert "tricky_store" in keys
    assert "tricky_addon" in keys


def test_all_required_artifacts_exist_in_ben_fix_dir(real_manifest: ArtifactManifest):
    missing = [e.key for e in real_manifest.required if not e.found]
    assert not missing, f"Required artifacts missing: {missing}"


def test_all_required_artifacts_have_sha256(real_manifest: ArtifactManifest):
    invalid = [e.key for e in real_manifest.required if not e.is_valid]
    assert not invalid, f"Required artifacts without valid sha256: {invalid}"


def test_optional_playcurlnext_may_or_may_not_exist(real_manifest: ArtifactManifest):
    playcurl = [e for e in real_manifest.optional if e.key == "playcurlnext"]
    assert len(playcurl) == 1
    entry = playcurl[0]
    assert entry.filename == OPTIONAL_ARTIFACTS["playcurlnext"]


def test_missing_artifact_reporting(tmp_path: Path):
    bad_root = tmp_path / "nonexistent"
    bad_root.mkdir()
    manifest = build_manifest(bad_root)
    assert all(not e.found for e in manifest.required)
    assert manifest.all_required_found is False
    total_artifacts = len(REQUIRED_ARTIFACTS) + len(OPTIONAL_ARTIFACTS)
    assert len(manifest.missing) == total_artifacts


def test_validate_manifest_returns_manifest():
    manifest = validate_manifest()
    assert isinstance(manifest, ArtifactManifest)


def test_iter_artifact_paths_yields_found_paths():
    paths = list(iter_artifact_paths())
    assert len(paths) == len(REQUIRED_ARTIFACTS) + len(OPTIONAL_ARTIFACTS)
    for key, path in paths:
        assert isinstance(key, str)
        assert isinstance(path, Path)
        assert path.exists()


def test_artifact_entry_is_valid_only_when_found_and_has_sha256():
    valid = ArtifactEntry(key="test", filename="f.zip", path=Path("f.zip"), sha256="abc", found=True)
    assert valid.is_valid is True

    not_found = ArtifactEntry(key="test", filename="f.zip", path=None, sha256=None, found=False)
    assert not_found.is_valid is False

    found_no_hash = ArtifactEntry(key="test", filename="f.zip", path=Path("f.zip"), sha256=None, found=True)
    assert found_no_hash.is_valid is False


def test_manifest_summary(real_manifest: ArtifactManifest):
    summary = real_manifest.summary()
    assert summary["required_total"] == len(REQUIRED_ARTIFACTS)
    assert summary["required_found"] == len(REQUIRED_ARTIFACTS)
    assert summary["required_valid"] == len(REQUIRED_ARTIFACTS)
    assert summary["missing"] == []
    assert summary["invalid"] == []


def test_manifest_summary_with_missing(tmp_path: Path):
    bad_root = tmp_path / "empty"
    bad_root.mkdir()
    manifest = build_manifest(bad_root)
    summary = manifest.summary()
    assert summary["required_found"] == 0
    total_artifacts = len(REQUIRED_ARTIFACTS) + len(OPTIONAL_ARTIFACTS)
    assert len(summary["missing"]) == total_artifacts
