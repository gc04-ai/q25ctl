from __future__ import annotations

import re

from q25ctl.adb import adb_shell
from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SAFETY_GATE_REFUSED, EXIT_SUCCESS

IMEI_RE = re.compile(r"^\d{15}$")


def mask_imei(value: str) -> str:
    if len(value) < 6:
        return "*" * len(value)
    return f"{value[:2]}*********{value[-4:]}"


def _validate_imei(imei: str) -> bool:
    return bool(IMEI_RE.fullmatch(imei))


def cmd_imei_check(runner, state: ProvisionState) -> int:
    imei1 = _read_imei_slot(runner, "0")
    imei2 = _read_imei_slot(runner, "1")

    if not imei1 and not imei2:
        print("Could not read IMEI slots from device.")
        return EXIT_OPERATIONAL_FAILURE

    print("IMEI check:")
    if imei1:
        print(f"  slot0: {mask_imei(imei1)}")
    if imei2:
        print(f"  slot1: {mask_imei(imei2)}")
    if imei1 and imei2 and imei1 == imei2:
        print("  WARN: slot0 and slot1 are identical (possible factory-defect symptom).")
    elif imei1 and imei2:
        print("  INFO: slot0 and slot1 differ.")

    state.data.setdefault("imei", {})
    state.data["imei"]["lastCheck"] = {
        "slot0Masked": mask_imei(imei1) if imei1 else None,
        "slot1Masked": mask_imei(imei2) if imei2 else None,
    }
    state.save()
    return EXIT_SUCCESS


def cmd_imei_remediate(
    runner,
    state: ProvisionState,
    new_imei1: str | None,
    new_imei2: str | None,
    confirm_factory_defect: str,
    confirm_apply: str,
) -> int:
    if confirm_factory_defect != "FACTORY-DEFECT":
        print("Refusing remediation. Re-run with --confirm-factory-defect FACTORY-DEFECT.")
        return EXIT_SAFETY_GATE_REFUSED
    if confirm_apply != "APPLY-IMEI":
        print("Refusing remediation. Re-run with --confirm-apply APPLY-IMEI.")
        return EXIT_SAFETY_GATE_REFUSED

    if not new_imei1 or not new_imei2:
        print("Both --new-imei1 and --new-imei2 are required.")
        return EXIT_OPERATIONAL_FAILURE
    if not _validate_imei(new_imei1) or not _validate_imei(new_imei2):
        print("Invalid IMEI format: expected exactly 15 digits.")
        return EXIT_OPERATIONAL_FAILURE

    print("Applying IMEI remediation (factory-defect path).")
    print(f"  slot0 <= {mask_imei(new_imei1)}")
    print(f"  slot1 <= {mask_imei(new_imei2)}")

    adb_shell(runner, f"service call phone 1001 i32 0 s16 {new_imei1}")
    adb_shell(runner, f"service call phone 1001 i32 1 s16 {new_imei2}")

    state.data.setdefault("imei", {})
    state.data["imei"]["lastRemediationMasked"] = {
        "slot0Masked": mask_imei(new_imei1),
        "slot1Masked": mask_imei(new_imei2),
    }
    state.set_stage("imei_remediation", "complete", note="Factory-defect remediation path applied")
    state.save()
    return EXIT_SUCCESS


def _read_imei_slot(runner, slot: str) -> str | None:
    result = adb_shell(runner, f"service call iphonesubinfo 1 i32 {slot}", check=False, best_effort=True)
    text = (result.stdout or "").strip()
    m = re.search(r"(\d{15})", text)
    if m:
        return m.group(1)
    alt = adb_shell(runner, f"getprop gsm.imei{'' if slot == '0' else '2'}", check=False, best_effort=True)
    alt_text = (alt.stdout or "").strip()
    return alt_text if _validate_imei(alt_text) else None
