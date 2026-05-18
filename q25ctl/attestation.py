from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from q25ctl.attestation_artifacts import BEN_FIX_DIR, build_manifest, iter_artifact_paths
from q25ctl.attestation_assist import run_attestation_assist
from q25ctl.attestation_preflight import run_attestation_preflight
from q25ctl.attestation_verify import run_attestation_verify
from q25ctl.attestation_state import (
    DeploymentRecord,
    generate_deployment_id,
    get_installed_hashes,
    load_deployments,
    now_utc,
    save_deployment,
)
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SAFETY_GATE_REFUSED,
    EXIT_SUCCESS,
    EXIT_USAGE_ERROR,
)


@dataclass
class CoherenceCheck:
    name: str
    passed: bool
    actual: str
    expected: str
    message: str = ""

    @property
    def status(self) -> str:
        return "PASS" if self.passed else "FAIL"


MT6789_BOARD_PREFIXES = ("mt6789", "mt67", "mtk6789")

COHERENCE_RULES: list[tuple[str, str, str]] = [
    ("characteristics", "ro.build.characteristics", "phone"),
    ("product_first_api_level", "ro.product.first_api_level", "31"),
    ("board_first_api_level", "ro.board.first_api_level", "31"),
    ("runtime_sdk", "ro.build.version.sdk", "34"),
]

BEN_FIX_ORDER: list[str] = [
    "busybox_ndk",
    "zygisknext",
    "pif",
    "tricky_store",
    "tricky_addon",
]

BASELINE_ORDER: list[str] = [
    "zygisknext",
    "pif",
    "tricky_store",
    "tricky_addon",
]


def _get_order(mode: str) -> list[str]:
    if mode == "baseline":
        return list(BASELINE_ORDER)
    return list(BEN_FIX_ORDER)


def cmd_attestation_deploy(
    runner,
    mode: str,
    keybox_path: Optional[str] = None,
    enable_playcurlnext: bool = False,
) -> int:
    if mode not in ("baseline", "ben-fix"):
        print(f"Invalid mode '{mode}'. Must be 'baseline' or 'ben-fix'.")
        return EXIT_USAGE_ERROR
    if mode == "baseline" and not keybox_path:
        print("Error: --keybox is required for baseline mode.")
        return EXIT_USAGE_ERROR

    preflight = run_attestation_preflight(runner, mode=mode)
    if not preflight.passed:
        print("Preflight checks failed. Aborting deploy.")
        preflight.print()
        return EXIT_OPERATIONAL_FAILURE

    manifest = build_manifest(BEN_FIX_DIR)

    if not manifest.all_required_valid:
        print("Required artifacts missing or invalid:")
        for entry in manifest.required:
            if not entry.found:
                print(f"  MISSING  {entry.filename}")
            elif not entry.is_valid:
                print(f"  INVALID  {entry.filename}")
        return EXIT_OPERATIONAL_FAILURE

    order = _get_order(mode)
    if enable_playcurlnext:
        order = order + ["playcurlnext"]

    artifact_map = {e.key: e for e in manifest.required + manifest.optional}

    installed_hashes = get_installed_hashes()
    to_install: list[str] = []
    skipped: list[str] = []
    artifacts: list[tuple[str, str]] = []

    for key in order:
        entry = artifact_map.get(key)
        if not entry or not entry.found:
            print(f"Skipping {key}: artifact not found locally")
            skipped.append(key)
            continue

        prev_hash = installed_hashes.get(key)
        if prev_hash and prev_hash == entry.sha256:
            print(f"SKIP  {key} — already installed with matching checksum")
            skipped.append(key)
            continue

        to_install.append(key)
        artifacts.append((key, str(entry.path)))

    if not to_install:
        print("All artifacts already installed with matching checksums. Nothing to do.")
        record = DeploymentRecord(
            deployment_id=generate_deployment_id(),
            timestamp=now_utc(),
            mode=mode,
            artifact_keys=list(order),
            artifact_hashes={e.key: e.sha256 or "" for e in manifest.required + manifest.optional if e.sha256},
            installed=[],
            skipped=list(order),
            status="success",
            keybox_path=keybox_path,
            playcurlnext_enabled=enable_playcurlnext,
        )
        save_deployment(record)
        print(f"Deployment record saved: {record.deployment_id}")
        return EXIT_SUCCESS

    print(f"\nDeploying {len(to_install)} artifact(s) for mode '{mode}':")
    for key, path in artifacts:
        print(f"  INSTALL  {key}  ({path})")

    for key, path in artifacts:
        ok = _install_module_zip(runner, key, path)
        if not ok:
            print(f"FAILED  {key}")
            record = DeploymentRecord(
                deployment_id=generate_deployment_id(),
                timestamp=now_utc(),
                mode=mode,
                artifact_keys=list(order),
                artifact_hashes={e.key: e.sha256 or "" for e in manifest.required + manifest.optional if e.sha256},
                installed=to_install[:to_install.index(key)],
                skipped=skipped,
                status="failed",
                keybox_path=keybox_path,
                playcurlnext_enabled=enable_playcurlnext,
            )
            save_deployment(record)
            return EXIT_OPERATIONAL_FAILURE
        print(f"  OK      {key}")

    record = DeploymentRecord(
        deployment_id=generate_deployment_id(),
        timestamp=now_utc(),
        mode=mode,
        artifact_keys=list(order),
        artifact_hashes={e.key: e.sha256 or "" for e in manifest.required + manifest.optional if e.sha256},
        installed=to_install,
        skipped=skipped,
        status="success",
        keybox_path=keybox_path,
        playcurlnext_enabled=enable_playcurlnext,
    )
    save_deployment(record)
    print(f"\nDeployment complete. Record: {record.deployment_id}")
    return EXIT_SUCCESS


