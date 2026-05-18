import argparse
import sys
from pathlib import Path
from typing import Optional

from q25ctl.runner import CommandRunner, CommandExecutionError
from q25ctl.state import ProvisionState, DEFAULT_STATE_DIR
from q25ctl.doctor import run_doctor
from q25ctl.baseline import capture_baseline
from q25ctl.adb import wait_for_authorized_device
from q25ctl.placeholders import placeholder_cmd
from q25ctl.ota import cmd_ota_prepare, cmd_ota_verify
from q25ctl.factory_reset import cmd_factory_reset
from q25ctl.bootloader import cmd_bootloader_unlock
from q25ctl.root import cmd_root_prepare, cmd_root_flash, cmd_root_verify
from q25ctl.keyboard import cmd_keyboard_firmware
from q25ctl.imei import cmd_imei_check, cmd_imei_remediate
from q25ctl.rcs import cmd_rcs_provision, cmd_rcs_verify
from q25ctl.google import cmd_google_verify
from q25ctl.daily_driver import cmd_daily_driver_apply
from q25ctl.android_auto import cmd_android_auto_verify
from q25ctl.identity import (
    cmd_identity_detect,
    cmd_identity_apply,
    cmd_identity_reset_google_state,
    cmd_identity_verify,
    cmd_identity_report,
    cmd_identity_rollback,
    cmd_identity_escalate,
)
from q25ctl.support_bundle import cmd_support_bundle_collect
from q25ctl.integrity import cmd_integrity_audit
from q25ctl.attestation import (
    cmd_attestation_deploy,
    cmd_attestation_assist,
    cmd_attestation_verify,
    cmd_attestation_rollback,
    cmd_attestation_harden,
)
from q25ctl.artifacts import cmd_artifacts_fetch, cmd_artifacts_inventory
from q25ctl.resume import cmd_resume
from q25ctl.guided import cmd_guided
from q25ctl.types import (
    EXIT_SUCCESS,
    EXIT_OPERATIONAL_FAILURE,
    EXIT_USAGE_ERROR,
    EXIT_INTERNAL_ERROR,
)
from q25ctl.logging_utils import setup_logging, jsonl_logger


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="q25ctl",
        description="Q25/Q20 first-boot provisioning toolkit",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print intended commands without executing",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print executed commands and output",
    )
    parser.add_argument(
        "--state-path",
        type=Path,
        default=DEFAULT_STATE_DIR / "state.json",
        help="Path to state file (default: .q25ctl/state.json)",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Run host and device health checks")

    wait_parser = sub.add_parser("wait-for-adb", help="Wait until an authorized ADB device is detected")
    wait_parser.add_argument("--timeout", type=int, default=180, help="Timeout in seconds (default: 180)")

    baseline_parser = sub.add_parser("baseline", help="Baseline capture commands")
    baseline_sub = baseline_parser.add_subparsers(dest="baseline_cmd")
    baseline_sub.add_parser("capture", help="Capture device baseline state")

    ota_parser = sub.add_parser("ota", help="[Milestone 2] OTA update commands")
    ota_sub = ota_parser.add_subparsers(dest="ota_cmd")
    ota_sub.add_parser("prepare", help="Prepare for OTA (reboot recovery + manual checkpoint)")
    ota_verify = ota_sub.add_parser("verify", help="Verify OTA build")
    ota_verify.add_argument("--expected-build", help="Optional expected build id")

    fr = sub.add_parser("factory-reset", help="[Milestone 2] Factory reset device")
    fr.add_argument("--confirm", default="", help="Type ERASE to proceed")

    bl = sub.add_parser("bootloader", help="[Milestone 2] Bootloader unlock commands")
    bl_sub = bl.add_subparsers(dest="bootloader_cmd")
    bl_unlock = bl_sub.add_parser("unlock", help="Unlock bootloader with manual checkpoint")
    bl_unlock.add_argument("--confirm", default="", help="Type UNLOCK to proceed")

    root = sub.add_parser("root", help="[Milestone 2] Root commands")
    root_sub = root.add_subparsers(dest="root_cmd")
    rprep = root_sub.add_parser("prepare", help="Record stock boot image for patching")
    rprep.add_argument("--boot-image", help="Path to stock boot image")
    rflash = root_sub.add_parser("flash", help="Flash patched boot image")
    rflash.add_argument("--patched-boot-image", help="Path to patched boot image")
    root_sub.add_parser("verify", help="Verify root using adb shell su -c id")
    keyboard = sub.add_parser("keyboard", help="[Milestone 3] Keyboard firmware update")
    keyboard_sub = keyboard.add_subparsers(dest="keyboard_cmd")
    keyboard_firmware = keyboard_sub.add_parser("firmware", help="Keyboard firmware manual assist")
    keyboard_firmware.add_argument("--file", help="Path to keyboard firmware file")
    imei = sub.add_parser("imei", help="[Milestone 4] IMEI commands")
    imei_sub = imei.add_subparsers(dest="imei_cmd")
    imei_sub.add_parser("check", help="Check/report current IMEI values (masked output)")
    rem = imei_sub.add_parser("remediate", help="Factory-defect-only IMEI remediation")
    rem.add_argument("--new-imei1", help="New IMEI for slot0 (15 digits)")
    rem.add_argument("--new-imei2", help="New IMEI for slot1 (15 digits)")
    rem.add_argument(
        "--confirm-factory-defect",
        default="",
        help="Type FACTORY-DEFECT to confirm this is factory-defect remediation only",
    )
    rem.add_argument(
        "--confirm-apply",
        default="",
        help="Type APPLY-IMEI to confirm you want to apply these IMEIs",
    )
    rcs = sub.add_parser("rcs", help="[Milestone 5] RCS provisioning")
    rcs_sub = rcs.add_subparsers(dest="rcs_cmd")
    rcs_provision = rcs_sub.add_parser("provision", help="RCS first-boot provisioning guidance")
    rcs_provision.add_argument("--phone-number", help="Phone number in E.164 format (e.g. +14805551234)")
    rcs_sub.add_parser("verify", help="Best-effort RCS verification and retry guidance")
    google = sub.add_parser("google", help="[Milestone 6] Google stack verification")
    google_sub = google.add_subparsers(dest="google_cmd")
    google_sub.add_parser("verify", help="Verify core Google stack packages")

    daily = sub.add_parser("daily-driver", help="[Milestone 6] Daily driver setup")
    daily_sub = daily.add_subparsers(dest="daily_cmd")
    daily_sub.add_parser("apply", help="Show and track daily-driver checklist")

    aa = sub.add_parser("android-auto", help="[Milestone 6] Android Auto verification")
    aa_sub = aa.add_subparsers(dest="aa_cmd")
    aa_sub.add_parser("verify", help="Best-effort Android Auto verify")
    art = sub.add_parser("artifacts", help="Download firmware/OTA artifact folders")
    art_sub = art.add_subparsers(dest="artifacts_cmd")
    fetch = art_sub.add_parser("fetch", help="Fetch public firmware/OTA folders from Google Drive")
    fetch.add_argument("--out-dir", help="Directory to store downloaded files (default: ./firmware)")
    fetch.add_argument("--include-nogms", action="store_true", help="Also fetch optional no-GMS bundle folder")
    inv = art_sub.add_parser("inventory", help="List folders/files visible in a Drive folder")
    inv.add_argument("--url", help="Optional Drive folder URL (default: primary firmware bundle)")
    inv.add_argument("--out-file", help="Write inventory text to file instead of stdout")
    identity = sub.add_parser("identity", help="[Milestone 8] Identity normalization")
    identity_sub = identity.add_subparsers(dest="identity_cmd")
    identity_sub.add_parser("detect", help="Collect baseline identity artifact snapshot")
    id_apply = identity_sub.add_parser("apply", help="Apply an identity profile")
    id_apply.add_argument("--profile", default="minimal_phone",
                          choices=["minimal_phone", "moto_g72", "pixel7_panther_fallback"],
                          help="Profile to apply (default: minimal_phone)")
    id_apply.add_argument("--full-fingerprint", action="store_true",
                          help="Enable full fingerprint override (moto_g72 only)")
    identity_sub.add_parser("reset-google-state", help="Clear Google registration state")
    identity_sub.add_parser("verify", help="Verify applied identity profile gates")
    identity_sub.add_parser("report", help="Generate identity report (markdown + JSON)")
    id_rollback = identity_sub.add_parser("rollback", help="Rollback to previous profile")
    id_rollback.add_argument("--confirm", default="", help="Type ROLLBACK to proceed")
    id_escalate = identity_sub.add_parser("escalate", help="Escalate to next profile tier")
    id_escalate.add_argument("--reason", default="", help="Reason for escalation (stored in state)")

    integrity = sub.add_parser("integrity", help="[Milestone 7] Play Integrity audit")
    integrity_sub = integrity.add_subparsers(dest="integrity_cmd")
    integrity_sub.add_parser("audit", help="Report-only integrity/work-app audit")

    attestation = sub.add_parser("attestation", help="[Milestone 8] Play Integrity attestation deploy/verify/rollback")
    attestation_sub = attestation.add_subparsers(dest="attestation_cmd")
    deploy = attestation_sub.add_parser("deploy", help="Deploy attestation modules for given mode")
    deploy.add_argument("--mode", required=True, choices=["baseline", "ben-fix"],
                        help="Deployment mode: baseline (Moto G72 identity) or ben-fix (full stack)")
    deploy.add_argument("--keybox", help="Path to keybox XML file (required for baseline)")
    deploy.add_argument("--enable-playcurlnext", action="store_true",
                        help="Also install playcurlNEXT (always last)")
    assist = attestation_sub.add_parser("assist", help="Walk through manual UI steps for given mode")
    assist.add_argument("--mode", required=True, choices=["baseline", "ben-fix"],
                        help="Assist mode")
    assist.add_argument("--yes", action="store_true",
                        help="Non-interactive mode: confirm all steps automatically")
    verify = attestation_sub.add_parser("verify", help="Verify attestation deployment for given mode")
    verify.add_argument("--mode", required=True, choices=["baseline", "ben-fix"],
                        help="Verification mode")
    rollback = attestation_sub.add_parser("rollback", help="Rollback a previous attestation deployment")
    rollback.add_argument("--id", required=True, dest="deployment_id",
                          help="Deployment ID from state to rollback")
    harden = attestation_sub.add_parser("harden", help="Post-deployment hardening (guarded)")
    harden.add_argument("--uninstall-ksu-manager", action="store_true",
                        help="Uninstall KernelSU manager app from device")
    harden.add_argument("--confirm", default="",
                        help=f"Type HARDEN to confirm hardening actions")

    sb = sub.add_parser("support-bundle", help="Collect support bundle")
    sb.add_argument("--out-dir", help="Optional output directory for support bundle")
    sub.add_parser("resume", help="Show next action from saved state")
    guided = sub.add_parser("guided", help="Show guided menu workflow")
    guided.add_argument("--select", help="Menu number to get exact next command")

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return EXIT_USAGE_ERROR if exc.code != 0 else EXIT_SUCCESS

    log = setup_logging(DEFAULT_STATE_DIR / "logs")
    jlog = jsonl_logger(DEFAULT_STATE_DIR / "logs")
    jlog.log("cli_invocation", command=args.command, dry_run=args.dry_run)

    runner = CommandRunner(
        dry_run=args.dry_run,
        verbose=args.verbose,
    )

    try:
        if args.command == "doctor":
            state = ProvisionState.load(args.state_path)
            run_doctor(runner, state)
            return EXIT_SUCCESS

        if args.command == "wait-for-adb":
            return _cmd_wait_for_adb(runner, args, jlog)

        if args.command == "baseline":
            if args.baseline_cmd == "capture":
                state = ProvisionState.load(args.state_path)
                capture_baseline(runner, state)
                return EXIT_SUCCESS
            print("Usage: q25ctl baseline capture")
            jlog.log("usage_error", detail="baseline without subcommand")
            return EXIT_USAGE_ERROR

        if args.command == "ota":
            state = ProvisionState.load(args.state_path)
            if args.ota_cmd == "prepare":
                return cmd_ota_prepare(runner, state)
            if args.ota_cmd == "verify":
                return cmd_ota_verify(runner, state, expected_build=args.expected_build)
            print("Usage: q25ctl ota {prepare|verify}")
            return EXIT_USAGE_ERROR

        if args.command == "factory-reset":
            state = ProvisionState.load(args.state_path)
            return cmd_factory_reset(runner, state, confirm=args.confirm)

        if args.command == "bootloader":
            state = ProvisionState.load(args.state_path)
            if args.bootloader_cmd == "unlock":
                return cmd_bootloader_unlock(runner, state, confirm=args.confirm)
            print("Usage: q25ctl bootloader unlock --confirm UNLOCK")
            return EXIT_USAGE_ERROR

        if args.command == "root":
            state = ProvisionState.load(args.state_path)
            if args.root_cmd == "prepare":
                return cmd_root_prepare(runner, state, boot_image=args.boot_image)
            if args.root_cmd == "flash":
                return cmd_root_flash(runner, state, patched_boot_image=args.patched_boot_image)
            if args.root_cmd == "verify":
                return cmd_root_verify(runner, state)
            print("Usage: q25ctl root {prepare|flash|verify}")
            return EXIT_USAGE_ERROR

        if args.command == "keyboard":
            state = ProvisionState.load(args.state_path)
            if args.keyboard_cmd == "firmware":
                return cmd_keyboard_firmware(state, firmware_file=args.file)
            print("Usage: q25ctl keyboard firmware --file <path>")
            return EXIT_USAGE_ERROR

        if args.command == "imei":
            state = ProvisionState.load(args.state_path)
            if args.imei_cmd == "check":
                return cmd_imei_check(runner, state)
            if args.imei_cmd == "remediate":
                return cmd_imei_remediate(
                    runner,
                    state,
                    new_imei1=args.new_imei1,
                    new_imei2=args.new_imei2,
                    confirm_factory_defect=args.confirm_factory_defect,
                    confirm_apply=args.confirm_apply,
                )
            print("Usage: q25ctl imei {check|remediate}")
            return EXIT_USAGE_ERROR

        if args.command == "rcs":
            state = ProvisionState.load(args.state_path)
            if args.rcs_cmd == "provision":
                return cmd_rcs_provision(state, phone_number=args.phone_number)
            if args.rcs_cmd == "verify":
                return cmd_rcs_verify(runner, state)
            print("Usage: q25ctl rcs {provision|verify}")
            return EXIT_USAGE_ERROR

        if args.command == "google":
            state = ProvisionState.load(args.state_path)
            if args.google_cmd == "verify":
                return cmd_google_verify(runner, state)
            print("Usage: q25ctl google verify")
            return EXIT_USAGE_ERROR

        if args.command == "daily-driver":
            state = ProvisionState.load(args.state_path)
            if args.daily_cmd == "apply":
                return cmd_daily_driver_apply(state)
            print("Usage: q25ctl daily-driver apply")
            return EXIT_USAGE_ERROR

        if args.command == "android-auto":
            state = ProvisionState.load(args.state_path)
            if args.aa_cmd == "verify":
                return cmd_android_auto_verify(runner, state)
            print("Usage: q25ctl android-auto verify")
            return EXIT_USAGE_ERROR

        if args.command == "identity":
            state = ProvisionState.load(args.state_path)
            if args.identity_cmd == "detect":
                return cmd_identity_detect(runner, state)
            if args.identity_cmd == "apply":
                return cmd_identity_apply(runner, state, profile=args.profile,
                                          full_fingerprint=args.full_fingerprint)
            if args.identity_cmd == "reset-google-state":
                return cmd_identity_reset_google_state(runner, state)
            if args.identity_cmd == "verify":
                return cmd_identity_verify(runner, state)
            if args.identity_cmd == "report":
                return cmd_identity_report(runner, state)
            if args.identity_cmd == "rollback":
                return cmd_identity_rollback(runner, state, confirm=args.confirm)
            if args.identity_cmd == "escalate":
                return cmd_identity_escalate(runner, state, reason=args.reason)
            print("Usage: q25ctl identity {detect|apply|verify|reset-google-state|report|rollback|escalate}")
            return EXIT_USAGE_ERROR

        if args.command == "support-bundle":
            state = ProvisionState.load(args.state_path)
            return cmd_support_bundle_collect(state, out_dir=args.out_dir)

        if args.command == "artifacts":
            if args.artifacts_cmd == "fetch":
                return cmd_artifacts_fetch(out_dir=args.out_dir, include_nogms=args.include_nogms)
            if args.artifacts_cmd == "inventory":
                return cmd_artifacts_inventory(url=args.url, out_file=args.out_file)
            print("Usage: q25ctl artifacts {fetch|inventory}")
            return EXIT_USAGE_ERROR

        if args.command == "integrity":
            state = ProvisionState.load(args.state_path)
            if args.integrity_cmd == "audit":
                return cmd_integrity_audit(runner, state)
            print("Usage: q25ctl integrity audit")
            return EXIT_USAGE_ERROR

        if args.command == "attestation":
            state = ProvisionState.load(args.state_path)
            if args.attestation_cmd == "deploy":
                return cmd_attestation_deploy(
                    runner,
                    mode=args.mode,
                    keybox_path=args.keybox,
                    enable_playcurlnext=args.enable_playcurlnext,
                )
            if args.attestation_cmd == "assist":
                return cmd_attestation_assist(runner, mode=args.mode, yes=args.yes)
            if args.attestation_cmd == "verify":
                return cmd_attestation_verify(runner, mode=args.mode)
            if args.attestation_cmd == "rollback":
                return cmd_attestation_rollback(runner, deployment_id=args.deployment_id)
            if args.attestation_cmd == "harden":
                return cmd_attestation_harden(
                    runner,
                    uninstall_ksu_manager=args.uninstall_ksu_manager,
                    confirm=args.confirm,
                )
            print("Usage: q25ctl attestation {deploy|assist|verify|rollback|harden}")
            return EXIT_USAGE_ERROR

        if args.command == "resume":
            state = ProvisionState.load(args.state_path)
            return cmd_resume(state)

        if args.command == "guided":
            state = ProvisionState.load(args.state_path)
            return cmd_guided(state, selection=args.select)

        parser.print_help()
        jlog.log("usage_error", detail="unknown command")
        return EXIT_USAGE_ERROR

    except CommandExecutionError:
        log.exception("Command execution failed")
        jlog.log("operational_failure", command=args.command)
        return EXIT_OPERATIONAL_FAILURE
    except Exception:
        print("\n  [FAIL] Unexpected error — see log for details.")
        log.exception("Unexpected error")
        jlog.log("internal_error", command=args.command)
        return EXIT_INTERNAL_ERROR
    finally:
        jlog.close()


def _cmd_wait_for_adb(runner: CommandRunner, args: argparse.Namespace, jlog) -> int:
    print("Waiting for an authorized ADB device...")
    print()
    print("Make sure you have completed these steps on the phone:")
    print("  1. Complete minimal Android setup (skip Google account)")
    print("  2. Enable Developer Options (Settings → About phone → Build number ×7)")
    print("  3. Enable OEM Unlocking")
    print("  4. Enable USB Debugging")
    print("  5. Approve the ADB trust prompt when connected")
    print()
    print(f"Polling for up to {args.timeout} seconds...")
    sys.stdout.flush()

    serial = wait_for_authorized_device(runner, timeout_sec=args.timeout)
    if serial:
        print(f"\nAuthorized device detected.")
        jlog.log("adb_authorized", timeout=args.timeout)
        return EXIT_SUCCESS

    print(f"\nNo authorized device found within {args.timeout} seconds.")
    print("  Run 'q25ctl doctor' to diagnose connection issues.")
    jlog.log("adb_timeout", timeout=args.timeout)
    return EXIT_OPERATIONAL_FAILURE


if __name__ == "__main__":
    sys.exit(main())
