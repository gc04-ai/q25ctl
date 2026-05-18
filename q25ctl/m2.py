from __future__ import annotations

from q25ctl.adb import adb, adb_shell, getprop
from q25ctl.fastboot import fastboot
from q25ctl.state import ProvisionState
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SAFETY_GATE_REFUSED,
    EXIT_SUCCESS,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_IN_PROGRESS,
    STAGE_STATUS_REQUIRES_USER_ACTION,
)


def cmd_ota_prepare(runner, state: ProvisionState) -> int:
    state.set_stage("ota_prepare", STAGE_STATUS_IN_PROGRESS, note="Preparing OTA handoff")
    adb(runner, ["reboot", "recovery"])
    state.set_stage(
        "ota_prepare",
        STAGE_STATUS_REQUIRES_USER_ACTION,
        note="Apply OTA manually on device via local update; then run q25ctl ota verify",
    )
    print("Device reboot requested into recovery.")
    print("Manual step: apply OTA from local update on phone, then run 'q25ctl ota verify'.")
    return EXIT_SUCCESS


def cmd_ota_verify(runner, state: ProvisionState, expected_build: str | None = None) -> int:
    build = getprop(runner, "ro.build.display.id")
    state.set_device_info(build=build)
    if expected_build and build != expected_build:
        print(f"OTA verify failed: expected build '{expected_build}' but found '{build}'.")
        return EXIT_OPERATIONAL_FAILURE
    state.set_stage("ota_verify", STAGE_STATUS_COMPLETE, note=f"Build verified: {build}")
    print(f"OTA verify complete. Current build: {build}")
    return EXIT_SUCCESS


def cmd_factory_reset(runner, state: ProvisionState, confirm: str) -> int:
    if confirm != "ERASE":
        print("Refusing factory reset. Re-run with --confirm ERASE.")
        return EXIT_SAFETY_GATE_REFUSED
    state.set_stage("factory_reset_after_ota", STAGE_STATUS_IN_PROGRESS)
    adb_shell(runner, "recovery --wipe_data")
    state.set_stage(
        "factory_reset_after_ota",
        STAGE_STATUS_REQUIRES_USER_ACTION,
        note="Factory reset triggered; complete setup + USB debugging re-enable before next step",
    )
    print("Factory reset command issued.")
    return EXIT_SUCCESS


def cmd_bootloader_unlock(runner, state: ProvisionState, confirm: str) -> int:
    if confirm != "UNLOCK":
        print("Refusing bootloader unlock. Re-run with --confirm UNLOCK.")
        return EXIT_SAFETY_GATE_REFUSED
    state.set_stage("bootloader_unlock", STAGE_STATUS_IN_PROGRESS)
    adb(runner, ["reboot", "bootloader"])
    fastboot(runner, ["flashing", "unlock"])
    state.set_stage(
        "bootloader_unlock",
        STAGE_STATUS_REQUIRES_USER_ACTION,
        note="Confirm unlock physically on device with volume/power keys; device will wipe/reboot",
    )
    print("Unlock command sent. Confirm unlock on the device hardware keys.")
    return EXIT_SUCCESS


def cmd_root_prepare(runner, state: ProvisionState, boot_image: str | None) -> int:
    if not boot_image:
        print("Missing --boot-image path.")
        return EXIT_OPERATIONAL_FAILURE
    state.set_artifact("bootImage", boot_image)
    state.set_stage("root_prepare", STAGE_STATUS_REQUIRES_USER_ACTION, note="Patch boot image in KernelSU Next")
    print("Root prepare complete: boot image recorded. Patch it on-device, then run root flash.")
    return EXIT_SUCCESS


def cmd_root_flash(runner, state: ProvisionState, patched_boot_image: str | None) -> int:
    if not patched_boot_image:
        print("Missing --patched-boot-image path.")
        return EXIT_OPERATIONAL_FAILURE
    state.set_artifact("patchedBootImage", patched_boot_image)
    state.set_stage("root_flash", STAGE_STATUS_IN_PROGRESS)
    adb(runner, ["reboot", "bootloader"])
    fastboot(runner, ["flash", "boot", patched_boot_image])
    fastboot(runner, ["reboot"])
    state.set_stage("root_flash", STAGE_STATUS_COMPLETE, note="Patched boot image flashed")
    print("Root flash completed.")
    return EXIT_SUCCESS


def cmd_root_verify(runner, state: ProvisionState) -> int:
    result = adb_shell(runner, "id", root=True, check=False)
    if "uid=0(" not in (result.stdout or ""):
        print("Root verify failed: did not detect uid=0.")
        return EXIT_OPERATIONAL_FAILURE
    state.set_stage("root_verify", STAGE_STATUS_COMPLETE, note="su -c id returned uid=0")
    print("Root verify passed.")
    return EXIT_SUCCESS