def _install_module_zip(runner, key: str, path: str) -> bool:
    try:
        from q25ctl.adb import adb_shell

        remote = f"/data/local/tmp/{key}.zip"
        runner.run(["adb", "push", path, remote], check=True, best_effort=False)
        r = adb_shell(
            runner,
            f"su -c 'magisk --install-module {remote}' || su -c 'ksud module install {remote}'",
            check=False,
            best_effort=True,
        )
        return r is not None and r.returncode == 0
    except Exception:
        return False


def cmd_attestation_assist(
    runner,
    mode: str,
    yes: bool = False,
) -> int:
    if mode not in ("baseline", "ben-fix"):
        print(f"Invalid mode '{mode}'. Must be 'baseline' or 'ben-fix'.")
        return EXIT_USAGE_ERROR

    rc = run_attestation_assist(runner, mode=mode, yes=yes)
    return EXIT_SUCCESS if rc == 0 else EXIT_OPERATIONAL_FAILURE


def check_baseline_coherence(runner) -> list[CoherenceCheck]:
    checks: list[CoherenceCheck] = []

    for name, prop, expected in COHERENCE_RULES:
        actual = _get_prop(runner, prop)
        passed = actual == expected
        checks.append(CoherenceCheck(
            name=name,
            passed=passed,
            actual=actual or "",
            expected=expected,
            message=f"{prop}={actual!r} (expected {expected!r})",
        ))

    board = _get_prop(runner, "ro.board.platform") or _get_prop(runner, "ro.product.board") or ""
    board_match = any(board.lower().startswith(p) for p in MT6789_BOARD_PREFIXES)
    checks.append(CoherenceCheck(
        name="board_platform",
        passed=board_match,
        actual=board,
        expected=f"prefix in {MT6789_BOARD_PREFIXES}",
        message=f"board/platform={board!r} (expected mt6789 family)",
    ))

    build_patch = _get_prop(runner, "ro.build.version.security_patch")
    vendor_patch = _get_prop(runner, "ro.vendor.build.version.security_patch")
    patch_coherent = (
        build_patch is not None
        and vendor_patch is not None
        and build_patch == vendor_patch
    )
    checks.append(CoherenceCheck(
        name="patch_coherence",
        passed=patch_coherent,
        actual=f"build={build_patch!r}, vendor={vendor_patch!r}",
        expected="build and vendor patches match",
        message="Security patch dates should be coherent across build/vendor props",
    ))

    return checks


def _get_prop(runner, name: str) -> Optional[str]:
    try:
        from q25ctl.adb import getprop
        return getprop(runner, name)
    except Exception:
        return None


def cmd_attestation_verify(
    runner,
    mode: str,
) -> int:
    if mode not in ("baseline", "ben-fix"):
        print(f"Invalid mode '{mode}'. Must be 'baseline' or 'ben-fix'.")
        return EXIT_USAGE_ERROR

    if mode == "baseline":
        print("Running baseline mode coherence checks ...")
        coherence = check_baseline_coherence(runner)
        for c in coherence:
            tag = "\033[92mPASS\033[0m" if c.passed else "\033[91mFAIL\033[0m"
            print(f"  [{tag}] {c.name}: {c.message}")
        all_passed = all(c.passed for c in coherence)
        if all_passed:
            print("\nAll coherence checks passed.")
            return EXIT_SUCCESS
        print("\nSome coherence checks failed. Review output and retry after corrections.")
        return EXIT_OPERATIONAL_FAILURE

    report = run_attestation_verify(runner, mode=mode)
    if report.verdict == "HARD_FAIL":
        return EXIT_OPERATIONAL_FAILURE
    return EXIT_SUCCESS


