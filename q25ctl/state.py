import copy
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from q25ctl.types import VALID_STAGE_STATUSES, STAGE_STATUS_PENDING, STAGE_STATUS_COMPLETE

DEFAULT_STATE_DIR = Path(".q25ctl")
DEFAULT_STATE_FILE = DEFAULT_STATE_DIR / "state.json"

DEFAULT_STAGES = {
    "doctor": STAGE_STATUS_PENDING,
    "baseline_before_ota": STAGE_STATUS_PENDING,
    "ota_prepare": STAGE_STATUS_PENDING,
    "ota_verify": STAGE_STATUS_PENDING,
    "factory_reset_after_ota": STAGE_STATUS_PENDING,
    "bootloader_unlock": STAGE_STATUS_PENDING,
    "baseline_after_unlock": STAGE_STATUS_PENDING,
    "root_prepare": STAGE_STATUS_PENDING,
    "root_flash": STAGE_STATUS_PENDING,
    "root_verify": STAGE_STATUS_PENDING,
    "identity_detect": STAGE_STATUS_PENDING,
    "identity_apply": STAGE_STATUS_PENDING,
    "identity_verify": STAGE_STATUS_PENDING,
    "keyboard_firmware": STAGE_STATUS_PENDING,
    "imei_remediation": "skipped",
    "rcs_provision": STAGE_STATUS_PENDING,
    "google_verify": STAGE_STATUS_PENDING,
    "daily_driver": STAGE_STATUS_PENDING,
    "integrity_audit": STAGE_STATUS_PENDING,
}

DEFAULT_SCHEMA: dict[str, Any] = {
    "schemaVersion": 1,
    "device": {
        "serial": None,
        "model": None,
        "build": None,
        "androidVersion": None,
    },
    "host": {
        "os": None,
        "isWsl": False,
        "adbPath": None,
        "fastbootPath": None,
    },
    "stages": dict(DEFAULT_STAGES),
    "artifacts": {
        "baselineBeforeOta": None,
        "baselineAfterUnlock": None,
        "bootImage": None,
        "patchedBootImage": None,
    },
    "identity": {
        "current_profile": None,
        "previous_profile": None,
        "apply_time_utc": None,
        "verify_status": None,
        "gates": {},
        "escalation_reason": None,
    },
}


class ProvisionState:
    def __init__(self, path: Path, data: dict[str, Any]):
        self.path = path
        self.data = data

    @classmethod
    def load(cls, path: Path = DEFAULT_STATE_FILE) -> "ProvisionState":
        if path.exists():
            raw = path.read_text(encoding="utf-8")
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as e:
                print(f"\n  [WARN] Corrupt state file at {path}")
                print(f"         {e}")
                backup = path.with_suffix(".json.corrupt")
                path.rename(backup)
                print(f"         Backed up to {backup}, starting fresh.\n")
                instance = cls(path, copy.deepcopy(DEFAULT_SCHEMA))
                instance.save()
                return instance
            merged = _merge_defaults(data)
            instance = cls(path, merged)
            instance.save()
            return instance
        instance = cls(path, copy.deepcopy(DEFAULT_SCHEMA))
        instance.save()
        return instance

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        tmp.replace(self.path)

    def set_stage(self, name: str, status: str, note: Optional[str] = None) -> None:
        if status not in VALID_STAGE_STATUSES:
            raise ValueError(
                f"Invalid stage status {status!r}. "
                f"Must be one of {sorted(VALID_STAGE_STATUSES)}"
            )
        if name not in self.data["stages"]:
            raise ValueError(f"Unknown stage {name!r}")
        self.data["stages"][name] = status
        if note:
            self.data.setdefault("stage_notes", {})[name] = note
        self.save()

    def set_host_info(
        self,
        os_name: str,
        is_wsl: bool,
        adb_path: Optional[str] = None,
        fastboot_path: Optional[str] = None,
    ) -> None:
        self.data["host"]["os"] = os_name
        self.data["host"]["isWsl"] = is_wsl
        self.data["host"]["adbPath"] = adb_path
        self.data["host"]["fastbootPath"] = fastboot_path
        self.save()

    def set_device_info(
        self,
        serial: Optional[str] = None,
        model: Optional[str] = None,
        build: Optional[str] = None,
        android_version: Optional[str] = None,
    ) -> None:
        if serial is not None:
            self.data["device"]["serial"] = serial
        if model is not None:
            self.data["device"]["model"] = model
        if build is not None:
            self.data["device"]["build"] = build
        if android_version is not None:
            self.data["device"]["androidVersion"] = android_version
        self.save()

    def set_artifact(self, key: str, value: Optional[str]) -> None:
        if key not in self.data["artifacts"]:
            raise ValueError(f"Unknown artifact key {key!r}")
        self.data["artifacts"][key] = value
        self.save()

    def next_action(self) -> str:
        stage_order = [
            "doctor",
            "baseline_before_ota",
            "ota_prepare",
            "ota_verify",
            "factory_reset_after_ota",
            "bootloader_unlock",
            "baseline_after_unlock",
            "root_prepare",
            "root_flash",
            "root_verify",
            "identity_detect",
            "identity_apply",
            "identity_verify",
            "keyboard_firmware",
            "imei_remediation",
            "rcs_provision",
            "google_verify",
            "daily_driver",
            "integrity_audit",
        ]
        for stage in stage_order:
            status = self.data["stages"].get(stage, STAGE_STATUS_PENDING)
            if status == STAGE_STATUS_PENDING:
                return stage
            if status == "requires_user_action":
                return f"{stage} (waiting for user action)"
        return "all stages complete"


def _merge_defaults(data: dict) -> dict:
    merged = copy.deepcopy(DEFAULT_SCHEMA)
    for section in ("device", "host", "artifacts"):
        if section in data:
            merged[section].update(data[section])
    if "stages" in data:
        merged["stages"].update(data["stages"])
    for k, v in data.items():
        if k not in merged:
            merged[k] = v
    return merged
