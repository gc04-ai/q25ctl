from __future__ import annotations

import re

from q25ctl.adb import adb_shell
from q25ctl.state import ProvisionState
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SUCCESS,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_REQUIRES_USER_ACTION,
)

PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def _valid_e164(phone_number: str) -> bool:
    return bool(PHONE_RE.fullmatch(phone_number))


def cmd_rcs_provision(state: ProvisionState, phone_number: str | None) -> int:
    if not phone_number or not _valid_e164(phone_number):
        print("Invalid --phone-number. Use E.164 format, e.g. +14805551234")
        return EXIT_OPERATIONAL_FAILURE

    print("RCS provisioning guide (safe/manual-first):")
    print("  1. Ensure SIM is active and default SMS app is Google Messages.")
    print("  2. Keep mobile data ON; disable VPN/private DNS during activation.")
    print("  3. Open Google Messages -> Settings -> RCS chats -> Turn on RCS chats.")
    print(f"  4. Confirm phone number shown is: {phone_number}")
    print("  5. Wait up to 15 minutes for status to move to Connected.")
    print("Retry path / warning:")
    print("  - If stuck on Verifying, do NOT factory reset first.")
    print("  - First: force-stop Messages + Carrier Services, clear app cache, reboot, retry.")
    print("  - Only perform deeper resets if you accept data-loss risk.")

    state.data.setdefault("rcs", {})
    state.data["rcs"]["phoneNumber"] = phone_number
    state.set_stage(
        "rcs_provision",
        STAGE_STATUS_REQUIRES_USER_ACTION,
        note="Manual in-app RCS activation in progress",
    )
    state.save()
    return EXIT_SUCCESS


def cmd_rcs_verify(runner, state: ProvisionState) -> int:
    # Best-effort introspection only; many builds do not expose direct status via shell.
    result = adb_shell(
        runner,
        "dumpsys activity service com.google.android.apps.messaging/.rcs.RcsService",
        check=False,
        best_effort=True,
    )
    out = (result.stdout or "") + "\n" + (result.stderr or "")
    lowered = out.lower()
    if "connected" in lowered:
        print("RCS verify: Connected (best-effort signal from dumpsys).")
        state.set_stage("rcs_provision", STAGE_STATUS_COMPLETE, note="RCS connected")
        return EXIT_SUCCESS

    print("RCS verify: Not confirmed as connected via host-side checks.")
    print("Manual verify on device: Messages -> Settings -> RCS chats -> Status should be Connected.")
    print("If not connected, retry path:")
    print("  1. Confirm mobile data and carrier SMS service availability.")
    print("  2. Clear Messages/Carrier Services cache and reboot.")
    print("  3. Toggle RCS chats off/on and wait again.")
    state.set_stage(
        "rcs_provision",
        STAGE_STATUS_REQUIRES_USER_ACTION,
        note="RCS not verified; manual retry required",
    )
    return EXIT_OPERATIONAL_FAILURE
