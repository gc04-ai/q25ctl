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

    sub.add_parser("ota", help="[Milestone 2] OTA update commands")
    sub.add_parser("factory-reset", help="[Milestone 2] Factory reset device")
    sub.add_parser("bootloader", help="[Milestone 2] Bootloader unlock commands")
    sub.add_parser("root", help="[Milestone 2] Root commands")
    sub.add_parser("keyboard", help="[Milestone 3] Keyboard firmware update")
    sub.add_parser("imei", help="[Milestone 4] IMEI commands")
    sub.add_parser("rcs", help="[Milestone 5] RCS provisioning")
    sub.add_parser("google", help="[Milestone 6] Google stack verification")
    sub.add_parser("daily-driver", help="[Milestone 6] Daily driver setup")
    sub.add_parser("android-auto", help="[Milestone 6] Android Auto verification")
    sub.add_parser("integrity", help="[Milestone 7] Play Integrity audit")
    sub.add_parser("support-bundle", help="Collect support bundle")
    sub.add_parser("resume", help="Show next action from saved state")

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

        if args.command in (
            "ota", "factory-reset", "bootloader", "root", "keyboard",
            "imei", "rcs", "google", "daily-driver", "android-auto",
            "integrity", "support-bundle", "resume",
        ):
            placeholder_cmd(args.command)
            return EXIT_SUCCESS

        parser.print_help()
        jlog.log("usage_error", detail="unknown command")
        return EXIT_USAGE_ERROR

    except CommandExecutionError:
        log.exception("Command execution failed")
        jlog.log("operational_failure", command=args.command)
        return EXIT_OPERATIONAL_FAILURE
    except Exception:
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
