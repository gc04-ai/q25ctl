from __future__ import annotations

from q25ctl.state import ProvisionState
from q25ctl.types import EXIT_SUCCESS, EXIT_USAGE_ERROR


MENU_OPTIONS = [
    ("doctor", "Run host/device checks", "q25ctl doctor"),
    ("wait-for-adb", "Wait for authorized ADB", "q25ctl wait-for-adb"),
    ("baseline", "Capture baseline", "q25ctl baseline capture"),
    ("ota_prepare", "Prepare OTA", "q25ctl ota prepare"),
    ("ota_verify", "Verify OTA", "q25ctl ota verify"),
    ("factory_reset", "Factory reset", "q25ctl factory-reset --confirm ERASE"),
    ("bootloader_unlock", "Bootloader unlock", "q25ctl bootloader unlock --confirm UNLOCK"),
    ("root_prepare", "Root prepare", "q25ctl root prepare --boot-image <path>"),
    ("root_flash", "Root flash", "q25ctl root flash --patched-boot-image <path>"),
    ("root_verify", "Root verify", "q25ctl root verify"),
    ("keyboard", "Keyboard firmware assist", "q25ctl keyboard firmware --file <path>"),
    ("imei_check", "IMEI check", "q25ctl imei check"),
    ("imei_remediate", "IMEI remediate (factory-defect only)", "q25ctl imei remediate --new-imei1 <15d> --new-imei2 <15d> --confirm-factory-defect FACTORY-DEFECT --confirm-apply APPLY-IMEI"),
    ("rcs_provision", "RCS provision", "q25ctl rcs provision --phone-number +14805551234"),
    ("rcs_verify", "RCS verify", "q25ctl rcs verify"),
    ("google_verify", "Google verify", "q25ctl google verify"),
    ("daily_driver", "Daily-driver apply", "q25ctl daily-driver apply"),
    ("android_auto", "Android Auto verify", "q25ctl android-auto verify"),
    ("support_bundle", "Collect support bundle", "q25ctl support-bundle"),
    ("integrity_audit", "Integrity audit (report-only)", "q25ctl integrity audit"),
    ("resume", "Show next suggested step", "q25ctl resume"),
]


def cmd_guided(state: ProvisionState, selection: str | None = None) -> int:
    next_action = state.next_action()
    print("=== q25ctl Guided Workflow ===")
    print(f"Current next stage from state: {next_action}")
    print()
    for idx, (_, label, _) in enumerate(MENU_OPTIONS, start=1):
        print(f"{idx:2d}) {label}")
    print()
    print("Use: q25ctl guided --select <number>")

    if not selection:
        return EXIT_SUCCESS

    try:
        n = int(selection)
    except ValueError:
        print("Invalid selection: must be a number.")
        return EXIT_USAGE_ERROR

    if n < 1 or n > len(MENU_OPTIONS):
        print(f"Invalid selection: choose 1..{len(MENU_OPTIONS)}")
        return EXIT_USAGE_ERROR

    _, label, cmd = MENU_OPTIONS[n - 1]
    print(f"Selected: {label}")
    print(f"Run this command next:\n  {cmd}")
    return EXIT_SUCCESS
