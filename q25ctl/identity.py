from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from q25ctl.adb import adb, adb_shell, getprop
from q25ctl.runner import CommandRunner
from q25ctl.state import ProvisionState, DEFAULT_STATE_DIR
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SAFETY_GATE_REFUSED,
    EXIT_SUCCESS,
    EXIT_INTERNAL_ERROR,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_FAILED,
)

# ── Detect command list ───────────────────────────────────────────
DETECT_COMMANDS: list[tuple[str, str]] = [
    ("getprop-full", "getprop"),
    ("pm-list-features", "pm list features"),
    ("settings-secure-android-id", "settings get secure android_id"),
    ("ro-build-fingerprint", "getprop ro.build.fingerprint"),
    ("ro-build-characteristics", "getprop ro.build.characteristics"),
    ("ro-build-version-sdk", "getprop ro.build.version.sdk"),
    ("ro-vendor-build-version-sdk", "getprop ro.vendor.build.version.sdk"),
    ("ro-build-version-security-patch", "getprop ro.build.version.security_patch"),
    ("ro-product-manufacturer", "getprop ro.product.manufacturer"),
    ("ro-product-brand", "getprop ro.product.brand"),
    ("ro-product-model", "getprop ro.product.model"),
    ("ro-product-name", "getprop ro.product.name"),
    ("ro-product-device", "getprop ro.product.device"),
]

IDENTITY_DEVICE_DIR = "/data/local/tmp/q25_identity"
PROFILES = ["minimal_phone", "moto_g72", "pixel7_panther_fallback"]
ESCALATION_ORDER = ["minimal_phone", "moto_g72", "pixel7_panther_fallback"]


def _ensure_device_dir(runner) -> str:
    """Ensure the identity artifact directory exists on device. Returns the path."""
    adb_shell(runner, f"mkdir -p {IDENTITY_DEVICE_DIR}", check=False, best_effort=True)
    return IDENTITY_DEVICE_DIR


