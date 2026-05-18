from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from q25ctl.adb import adb_shell, getprop
from q25ctl.runner import CommandRunner
from q25ctl.state import DEFAULT_STATE_DIR

VERIFY_LOG_DIR = DEFAULT_STATE_DIR / "attestation" / "verify"

BEN_FIX_EXPECTED_MODULES: list[str] = [
    "busybox-ndk",
    "zygisknext",
    "pif",
    "tricky_store",
    "tricky_addon",
]

BASELINE_EXPECTED_MODULES: list[str] = [
    "zygisknext",
    "pif",
    "tricky_store",
    "tricky_addon",
]

KEY_ATTESTATION_PKG = "eu.chainfire.openauth"
NATIVE_DETECTOR_PKG = "com.scottyab.rootbeer"


@dataclass
class VerifyCheck:
    name: str
    status: str
    message: str
    remediation: Optional[str] = None


@dataclass
class VerifyReport:
    mode: str
    checks: list[VerifyCheck] = field(default_factory=list)
    verdict: str = "PASS"
    timestamp: str = ""
    raw_logs: dict[str, str] = field(default_factory=dict)

    @property
    def failures(self) -> list[VerifyCheck]:
        return [c for c in self.checks if c.status == "FAIL"]

    @property
    def warns(self) -> list[VerifyCheck]:
        return [c for c in self.checks if c.status in ("WARN", "SOFT_FAIL")]

    def print_report(self) -> None:
        print(f"\n=== Attestation Verify Report ({self.mode}) ===\n")
        for c in self.checks:
            tag_display = _color_status(c.status)
            print(f"  [{tag_display}] {c.name}")
            print(f"         {c.message}")
            if c.remediation:
                print(f"         \033[94m remedy:\033[0m {c.remediation}")
        print()
        verdict_tag = _color_status(self.verdict)
        print(f"  Verdict: {verdict_tag}")
        print()


def _color_status(status: str) -> str:
    if status == "PASS":
        return "\033[92mPASS\033[0m"
    if status in ("FAIL", "HARD_FAIL"):
        return "\033[91mFAIL\033[0m"
    if status in ("WARN", "SOFT_FAIL"):
        return "\033[93mWARN\033[0m"
    return f"\033[94m{status}\033[0m"


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _save_raw_log(report: VerifyReport, key: str, content: str) -> None:
    report.raw_logs[key] = content


