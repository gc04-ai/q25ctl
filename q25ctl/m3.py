from __future__ import annotations

import os
import platform
from pathlib import Path

from q25ctl.state import ProvisionState
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SUCCESS,
    STAGE_STATUS_REQUIRES_USER_ACTION,
)


def _detect_mounted_drives() -> list[str]:
    system = platform.system().lower()
    drives: list[str] = []
    try:
        if system == "windows":
            for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
                root = f"{letter}:\\"
                if os.path.exists(root):
                    drives.append(root)
        else:
            for root in (Path("/media"), Path("/mnt"), Path("/Volumes")):
                if root.exists():
                    for child in root.iterdir():
                        if child.is_dir():
                            drives.append(str(child))
    except OSError:
        return []
    return drives


def cmd_keyboard_firmware(state: ProvisionState, firmware_file: str | None) -> int:
    if not firmware_file:
        print("Missing --file path to keyboard firmware binary.")
        return EXIT_OPERATIONAL_FAILURE

    fw_path = Path(firmware_file).expanduser()
    if not fw_path.exists() or not fw_path.is_file():
        print(f"Firmware file not found: {fw_path}")
        return EXIT_OPERATIONAL_FAILURE
    if fw_path.stat().st_size <= 0:
        print(f"Firmware file is empty: {fw_path}")
        return EXIT_OPERATIONAL_FAILURE

    drives = _detect_mounted_drives()
    print("Keyboard firmware assist (manual flow):")
    print(f"  Firmware file validated: {fw_path} ({fw_path.stat().st_size} bytes)")
    if drives:
        print("  Potential mounted removable targets detected:")
        for d in drives:
            print(f"    - {d}")
    else:
        print("  No mounted removable targets auto-detected (best-effort).")
    print("Manual steps:")
    print("  1. Put device keyboard MCU into firmware-update mode.")
    print("  2. Mount the keyboard updater storage volume on host.")
    print("  3. Copy firmware file to the mounted volume per vendor instructions.")
    print("  4. Safely eject/unmount.")
    print("  5. Reboot phone and test keyboard matrix/backlight.")
    print("Reminder: This command validates file and guidance only; it does not flash automatically.")

    state.set_stage(
        "keyboard_firmware",
        STAGE_STATUS_REQUIRES_USER_ACTION,
        note=f"Manual keyboard firmware update required with file: {fw_path}",
    )
    return EXIT_SUCCESS