def cmd_identity_detect(runner, state: ProvisionState) -> int:
    """Phase 1: Collect baseline identity artifacts before any changes."""
    print("Identity detect: collecting baseline artifacts ...")
    _ensure_device_dir(runner)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    # Local mirror for host-side access
    local_dir = DEFAULT_STATE_DIR / "backups" / f"identity-detect-{ts}"
    local_dir.mkdir(parents=True, exist_ok=True)

    # Device-side output directory
    device_dir = f"{IDENTITY_DEVICE_DIR}/detect-{ts}"
    adb_shell(runner, f"mkdir -p {device_dir}", check=False, best_effort=True)

    manifest: dict[str, bool] = {}
    all_ok = True

    for name, shell_cmd in DETECT_COMMANDS:
        out_file = local_dir / f"{name}.txt"
        dev_file = f"{device_dir}/{name}.txt"
        try:
            result = adb_shell(runner, shell_cmd, check=True, best_effort=True)
            content = result.stdout
            if result.returncode != 0:
                content = f"[exit {result.returncode}]\n{result.stderr}\n{content}"
            out_file.write_text(content, encoding="utf-8")
            # Also write to device (for report generation)
            adb_shell(
                runner,
                f"cat > {dev_file} << 'EOF'\n{content}\nEOF",
                check=False, best_effort=True,
            )
            manifest[name] = result.returncode == 0
            if result.returncode != 0:
                all_ok = False
            tag = "OK" if result.returncode == 0 else "FAIL"
            print(f"  [{tag}] {name}")
        except Exception as exc:
            out_file.write_text(str(exc), encoding="utf-8")
            manifest[name] = False
            all_ok = False
            print(f"  [ERR] {name}: {exc}")

    # Write summary JSON to device
    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "detect_dir": device_dir,
        "manifest": manifest,
        "all_ok": all_ok,
    }
    summary_json = json.dumps(summary, indent=2, ensure_ascii=False)
    summary_dev = f"{device_dir}/baseline.summary.json"
    adb_shell(
        runner,
        f"cat > {summary_dev} << 'SUMEOF'\n{summary_json}\nSUMEOF",
        check=False, best_effort=True,
    )

    # Write manifest locally
    (local_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    ok_count = sum(1 for v in manifest.values() if v)
    print(f"\nBaseline saved to {local_dir} (device: {device_dir})")
    print(f"Successful: {ok_count}/{len(manifest)}")

    # Update state
    state.data.setdefault("identity", {})
    state.data["identity"]["last_detect_ts"] = datetime.now(timezone.utc).isoformat()
    state.data["identity"]["last_detect_dir"] = device_dir
    state.set_stage(
        "identity_detect",
        STAGE_STATUS_COMPLETE if all_ok else STAGE_STATUS_FAILED,
        note=f"Baseline captured: {ok_count}/{len(manifest)} commands succeeded",
    )
    state.save()

    return EXIT_SUCCESS if all_ok else EXIT_OPERATIONAL_FAILURE


# Path to the KSU module source files in the repo
_MODULE_SRC = Path(__file__).resolve().parent.parent / "modules" / "q25_phone_identity"

# Device-side KSU module directory
_KSU_MODULES_DIR = "/data/adb/modules"
_MODULE_DST = f"{_KSU_MODULES_DIR}/q25_phone_identity"


def cmd_identity_apply(runner, state: ProvisionState, profile: str = "minimal_phone",
                       full_fingerprint: bool = False) -> int:
    """Phase 2: Apply an identity profile via KSU module deployment."""
    if profile not in PROFILES:
        print(f"Unknown profile: {profile}. Choices: {', '.join(PROFILES)}")
        return EXIT_OPERATIONAL_FAILURE

    # Validate full-fingerprint constraint
    if full_fingerprint and profile != "moto_g72":
        print("Warning: --full-fingerprint only supported for moto_g72 profile. Ignoring.")
        full_fingerprint = False

    print(f"Applying identity profile: {profile}")
    if full_fingerprint:
        print("  Full fingerprint mode: ENABLED")

    # ── Preflight checks ─────────────────────────────────────────
    if not getattr(runner, 'dry_run', False):
        root_check = adb_shell(runner, "su -c id", check=False, best_effort=True)
        if "uid=0" not in (root_check.stdout or ""):
            print("ERROR: Root access required. Verify KernelSU is active and granting root to shell.")
            return EXIT_OPERATIONAL_FAILURE

    # Check KSU modules directory exists
    adb_shell(runner, f"mkdir -p {_MODULE_DST}", root=True)

    # ── Push module files ────────────────────────────────────────
    # List of files to push: (local_relative_path, dest_path)
    files_to_push = [
        ("module.prop", f"{_MODULE_DST}/module.prop"),
        ("system.prop", f"{_MODULE_DST}/system.prop"),
        ("service.sh", f"{_MODULE_DST}/service.sh"),
        ("post-fs-data.sh", f"{_MODULE_DST}/post-fs-data.sh"),
        ("config/profile.conf", f"{_MODULE_DST}/config/profile.conf"),
    ]

    # Create subdirectories on device
    adb_shell(runner, f"mkdir -p {_MODULE_DST}/config", root=True)
    adb_shell(runner, f"mkdir -p {_MODULE_DST}/system/etc/permissions", root=True)

    # Push permission XML
    perm_src = _MODULE_SRC / "system" / "etc" / "permissions" / "q25_handset_override.xml"
    perm_dst = f"{_MODULE_DST}/system/etc/permissions/q25_handset_override.xml"
    adb(runner, ["push", str(perm_src), perm_dst])

    # Push each file from the list
    for rel_path, dst_path in files_to_push:
        src = _MODULE_SRC / rel_path
        if not src.exists():
            print(f"  WARN: Missing source file: {src}")
            continue
        print(f"  Pushing: {rel_path} -> {dst_path}")
        adb(runner, ["push", str(src), dst_path])

    # ── Update profile.conf with requested profile ───────────────
    fp_flag = "true" if full_fingerprint else "false"
    conf_content = f"active_profile={profile}\nfull_fingerprint={fp_flag}\n"
    _write_device_file(runner, f"{_MODULE_DST}/config/profile.conf", conf_content)

    # ── Write state.json to module config ────────────────────────
    now_utc = datetime.now(timezone.utc).isoformat()
    module_state = {
        "current_profile": profile,
        "previous_profile": state.data.get("identity", {}).get("current_profile"),
        "apply_time_utc": now_utc,
        "verify_status": "pending",
        "gates": {
            "phone_characteristics": False,
            "tablet_feature_removed": False,
            "telephony_features_present": False,
        },
        "google_state_reset": {
            "android_id_deleted": False,
            "clears": {},
        },
        "limitations": [
            "OTA metadata fingerprint surface may differ from runtime identity",
        ],
        "escalation_reason": "",
    }
    _write_device_file(
        runner,
        f"{_MODULE_DST}/config/state.json",
        json.dumps(module_state, indent=2, ensure_ascii=False),
    )

    # ── Make scripts executable ──────────────────────────────────
    adb_shell(runner, f"chmod 755 {_MODULE_DST}/post-fs-data.sh", root=True)
    adb_shell(runner, f"chmod 755 {_MODULE_DST}/service.sh", root=True)
    adb_shell(runner, f"chmod 644 {_MODULE_DST}/module.prop", root=True)
    adb_shell(runner, f"chmod 644 {_MODULE_DST}/system.prop", root=True)

    # ── Set SELinux context for module files ─────────────────────
    adb_shell(runner, f"chcon -R u:object_r:system_file:s0 {_MODULE_DST}", root=True,
              check=False, best_effort=True)

    # ── Update q25ctl state ──────────────────────────────────────
    state.data.setdefault("identity", {})
    state.data["identity"]["current_profile"] = profile
    state.data["identity"]["apply_time_utc"] = now_utc
    state.data["identity"]["full_fingerprint"] = full_fingerprint
    state.set_stage(
        "identity_apply",
        STAGE_STATUS_COMPLETE,
        note=f"Profile {profile} applied (full_fingerprint={full_fingerprint}). Reboot required.",
    )
    state.save()

    print(f"\nProfile '{profile}' applied successfully.")
    print("IMPORTANT: Reboot device for module to take effect.")
    print("  adb reboot")
    print("After reboot, run: q25ctl identity verify")

    return EXIT_SUCCESS


def _write_device_file(runner, dst_path: str, content: str) -> None:
    """Write a string to a file on the device using a heredoc-style adb shell."""
    escaped = content.replace("\\", "\\\\").replace("$", "\\$").replace("`", "\\`")
    adb_shell(runner, f"cat > {dst_path} << 'EOFMARKER'\n{escaped}\nEOFMARKER", root=True,
              check=False, best_effort=True)


def cmd_identity_reset_google_state(runner, state: ProvisionState) -> int:
    """Phase 3: Clear Google registration state for clean test validity."""
    print("Identity reset-google-state: clearing Google registration artifacts ...")
    print("WARNING: This will clear app data for Google services. Sign-in will be required.")
    print()

    _ensure_device_dir(runner)
    log_path = f"{IDENTITY_DEVICE_DIR}/reset-google-state.log"
    results: dict[str, int] = {}

    # ── Step 1: Delete secure android_id ─────────────────────────
    print("[1/6] Deleting secure android_id ...")
    adb_shell(runner, "settings delete secure android_id", root=True,
              check=False, best_effort=True)

    if getattr(runner, 'dry_run', False):
        android_id_delete_ok = True
    else:
        check = adb_shell(runner, "settings get secure android_id",
                          check=False, best_effort=True)
        aid = (check.stdout or "").strip()
        android_id_delete_ok = aid in ("", "null", None)
    results["android_id_deleted"] = 0 if android_id_delete_ok else 1

    # ── Step 2–6: Clear app data for Google packages ──────────────
    apps_to_clear = [
        ("com.google.android.gms",          "[2/6] Google Play Services"),
        ("com.google.android.gsf",          "[3/6] Google Services Framework"),
        ("com.google.android.apps.messaging","[4/6] Google Messages"),
        ("com.google.android.carrier",      "[5/6] Carrier Services"),
        ("com.android.vending",             "[6/6] Play Store"),
    ]

    for package, label in apps_to_clear:
        print(f"{label}: clearing {package} ...")
        result = adb_shell(
            runner,
            f"pm clear {package}",
            root=True, check=False, best_effort=True,
        )
        exit_code = result.returncode
        results[package] = exit_code
        tag = "OK" if exit_code == 0 else f"FAIL({exit_code})"
        print(f"  [{tag}] {package}")

    # ── Write step-by-step log to device ──────────────────────────
    log_lines = [
        f"# Google state reset — {datetime.now(timezone.utc).isoformat()}",
        "",
    ]
    for key, val in results.items():
        log_lines.append(f"{key}={val}")
    log_content = "\n".join(log_lines)
    _write_device_file(runner, log_path, log_content)

    # ── Update state ─────────────────────────────────────────────
    state.data.setdefault("identity", {})
    state.data["identity"]["google_state_reset"] = {
        "android_id_deleted": results.get("android_id_deleted", -1),
        "clears": {k: v for k, v in results.items() if k != "android_id_deleted"},
        "reset_time_utc": datetime.now(timezone.utc).isoformat(),
    }
    reset_ok = all(v == 0 for v in results.values())
    print(f"\nReset complete. All successful: {reset_ok}")

    if reset_ok:
        print("IMPORTANT: Reboot device now before signing in to Google.")
        print("  adb reboot")
    else:
        print("Some clears failed — review the log above. A reboot is still recommended.")

    state.save()
    return EXIT_SUCCESS if reset_ok else EXIT_OPERATIONAL_FAILURE


def cmd_identity_verify(runner, state: ProvisionState) -> int:
    """Phase 4: Verify applied identity profile gates after reboot."""
    print("Identity verify: checking profile gates ...")
    _ensure_device_dir(runner)

    gates: dict[str, bool] = {}
    all_passed = True

    # ── Gate A: phone characteristic ─────────────────────────────
    chars = getprop(runner, "ro.build.characteristics")
    gates["phone_characteristics"] = (chars or "").strip() == "phone"
    tag_a = "PASS" if gates["phone_characteristics"] else "FAIL"
    print(f"  [{tag_a}] ro.build.characteristics = {chars!r} (expected 'phone')")
    if not gates["phone_characteristics"]:
        all_passed = False

    # ── Gate B: tablet feature removed ───────────────────────────
    features_result = adb_shell(runner, "pm list features", check=False, best_effort=True)
    features_text = (features_result.stdout or "").lower()
    gates["tablet_feature_removed"] = "android.hardware.type.tablet" not in features_text
    tag_b = "PASS" if gates["tablet_feature_removed"] else "FAIL"
    print(f"  [{tag_b}] android.hardware.type.tablet present: {not gates['tablet_feature_removed']}")
    if not gates["tablet_feature_removed"]:
        all_passed = False

    # ── Gate C: telephony features present ───────────────────────
    telephony_features = [
        "android.hardware.telephony",
        "android.hardware.telephony.gsm",
        "android.hardware.telephony.data",
        "android.hardware.telephony.messaging",
        "android.hardware.telephony.calling",
    ]
    missing_telephony = [f for f in telephony_features if f not in features_text]
    gates["telephony_features_present"] = len(missing_telephony) == 0
    tag_c = "PASS" if gates["telephony_features_present"] else "FAIL"
    if missing_telephony:
        print(f"  [{tag_c}] Missing telephony features: {missing_telephony}")
    else:
        print(f"  [{tag_c}] All telephony features present")
    if not gates["telephony_features_present"]:
        all_passed = False

    # ── Summary ──────────────────────────────────────────────────
    passed = sum(1 for v in gates.values() if v)
    total = len(gates)
    print(f"\nVerification: {passed}/{total} gates passed")

    # ── Update state ─────────────────────────────────────────────
    state.data.setdefault("identity", {})
    state.data["identity"]["gates"] = gates
    state.data["identity"]["verify_status"] = "pass" if all_passed else "fail"
    state.set_stage(
        "identity_verify",
        STAGE_STATUS_COMPLETE if all_passed else STAGE_STATUS_FAILED,
        note=f"{passed}/{total} gates passed",
    )
    state.save()

    if all_passed:
        print("All gates passed. Identity profile is active.")
        return EXIT_SUCCESS
    else:
        print("Some gates failed. Review output. Consider escalation if uncorrectable.")
        return EXIT_OPERATIONAL_FAILURE


def cmd_identity_report(runner, state: ProvisionState) -> int:
    """Generate identity report in markdown and JSON format."""
    print("Identity report: generating ...")
    _ensure_device_dir(runner)

    identity_data = state.data.get("identity", {})
    current_profile = identity_data.get("current_profile", "unknown")
    previous_profile = identity_data.get("previous_profile", "none")
    apply_time = identity_data.get("apply_time_utc", "unknown")
    verify_status = identity_data.get("verify_status", "unknown")
    gates = identity_data.get("gates", {})
    google_reset = identity_data.get("google_state_reset", {})
    escalation_reason = identity_data.get("escalation_reason", "none")

    # ── Collect current device props for the report ──────────────
    device_props = {
        "ro.build.characteristics": getprop(runner, "ro.build.characteristics") or "unknown",
        "ro.product.manufacturer": getprop(runner, "ro.product.manufacturer") or "unknown",
        "ro.product.model": getprop(runner, "ro.product.model") or "unknown",
        "ro.product.brand": getprop(runner, "ro.product.brand") or "unknown",
        "ro.build.fingerprint": getprop(runner, "ro.build.fingerprint") or "unknown",
        "ro.build.version.security_patch": getprop(runner, "ro.build.version.security_patch") or "unknown",
        "ro.build.version.sdk": getprop(runner, "ro.build.version.sdk") or "unknown",
        "ro.vendor.build.version.sdk": getprop(runner, "ro.vendor.build.version.sdk") or "unknown",
    }

    # ── Markdown report ──────────────────────────────────────────
    md_lines = [
        "# Q25 Identity Report",
        "",
        f"**Generated**: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Profile",
        f"- **Applied**: `{current_profile}`",
        f"- **Previous**: `{previous_profile}`",
        f"- **Applied at**: {apply_time}",
        f"- **Verification**: {verify_status}",
        f"- **Escalation reason**: {escalation_reason}",
        "",
        "## Verification Gates",
    ]
    for gate_name in ["phone_characteristics", "tablet_feature_removed", "telephony_features_present"]:
        value = gates.get(gate_name, False)
        status = "PASS" if value else "FAIL"
        md_lines.append(f"- [{status}] {gate_name}")

    md_lines += [
        "",
        "## Current Device Identity",
    ]
    for key, val in device_props.items():
        md_lines.append(f"- `{key}`: `{val}`")

    md_lines += [
        "",
        "## Google State Reset",
        f"- `android_id_deleted`: {google_reset.get('android_id_deleted', 'N/A')}",
    ]
    clears = google_reset.get("clears", {})
    if clears:
        for pkg, code in clears.items():
            md_lines.append(f"- `{pkg}`: exit code {code}")

    md_lines += [
        "",
        "## Known Limitations",
        "- OTA metadata fingerprint surface cannot be directly changed by runtime systemless props; runtime identity and OTA package metadata may differ.",
        "- Vendor/system SDK split (31 vs 34) is not corrected by this module and may introduce additional integrity risk.",
        "",
    ]

    md_content = "\n".join(md_lines)

    # ── JSON report ──────────────────────────────────────────────
    json_report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "profile": {
            "current": current_profile,
            "previous": previous_profile,
            "applied_at": apply_time,
            "verify_status": verify_status,
            "escalation_reason": escalation_reason,
        },
        "gates": gates,
        "device_identity": device_props,
        "google_state_reset": google_reset,
        "limitations": [
            "OTA metadata fingerprint surface may differ from runtime identity",
            "Vendor/system SDK split (31 vs 34) is not corrected by this module",
        ],
    }

    # ── Write to device ──────────────────────────────────────────
    _write_device_file(runner, f"{IDENTITY_DEVICE_DIR}/report.md", md_content)
    _write_device_file(
        runner,
        f"{IDENTITY_DEVICE_DIR}/report.json",
        json.dumps(json_report, indent=2, ensure_ascii=False),
    )

    # ── Also write locally for convenience ───────────────────────
    local_dir = DEFAULT_STATE_DIR / "reports"
    local_dir.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    (local_dir / f"identity-report-{ts_tag}.md").write_text(md_content, encoding="utf-8")
    (local_dir / f"identity-report-{ts_tag}.json").write_text(
        json.dumps(json_report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Report written to {IDENTITY_DEVICE_DIR}/report.md and report.json")
    print(f"Local copy: {local_dir}/identity-report-{ts_tag}.md")
    print()
    print(md_content)

    return EXIT_SUCCESS


def cmd_identity_rollback(runner, state: ProvisionState, confirm: str = "") -> int:
    """Rollback to the previous identity profile."""
    if confirm != "ROLLBACK":
        print("Refusing rollback. Re-run with --confirm ROLLBACK to proceed.")
        return EXIT_SAFETY_GATE_REFUSED

    identity_data = state.data.get("identity", {})
    previous = identity_data.get("previous_profile")
    if not previous:
        print("No previous profile to rollback to.")
        return EXIT_OPERATIONAL_FAILURE

    print(f"Rolling back from '{identity_data.get('current_profile')}' to '{previous}' ...")

    # Update module config
    conf_content = f"active_profile={previous}\nfull_fingerprint=false\n"
    _write_device_file(runner, f"{_MODULE_DST}/config/profile.conf", conf_content)

    # Update state
    identity_data["previous_profile"] = identity_data.get("current_profile")
    identity_data["current_profile"] = previous
    identity_data["apply_time_utc"] = datetime.now(timezone.utc).isoformat()
    identity_data["verify_status"] = "pending"
    identity_data["gates"] = {}
    identity_data["escalation_reason"] = "manual rollback"
    state.set_stage(
        "identity_apply",
        STAGE_STATUS_COMPLETE,
        note=f"Rolled back to {previous}. Reboot required.",
    )
    state.save()

    print(f"Rolled back to '{previous}'. Reboot device for changes to take effect.")
    return EXIT_SUCCESS


def cmd_identity_escalate(runner, state: ProvisionState, reason: str = "") -> int:
    """Escalate to the next profile tier based on the escalation policy."""
    identity_data = state.data.get("identity", {})
    current = identity_data.get("current_profile", "minimal_phone")

    # Determine next profile
    try:
        current_idx = ESCALATION_ORDER.index(current)
        if current_idx >= len(ESCALATION_ORDER) - 1:
            print(f"Already at highest escalation tier: '{current}'. No further escalation available.")
            return EXIT_OPERATIONAL_FAILURE
        next_profile = ESCALATION_ORDER[current_idx + 1]
    except ValueError:
        print(f"Current profile '{current}' not in escalation order. Defaulting to minimal_phone -> moto_g72.")
        current = "minimal_phone"
        next_profile = "moto_g72"

    # Validation gates
    verification_status = identity_data.get("verify_status")
    if verification_status == "fail":
        print(f"Verification gates failed on '{current}'. Escalating to '{next_profile}'.")
    elif not reason:
        print(f"No escalation reason provided. Use --reason to explain why escalation is needed.")
        print(f"Example: --reason 'RCS registration failed after clean state and 24h wait'")
        return EXIT_OPERATIONAL_FAILURE

    print(f"Escalating: {current} -> {next_profile}")
    if reason:
        print(f"  Reason: {reason}")

    # Special constraint: pixel7_panther_fallback requires explicit reason
    if next_profile == "pixel7_panther_fallback" and not reason:
        print("ERROR: pixel7_panther_fallback escalation requires --reason.")
        print("This profile should only be used as a last resort with documented justification.")
        return EXIT_SAFETY_GATE_REFUSED

    # Update module config
    conf_content = f"active_profile={next_profile}\nfull_fingerprint=false\n"
    _write_device_file(runner, f"{_MODULE_DST}/config/profile.conf", conf_content)

    # Update state
    identity_data["previous_profile"] = current
    identity_data["current_profile"] = next_profile
    identity_data["apply_time_utc"] = datetime.now(timezone.utc).isoformat()
    identity_data["verify_status"] = "pending"
    identity_data["gates"] = {}
    identity_data["escalation_reason"] = reason
    state.set_stage(
        "identity_apply",
        STAGE_STATUS_COMPLETE,
        note=f"Escalated from {current} to {next_profile}. Reboot required.",
    )
    state.save()

    print(f"Escalated to '{next_profile}'. Reboot device for changes to take effect.")
    print(f"After reboot, run: q25ctl identity verify")
    return EXIT_SUCCESS
