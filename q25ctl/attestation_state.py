from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from q25ctl.state import DEFAULT_STATE_DIR

ATTESTATION_STATE_DIR = DEFAULT_STATE_DIR / "attestation"
DEPLOYMENTS_FILE = ATTESTATION_STATE_DIR / "deployments.json"


@dataclass
class DeploymentRecord:
    deployment_id: str
    timestamp: str
    mode: str
    artifact_keys: list[str]
    artifact_hashes: dict[str, str]
    installed: list[str]
    skipped: list[str]
    status: str
    keybox_path: str | None = None
    playcurlnext_enabled: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _ensure_dir() -> Path:
    ATTESTATION_STATE_DIR.mkdir(parents=True, exist_ok=True)
    return ATTESTATION_STATE_DIR


def _load_deployments() -> list[dict]:
    if DEPLOYMENTS_FILE.exists():
        try:
            raw = DEPLOYMENTS_FILE.read_text(encoding="utf-8")
            return json.loads(raw)
        except (json.JSONDecodeError, OSError):
            return []
    return []


def _save_deployments(deployments: list[dict]) -> None:
    _ensure_dir()
    DEPLOYMENTS_FILE.write_text(
        json.dumps(deployments, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def save_deployment(record: DeploymentRecord) -> None:
    deployments = _load_deployments()
    deployments.append(record.to_dict())
    _save_deployments(deployments)


def load_deployments() -> list[DeploymentRecord]:
    raw_list = _load_deployments()
    return [DeploymentRecord(**d) for d in raw_list]


def get_deployment(deployment_id: str) -> Optional[DeploymentRecord]:
    for d in load_deployments():
        if d.deployment_id == deployment_id:
            return d
    return None


def get_installed_hashes() -> dict[str, str]:
    result: dict[str, str] = {}
    for d in load_deployments():
        if d.status == "success":
            for key in d.installed:
                if key in d.artifact_hashes:
                    result[key] = d.artifact_hashes[key]
    return result


def generate_deployment_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"deploy-{ts}"


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()
