from __future__ import annotations

from q25ctl.adb import adb_shell
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_SUCCESS, STAGE_STATUS_COMPLETE


def cmd_integrity_audit(runner, state: ProvisionState) -> int:
    print("Play Integrity / Wallet / Work-app audit (report-only, best-effort):")
    print("  - This command does NOT bypass integrity checks.")
    print("  - This command does NOT guarantee Strong Integrity outcomes.")

    checks = {
        "play_services": _pkg_exists(runner, "com.google.android.gms"),
        "play_store": _pkg_exists(runner, "com.android.vending"),
        "wallet": _pkg_exists(runner, "com.google.android.apps.walletnfcrel"),
    }
    for name, ok in checks.items():
        print(f"  {name}: {'present' if ok else 'missing'}")

    print("Manual validation checklist:")
    print("  1. Open Play Store and ensure device is certified (if shown by build).")
    print("  2. Open Wallet and verify contactless setup eligibility.")
    print("  3. Open required work apps and validate device trust posture.")
    print("  4. Capture screenshots/errors for support bundle if failures occur.")

    state.data.setdefault("integrity", {})
    state.data["integrity"]["lastAudit"] = checks
    state.set_stage(
        "integrity_audit",
        STAGE_STATUS_COMPLETE,
        note="Report-only integrity audit executed (best-effort)",
    )
    state.save()
    return EXIT_SUCCESS


def _pkg_exists(runner, pkg: str) -> bool:
    r = adb_shell(runner, f"pm path {pkg}", check=False, best_effort=True)
    return "package:" in (r.stdout or "")
