from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from q25ctl.adb import adb_shell
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SUCCESS, STAGE_STATUS_COMPLETE, STAGE_STATUS_REQUIRES_USER_ACTION


def cmd_google_verify(runner, state: ProvisionState) -> int:
    print("Google verify (best-effort):")
    checks = {
        "play_store": _pkg_exists(runner, "com.android.vending"),
        "play_services": _pkg_exists(runner, "com.google.android.gms"),
        "google_services_framework": _pkg_exists(runner, "com.google.android.gsf"),
    }
    for key, val in checks.items():
        print(f"  {key}: {'OK' if val else 'MISSING'}")
    if all(checks.values()):
        state.set_stage("google_verify", STAGE_STATUS_COMPLETE, note="Core Google packages present")
        return EXIT_SUCCESS
    state.set_stage("google_verify", STAGE_STATUS_REQUIRES_USER_ACTION, note="Missing Google packages; manual remediation needed")
    return EXIT_OPERATIONAL_FAILURE


def cmd_daily_driver_apply(state: ProvisionState) -> int:
    print("Daily-driver apply checklist:")
    print("  1. Enable lock screen + biometrics.")
    print("  2. Update all Play apps; grant critical permissions.")
    print("  3. Configure backups, Find My Device, emergency contacts.")
    print("  4. Validate calls, SMS, data, Wi-Fi, Bluetooth, hotspot.")
    print("  5. Reboot once and re-verify baseline functions.")
    state.set_stage("daily_driver", STAGE_STATUS_REQUIRES_USER_ACTION, note="Manual daily-driver checklist in progress")
    return EXIT_SUCCESS


def cmd_android_auto_verify(runner, state: ProvisionState) -> int:
    pkg_ok = _pkg_exists(runner, "com.google.android.projection.gearhead")
    if pkg_ok:
        print("Android Auto app present.")
        print("Manual verify: plug into vehicle/head unit and confirm projection session starts.")
        state.set_stage("daily_driver", STAGE_STATUS_COMPLETE, note="Android Auto package present; manual in-car verify still required")
        return EXIT_SUCCESS
    print("Android Auto package not detected. Install/update Android Auto and retry.")
    return EXIT_OPERATIONAL_FAILURE


def cmd_support_bundle_collect(state: ProvisionState, out_dir: str | None) -> int:
    root = Path(out_dir or ".q25ctl/support-bundles")
    root.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bundle = root / f"bundle-{ts}.json"
    bundle.write_text(json.dumps(state.data, indent=2) + "\n", encoding="utf-8")
    print(f"Support bundle written: {bundle}")
    return EXIT_SUCCESS


def _pkg_exists(runner, pkg: str) -> bool:
    r = adb_shell(runner, f"pm path {pkg}", check=False, best_effort=True)
    return "package:" in (r.stdout or "")
