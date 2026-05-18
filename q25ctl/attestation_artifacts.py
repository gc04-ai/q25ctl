from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

BEN_FIX_DIR = Path("analysis/ben-fix")

REQUIRED_ARTIFACTS: dict[str, str] = {
    "busybox_ndk": "BusyBox-ndk 1.36.1_13614.zip",
    "zygisknext": "Zygisk Next-v1.3.2.zip",
    "pif": "Play Integrity Fork-v16-1.zip",
    "tricky_store": "Tricky Store-v1.4.1-1.zip",
    "tricky_addon": "TrickyAddonModule-v4.3.zip",
}

OPTIONAL_ARTIFACTS: dict[str, str] = {
    "playcurlnext": "playcurlNEXT-patched-a1.zip",
}


@dataclass
class ArtifactEntry:
    key: str
    filename: str
    path: Path | None
    sha256: str | None
    found: bool

    @property
    def is_valid(self) -> bool:
        return self.found and self.sha256 is not None


@dataclass
class ArtifactManifest:
    root: Path
    required: list[ArtifactEntry] = field(default_factory=list)
    optional: list[ArtifactEntry] = field(default_factory=list)

    @property
    def all(self) -> list[ArtifactEntry]:
        return self.required + self.optional

    @property
    def missing(self) -> list[ArtifactEntry]:
        return [e for e in self.all if not e.found]

    @property
    def invalid(self) -> list[ArtifactEntry]:
        return [e for e in self.all if e.found and not e.is_valid]

    @property
    def valid(self) -> list[ArtifactEntry]:
        return [e for e in self.all if e.is_valid]

    @property
    def all_required_found(self) -> bool:
        return all(e.found for e in self.required)

    @property
    def all_required_valid(self) -> bool:
        return all(e.is_valid for e in self.required)

    def summary(self) -> dict:
        return {
            "root": str(self.root),
            "required_total": len(self.required),
            "required_found": sum(1 for e in self.required if e.found),
            "required_valid": sum(1 for e in self.required if e.is_valid),
            "optional_found": sum(1 for e in self.optional if e.found),
            "missing": [e.key for e in self.missing],
            "invalid": [e.key for e in self.invalid],
        }


def _sha256(path: Path) -> str | None:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(65536), b""):
                h.update(block)
        return h.hexdigest()
    except (OSError, PermissionError):
        return None


def _discover(root: Path, manifest: dict[str, str]) -> list[ArtifactEntry]:
    entries: list[ArtifactEntry] = []
    for key, filename in manifest.items():
        path = root / filename
        if path.is_file():
            entries.append(
                ArtifactEntry(
                    key=key,
                    filename=filename,
                    path=path,
                    sha256=_sha256(path),
                    found=True,
                )
            )
        else:
            entries.append(
                ArtifactEntry(
                    key=key,
                    filename=filename,
                    path=None,
                    sha256=None,
                    found=False,
                )
            )
    return entries


def build_manifest(root: Path = BEN_FIX_DIR) -> ArtifactManifest:
    return ArtifactManifest(
        root=root,
        required=_discover(root, REQUIRED_ARTIFACTS),
        optional=_discover(root, OPTIONAL_ARTIFACTS),
    )


def validate_manifest(root: Path = BEN_FIX_DIR) -> ArtifactManifest:
    manifest = build_manifest(root)
    return manifest


def iter_artifact_paths(root: Path = BEN_FIX_DIR) -> Iterator[tuple[str, Path]]:
    manifest = build_manifest(root)
    for entry in manifest.all:
        if entry.path is not None:
            yield entry.key, entry.path
