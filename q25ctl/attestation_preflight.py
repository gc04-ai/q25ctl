from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from q25ctl.adb import adb_shell, is_authorized_device_present, list_devices
from q25ctl.attestation_artifacts import BEN_FIX_DIR, build_manifest
from q25ctl.host import which_binary
from q25ctl.runner import CommandRunner

DEFAULT_CONFLICT_BLOCKLIST: list[str] = [
    "magisk",
    "magiskhide",
    "shamiko",
    "unmount",
]

HOST_REQUIRED_COMMANDS: list[str] = ["adb"]
DEVICE_REQUIRED_COMMANDS: list[str] = ["su", "pm", "dumpsys", "ls", "cat", "sed"]
BUSYBOX_DEVICE_PATH = "/data/adb/modules/busybox-ndk/system/bin/busybox"


@dataclass
class PreflightCheckResult:
    name: str
    status: str
    message: str
    remediation: str | None = None


@dataclass
class PreflightReport:
    checks: list[PreflightCheckResult] = field(default_factory=list)
    mode: str = "ben-fix"

    @property
    def passed(self) -> bool:
        return all(c.status != "FAIL" for c in self.checks)

    @property
    def all_pass(self) -> bool:
        return all(c.status == "PASS" for c in self.checks)

    @property
    def failures(self) -> list[PreflightCheckResult]:
        return [c for c in self.checks if c.status == "FAIL"]

    @property
    def warnings(self) -> list[PreflightCheckResult]:
        return [c for c in self.checks if c.status == "WARN"]

    def print(self) -> None:
        for c in self.checks:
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
            print(f"         {c.message}")
            if c.remediation:
                print(f"         \033[94m remedy:\033[0m {c.remediation}")
        print()
        status_str = "\033[92mPASS\033[0m" if self.passed else "\033[91mFAIL\033[0m"
        print(f"  Result: {status_str}")
        print()


def _check_host_command(name: str, *, dry_run: bool = False) -> PreflightCheckResult:
    found = which_binary(name)
    if found:
        return PreflightCheckResult(
            name=f"host:{name}",
            status="PASS",
            message=f"Found at {found}",
        )
    if dry_run:
        return PreflightCheckResult(
            name=f"host:{name}",
            status="WARN",
            message=f"Command '{name}' not found on PATH (dry-run mode)",
            remediation="Install platform-tools for adb/fastboot before non-dry-run deploy.",
        )
    return PreflightCheckResult(
        name=f"host:{name}",
        status="FAIL",
        message=f"Command '{name}' not found on PATH",
        remediation="Install platform-tools for adb/fastboot, or the relevant package.",
    )


def _check_busybox_artifact() -> PreflightCheckResult:
    manifest = build_manifest(BEN_FIX_DIR)
    bb = [e for e in manifest.required if e.key == "busybox_ndk"]
    if bb and bb[0].found:
        return PreflightCheckResult(
            name="artifact:busybox_ndk",
            status="PASS",
            message=f"BusyBox NDK artifact present at {bb[0].path}",
        )
    return PreflightCheckResult(
        name="artifact:busybox_ndk",
        status="FAIL",
        message="BusyBox NDK artifact not found in analysis/ben-fix/",
        remediation="Place BusyBox-ndk zip in analysis/ben-fix/ or install via adb before proceeding.",
    )


def _check_device_busybox(runner: CommandRunner) -> PreflightCheckResult:
    try:
        r = adb_shell(runner, f"test -f {BUSYBOX_DEVICE_PATH} && echo exists", check=False, best_effort=True)
        if r and r.stdout and "exists" in r.stdout:
            return PreflightCheckResult(
                name="device:busybox",
                status="PASS",
                message=f"BusyBox found on device at {BUSYBOX_DEVICE_PATH}",
            )
    except Exception:
        pass
    return PreflightCheckResult(
        name="device:busybox",
        status="WARN",
        message="BusyBox not detected on device (may be needed for shell operations)",
        remediation="Install BusyBox-ndk module before running deploy, or confirm alternative tools are available.",
    )


def _check_conflicting_modules(
    runner: CommandRunner,
    blocklist: Sequence[str] | None = None,
) -> list[PreflightCheckResult]:
    if blocklist is None:
        blocklist = DEFAULT_CONFLICT_BLOCKLIST
    results: list[PreflightCheckResult] = []
    if not is_authorized_device_present(runner):
        results.append(
            PreflightCheckResult(
                name="device:conflicts",
                status="WARN",
                message="No authorized device — skipping module conflict scan",
                remediation="Connect and authorize a device via ADB.",
            )
        )
        return results

    try:
        r = adb_shell(runner, "ls /data/adb/modules/ 2>/dev/null || echo __empty__", check=False, best_effort=True)
        installed = [m.strip() for m in (r.stdout or "").strip().splitlines() if m.strip() and m.strip() != "__empty__"]
    except Exception:
        installed = []

    detected_conflicts = [m for m in installed if m in blocklist]
    if detected_conflicts:
        results.append(
            PreflightCheckResult(
                name="device:conflicts",
                status="FAIL",
                message=f"Conflicting module(s) detected: {', '.join(detected_conflicts)}",
                remediation=f"Remove or disable conflicting modules: {', '.join(detected_conflicts)}. "
                "Use `q25ctl attestation deploy` only after clean state.",
            )
        )
    else:
        results.append(
            PreflightCheckResult(
                name="device:conflicts",
                status="PASS",
                message="No conflicting modules detected",
            )
        )

    return results


def _check_device_commands(runner: CommandRunner) -> list[PreflightCheckResult]:
    results: list[PreflightCheckResult] = []
    if not is_authorized_device_present(runner):
        results.append(
            PreflightCheckResult(
                name="device:commands",
                status="WARN",
                message="No authorized device — skipping device command checks",
                remediation="Connect and authorize a device via ADB.",
            )
        )
        return results

    for cmd in DEVICE_REQUIRED_COMMANDS:
        try:
            r = adb_shell(runner, f"command -v {cmd} >/dev/null 2>&1 && echo ok", check=False, best_effort=True)
            ok = r and r.stdout and "ok" in r.stdout
        except Exception:
            ok = False
        if ok:
            results.append(
                PreflightCheckResult(
                    name=f"device:cmd:{cmd}",
                    status="PASS",
                    message=f"Command '{cmd}' available on device",
                )
            )
        else:
            results.append(
                PreflightCheckResult(
                    name=f"device:cmd:{cmd}",
                    status="WARN",
                    message=f"Command '{cmd}' not found on device",
                    remediation="Install BusyBox or ensure the command is available in the device shell path.",
                )
            )

    return results


def run_attestation_preflight(
    runner: CommandRunner,
    mode: str = "ben-fix",
    conflict_blocklist: Sequence[str] | None = None,
) -> PreflightReport:
    report = PreflightReport(mode=mode)

    report.checks.append(_check_busybox_artifact())
    report.checks.append(_check_device_busybox(runner))

    for cmd in HOST_REQUIRED_COMMANDS:
        report.checks.append(_check_host_command(cmd, dry_run=getattr(runner, "dry_run", False)))

    report.checks.extend(_check_conflicting_modules(runner, conflict_blocklist))
    report.checks.extend(_check_device_commands(runner))

    return report