def cmd_attestation_rollback(
    runner,
    deployment_id: str,
) -> int:
    if not deployment_id:
        print("Error: --id is required for rollback.")
        return EXIT_USAGE_ERROR

    record = None
    for d in load_deployments():
        if d.deployment_id == deployment_id:
            record = d
            break

    if not record:
        print(f"Deployment record '{deployment_id}' not found.")
        return EXIT_OPERATIONAL_FAILURE

    print(f"\nRolling back deployment {record.deployment_id}")
    print(f"  Mode:     {record.mode}")
    print(f"  Date:     {record.timestamp}")
    print(f"  Status:   {record.status}")
    print(f"  Installed: {', '.join(record.installed) or '(none)'}")

    to_remove = list(reversed(record.installed))
    for key in to_remove:
        ok = _remove_module(runner, key)
        if not ok:
            print(f"  WARN  Could not remove {key} — may require manual cleanup")
        else:
            print(f"  OK    Removed {key}")

    print("\n[TODO] rollback — remaining cleanup logic not yet fully implemented.\n")
    return EXIT_SUCCESS


KSU_MANAGER_PACKAGES = ["me.weishu.kernelsu", "me.weishu.kernelsu.ksud"]


HARDEN_CONFIRM_TOKEN = "HARDEN"


def _check_ksu_manager_installed(runner) -> bool:
    try:
        from q25ctl.adb import adb_shell

        for pkg in KSU_MANAGER_PACKAGES:
            r = adb_shell(runner, f"pm path {pkg} 2>/dev/null || echo __not_found__", check=False, best_effort=True)
            if r and r.stdout and "__not_found__" not in r.stdout and "package:" in r.stdout:
                return True
    except Exception:
        pass
    return False


def _uninstall_ksu_manager(runner) -> bool:
    try:
        from q25ctl.adb import adb_shell

        for pkg in KSU_MANAGER_PACKAGES:
            r = adb_shell(runner, f"pm uninstall {pkg} 2>/dev/null || echo __fail__", check=False, best_effort=True)
            if r and r.stdout and "__fail__" not in r.stdout and "Success" in r.stdout:
                return True
    except Exception:
        pass
    return False


def cmd_attestation_harden(
    runner,
    uninstall_ksu_manager: bool = False,
    confirm: str = "",
) -> int:
    if not uninstall_ksu_manager:
        print("No hardening action requested. Use --uninstall-ksu-manager.")
        return EXIT_USAGE_ERROR

    if confirm != HARDEN_CONFIRM_TOKEN:
        print(f"Refusing hardening. Re-run with --confirm {HARDEN_CONFIRM_TOKEN} to proceed.")
        return EXIT_SAFETY_GATE_REFUSED

    print("=== Attestation Hardening ===")
    print()

    before_checks: list[str] = []

    ksu_installed = _check_ksu_manager_installed(runner)
    if ksu_installed:
        print("  [INFO] KSU manager app detected on device")
        before_checks.append("ksu_manager: present")
    else:
        print("  [INFO] KSU manager app not detected")
        before_checks.append("ksu_manager: absent")

    print()
    if uninstall_ksu_manager and ksu_installed:
        print("  Uninstalling KSU manager app ...")
        ok = _uninstall_ksu_manager(runner)
        if ok:
            print("  \033[92mOK\033[0m  KSU manager uninstalled.")
        else:
            print("  \033[93mWARN\033[0m  KSU manager uninstall may have failed — review manually.")

    print()
    print("  Running post-hardening verify ...")
    print()

    report = run_attestation_verify(runner, mode="ben-fix")

    print("=== Hardening Summary ===")
    print(f"  Before: {', '.join(before_checks)}")
    print(f"  After:  verdict={report.verdict}  ({len(report.failures)} failures, {len(report.warns)} warnings)")
    print()

    if report.verdict == "HARD_FAIL":
        print("  \033[91mHardening complete but verify reports hard failures. Review output.\033[0m")
        return EXIT_OPERATIONAL_FAILURE
    print("  \033[92mHardening complete. System in hardened state.\033[0m")
    return EXIT_SUCCESS


def _remove_module(runner, key: str) -> bool:
    try:
        from q25ctl.adb import adb_shell

        module_dir_map = {
            "busybox_ndk": "busybox-ndk",
            "zygisknext": "zygisknext",
            "pif": "pif",
            "tricky_store": "tricky_store",
            "tricky_addon": "tricky_addon",
            "playcurlnext": "playcurlnext",
        }
        dirname = module_dir_map.get(key, key)
        r = adb_shell(
            runner,
            f"su -c 'rm -rf /data/adb/modules/{dirname}'",
            check=False,
            best_effort=True,
        )
        return r is not None and r.returncode == 0
    except Exception:
        return False
