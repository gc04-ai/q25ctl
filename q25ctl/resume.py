from __future__ import annotations

from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_SUCCESS


STAGE_TO_COMMAND = {
    "doctor": "q25ctl doctor",
    "baseline_before_ota": "q25ctl baseline capture",
    "ota_prepare": "q25ctl ota prepare",
    "ota_verify": "q25ctl ota verify",
    "factory_reset_after_ota": "q25ctl factory-reset --confirm ERASE",
    "bootloader_unlock": "q25ctl bootloader unlock --confirm UNLOCK",
    "baseline_after_unlock": "q25ctl baseline capture",
    "root_prepare": "q25ctl root prepare --boot-image <path>",
    "root_flash": "q25ctl root flash --patched-boot-image <path>",
    "root_verify": "q25ctl root verify",
    "keyboard_firmware": "q25ctl keyboard firmware --file <path>",
    "imei_remediation": "q25ctl imei remediate --new-imei1 <15d> --new-imei2 <15d> --confirm-factory-defect FACTORY-DEFECT --confirm-apply APPLY-IMEI",
    "rcs_provision": "q25ctl rcs provision --phone-number +14805551234",
    "google_verify": "q25ctl google verify",
    "daily_driver": "q25ctl daily-driver apply",
    "integrity_audit": "q25ctl integrity audit",
}


def cmd_resume(state: ProvisionState) -> int:
    next_action = state.next_action()
    print(f"Next stage: {next_action}")
    stage_key = next_action.split(" ")[0]
    suggested = STAGE_TO_COMMAND.get(stage_key)
    if suggested:
        print(f"Suggested command: {suggested}")
    else:
        print("No specific command suggestion available.")
    return EXIT_SUCCESS