def _save_report(report: VerifyReport) -> Path:
    VERIFY_LOG_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    path = VERIFY_LOG_DIR / f"verify-{ts}.json"
    data = {
        "timestamp": report.timestamp,
        "mode": report.mode,
        "verdict": report.verdict,
        "checks": [asdict(c) for c in report.checks],
        "raw_logs": report.raw_logs,
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _check_module_presence(runner: CommandRunner, module_name: str) -> VerifyCheck:
    try:
        r = adb_shell(runner, f"test -d /data/adb/modules/{module_name} && echo exists", check=False, best_effort=True)
        present = r is not None and r.stdout and "exists" in r.stdout
    except Exception:
        present = False

    if present:
        return VerifyCheck(
            name=f"module:{module_name}",
            status="PASS",
            message=f"Module '{module_name}' present at /data/adb/modules/{module_name}",
        )
    return VerifyCheck(
        name=f"module:{module_name}",
        status="FAIL",
        message=f"Module '{module_name}' not found in /data/adb/modules/",
        remediation=f"Deploy the '{module_name}' module with `q25ctl attestation deploy --mode <mode>`",
    )


def _check_boot_persistence(runner: CommandRunner, module_name: str) -> VerifyCheck:
    try:
        r = adb_shell(runner, f"cat /data/adb/modules/{module_name}/module.prop 2>/dev/null | head -1", check=False, best_effort=True)
        has_prop = r is not None and r.stdout is not None and len(r.stdout.strip()) > 0
    except Exception:
        has_prop = False

    if has_prop:
        return VerifyCheck(
            name=f"boot:{module_name}",
            status="PASS",
            message=f"Module '{module_name}' persisted (module.prop readable)",
        )
    return VerifyCheck(
        name=f"boot:{module_name}",
        status="FAIL",
        message=f"Module '{module_name}' module.prop not readable — may not have survived reboot",
        remediation="Reboot device and re-run verify. If still failing, re-deploy modules.",
    )


def _check_play_store_certification(runner: CommandRunner) -> VerifyCheck:
    try:
        r = adb_shell(runner, "dumpsys package com.android.vending 2>/dev/null | grep -i certified || echo __not_found__", check=False, best_effort=True)
        output = (r.stdout or "").strip()
    except Exception:
        output = ""

    if not output or "__not_found__" in output:
        try:
            r2 = adb_shell(runner, "pm list packages -f 2>/dev/null | grep -c com.android.vending || echo 0", check=False, best_effort=True)
            has_store = r2 is not None and r2.stdout and "0" not in r2.stdout.strip()
        except Exception:
            has_store = False

        if has_store:
            return VerifyCheck(
                name="play_store",
                status="SOFT_FAIL",
                message="Play Store is installed but certification state could not be parsed automatically",
                remediation="Open Play Store > Settings > About and check 'Play Integrity' status manually. "
                "Run `q25ctl attestation assist --mode ben-fix` and follow the Play Store debug step.",
            )
        return VerifyCheck(
            name="play_store",
            status="FAIL",
            message="Play Store package not found on device",
            remediation="Ensure Google services are installed. Re-run `q25ctl google verify`.",
        )

    certified = "certified" in output.lower()
    if certified:
        return VerifyCheck(
            name="play_store",
            status="PASS",
            message="Play Store certification state indicates device is certified",
        )
    return VerifyCheck(
        name="play_store",
        status="FAIL",
        message="Play Store present but not certified according to dumpsys",
        remediation="Run `q25ctl attestation assist --mode ben-fix` and check Play Store debug menu. "
        "Verify keybox and module configuration.",
    )


def _check_key_attestation_helper(runner: CommandRunner) -> VerifyCheck:
    try:
        r = adb_shell(runner, f"pm path {KEY_ATTESTATION_PKG} 2>/dev/null || echo __not_found__", check=False, best_effort=True)
        installed = r is not None and r.stdout and "__not_found__" not in r.stdout and "package:" in r.stdout
    except Exception:
        installed = False

    if installed:
        return VerifyCheck(
            name="key_attestation",
            status="PASS",
            message=f"KeyAttestation app ({KEY_ATTESTATION_PKG}) is installed",
        )
    return VerifyCheck(
        name="key_attestation",
        status="WARN",
        message=f"KeyAttestation app ({KEY_ATTESTATION_PKG}) not installed",
        remediation="Install KeyAttestation APK from analysis/ben-fix/ to validate keybox and attestation chain.",
    )


def _check_native_detector(runner: CommandRunner) -> VerifyCheck:
    for pkg in [NATIVE_DETECTOR_PKG, "com.scottyab.rootbeer", "com.topjohnwu.magisk"]:
        try:
            r = adb_shell(runner, f"pm path {pkg} 2>/dev/null || echo __not_found__", check=False, best_effort=True)
            installed = r is not None and r.stdout and "__not_found__" not in r.stdout and "package:" in r.stdout
            if installed:
                return VerifyCheck(
                    name="native_detector",
                    status="PASS",
                    message=f"Root/detector app ({pkg}) is installed",
                )
        except Exception:
            continue

    return VerifyCheck(
        name="native_detector",
        status="WARN",
        message="No root detection or key attestation helper app found",
        remediation="Install KeyAttestation or native-root-detector APK from analysis/ben-fix/ for manual validation.",
    )


def _check_gsf_droidguard(runner: CommandRunner) -> VerifyCheck:
    try:
        r = adb_shell(runner, "dumpsys dropbox --latest 2>/dev/null | grep -c 'google.services' || echo 0", check=False, best_effort=True)
        count_str = (r.stdout or "").strip()
        count = 0
        if count_str and count_str != "0":
            try:
                count = int(count_str)
            except ValueError:
                count = 1 if count_str else 0
    except Exception:
        count = -1

    if count > 0:
        return VerifyCheck(
            name="gsf_droidguard",
            status="PASS",
            message=f"DroidGuard interaction detected ({count} recent event(s))",
        )
    return VerifyCheck(
        name="gsf_droidguard",
        status="WARN",
        message="No recent DroidGuard/Google Services activity detected",
        remediation="This is normal if device has not contacted Google yet. "
        "Open Play Store and trigger a manual certification check.",
    )


def run_attestation_verify(
    runner: CommandRunner,
    mode: str,
    expected_modules: Optional[list[str]] = None,
) -> VerifyReport:
    report = VerifyReport(mode=mode, timestamp=_now_utc())

    if expected_modules is None:
        expected_modules = BASELINE_EXPECTED_MODULES if mode == "baseline" else BEN_FIX_EXPECTED_MODULES

    for mod in expected_modules:
        presence = _check_module_presence(runner, mod)
        report.checks.append(presence)
        _save_raw_log(report, f"module_{mod}", presence.message)

        persistence = _check_boot_persistence(runner, mod)
        report.checks.append(persistence)
        _save_raw_log(report, f"boot_{mod}", persistence.message)

    certification = _check_play_store_certification(runner)
    report.checks.append(certification)
    _save_raw_log(report, "play_store_cert", certification.message)

    attestation = _check_key_attestation_helper(runner)
    report.checks.append(attestation)
    _save_raw_log(report, "key_attestation", attestation.message)

    detector = _check_native_detector(runner)
    report.checks.append(detector)
    _save_raw_log(report, "native_detector", detector.message)

    gsf = _check_gsf_droidguard(runner)
    report.checks.append(gsf)
    _save_raw_log(report, "gsf_droidguard", gsf.message)

    hard_fails = any(c.status in ("FAIL", "HARD_FAIL") for c in report.checks)
    soft_fails = any(c.status in ("SOFT_FAIL", "WARN") for c in report.checks)

    if hard_fails:
        report.verdict = "HARD_FAIL"
    elif soft_fails:
        report.verdict = "SOFT_FAIL"
    else:
        report.verdict = "PASS"

    log_path = _save_report(report)
    report.print_report()
    print(f"  Raw logs saved to: {log_path}")
    print()

    if report.verdict == "HARD_FAIL":
        print("  \033[91mHard failure: some checks failed. Review remediation hints and retry.\033[0m")
        print("  Run `q25ctl attestation assist --mode ben-fix` for guided help.")
    elif report.verdict == "SOFT_FAIL":
        print("  \033[93mSoft failure: some checks inconclusive. Manual verification needed.\033[0m")
        print("  Open Play Store > Settings > About > Play Integrity to confirm.")
    else:
        print("  \033[92mAll checks passed. Attestation is operational.\033[0m")

    return report
