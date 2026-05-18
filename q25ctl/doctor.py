import sys
from typing import Optional

from q25ctl.runner import CommandRunner, CommandExecutionError
from q25ctl.adb import adb, adb_shell, list_devices, getprop, is_authorized_device_present
from q25ctl.fastboot import fastboot, get_version as fastboot_version
from q25ctl.host import detect_host_os, is_wsl, which_binary, collect_host_summary
from q25ctl.state import ProvisionState, DEFAULT_STATE_DIR
from q25ctl.types import DoctorCheckResult, STAGE_STATUS_COMPLETE, STAGE_STATUS_FAILED, mask_serial
from q25ctl.logging_utils import jsonl_logger


def run_doctor(runner: CommandRunner, state: Optional[ProvisionState] = None) -> list[DoctorCheckResult]:
    jlog = jsonl_logger(DEFAULT_STATE_DIR / "logs")
    jlog.log("doctor_start")

    checks: list[DoctorCheckResult] = []

    host_summary = collect_host_summary()
    os_name = host_summary["os"]
    wsl = host_summary["isWsl"]
    adb_path = host_summary["adbPath"]
    fastboot_path = host_summary["fastbootPath"]

    checks.append(_check("Host OS", "PASS", f"Detected: {os_name}"))

    if wsl:
        checks.append(_check(
            "WSL detected",
            "WARN",
            "USB mode transitions (adb reboot bootloader / fastboot) may be flaky "
            "under WSL. If device disconnects, use usbipd-win to reattach or run "
            "from native Windows.",
        ))

    if adb_path:
        try:
            ver = adb(runner, ["--version"], check=True).stdout.splitlines()[0]
            checks.append(_check("adb", "PASS", f"Found: {adb_path}  |  {ver.strip()}"))
        except (CommandExecutionError, IndexError):
            checks.append(_check("adb", "PASS", f"Found: {adb_path}"))
    else:
        checks.append(_check("adb", "FAIL", "adb not found on PATH. Install platform-tools."))

    if fastboot_path:
        ver = fastboot_version(runner)
        checks.append(_check("fastboot", "PASS", f"Found: {fastboot_path}  |  {ver}"))
    else:
        checks.append(_check("fastboot", "FAIL", "fastboot not found on PATH."))

    devices = list_devices(runner)
    if devices:
        for serial, status in devices:
            masked = mask_serial(serial)
            if status == "device":
                checks.append(_check("ADB device", "PASS", f"{masked} (authorized)"))
            elif status == "unauthorized":
                checks.append(_check("ADB device", "WARN", f"{masked} (unauthorized)"))
            else:
                checks.append(_check("ADB device", "WARN", f"{masked} ({status})"))
    else:
        checks.append(_check("ADB device", "WARN", "No devices connected via ADB"))

    if is_authorized_device_present(runner):
        model = getprop(runner, "ro.product.model")
        manufacturer = getprop(runner, "ro.product.manufacturer")
        build = getprop(runner, "ro.build.display.id")
        android_ver = getprop(runner, "ro.build.version.release")

        if model:
            checks.append(_check("Device model", "INFO", model))
        if manufacturer:
            checks.append(_check("Manufacturer", "INFO", manufacturer))
        if build:
            checks.append(_check("Build", "INFO", build))
        if android_ver:
            checks.append(_check("Android", "INFO", android_ver))

        checks.append(_collect_battery(runner))
        checks.append(_collect_root_check(runner))

    _print_results(checks)

    if state:
        state.set_host_info(os_name, wsl, adb_path, fastboot_path)
        if is_authorized_device_present(runner):
            serial = devices[0][0] if devices else None
            model = getprop(runner, "ro.product.model")
            build = getprop(runner, "ro.build.display.id")
            android_ver = getprop(runner, "ro.build.version.release")
            state.set_device_info(serial=serial, model=model, build=build, android_version=android_ver)
        has_failures = any(c.status == "FAIL" for c in checks)
        state.set_stage("doctor", STAGE_STATUS_FAILED if has_failures else STAGE_STATUS_COMPLETE)

    jlog.log("doctor_complete", checks=len(checks), failures=sum(1 for c in checks if c.status == "FAIL"))
    jlog.close()
    return checks


def _check(name: str, status: str, message: str) -> DoctorCheckResult:
    return DoctorCheckResult(name=name, status=status, message=message)


def _collect_battery(runner: CommandRunner) -> DoctorCheckResult:
    try:
        result = adb_shell(runner, "dumpsys battery", check=True)
        for line in result.stdout.splitlines():
            line = line.strip()
            if line.startswith("level:"):
                return _check("Battery", "INFO", f"Level: {line.split()[1]}%")
        return _check("Battery", "INFO", "Could not parse level")
    except (CommandExecutionError, FileNotFoundError):
        return _check("Battery", "WARN", "Could not query battery")


def _collect_root_check(runner: CommandRunner) -> DoctorCheckResult:
    try:
        result = adb_shell(runner, "su -c id", root=False, check=True, best_effort=True)
        if result.returncode == 0 and "uid=0" in result.stdout:
            return _check("Root", "PASS", "Root shell accessible")
        elif result.stdout.strip():
            return _check("Root", "WARN", "su executed but uid=0 not found — check KernelSU")
        else:
            return _check("Root", "INFO", "No root access (expected before rooting)")
    except (CommandExecutionError, FileNotFoundError):
        return _check("Root", "INFO", "No root access (expected before rooting)")


def _print_results(checks: list[DoctorCheckResult]) -> None:
    print("\n=== Q25 Doctor Summary ===\n")
    for c in checks:
        tag = c.status
        if tag == "PASS":
            tag_display = "\033[92mPASS\033[0m"
        elif tag == "WARN":
            tag_display = "\033[93mWARN\033[0m"
        elif tag == "FAIL":
            tag_display = "\033[91mFAIL\033[0m"
        else:
            tag_display = f"\033[94m{tag}\033[0m"
        print(f"  [{tag_display}] {c.name}")
        if c.message:
            print(f"         {c.message}")
    print()
