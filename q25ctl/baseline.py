import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from q25ctl.runner import CommandRunner, CommandExecutionError
from q25ctl.adb import adb_shell
from q25ctl.state import ProvisionState, DEFAULT_STATE_DIR
from q25ctl.types import STAGE_STATUS_COMPLETE, STAGE_STATUS_FAILED
from q25ctl.logging_utils import jsonl_logger

BASELINE_COMMANDS: list[tuple[str, str]] = [
    ("getprop", "getprop"),
    ("pm-list-packages", "pm list packages"),
    ("pm-list-packages-f", "pm list packages -f"),
    ("pm-list-features", "pm list features"),
    ("settings-global", "settings list global"),
    ("settings-secure", "settings list secure"),
    ("settings-system", "settings list system"),
    ("dev-block-by-name", "ls -al /dev/block/by-name"),
    ("proc-partitions", "cat /proc/partitions"),
    ("mount", "mount"),
    ("wm-size", "wm size"),
    ("wm-density", "wm density"),
    ("dumpsys-display", "dumpsys display"),
    ("dumpsys-battery", "dumpsys battery"),
    ("dumpsys-telephony-registry", "dumpsys telephony.registry"),
    ("dumpsys-iphonesubinfo", "dumpsys iphonesubinfo"),
    ("dumpsys-usb", "dumpsys usb"),
    ("dumpsys-bluetooth-manager", "dumpsys bluetooth_manager"),
    ("dumpsys-location", "dumpsys location"),
]


def capture_baseline(runner: CommandRunner, state: Optional[ProvisionState] = None) -> Path:
    jlog = jsonl_logger(DEFAULT_STATE_DIR / "logs")
    jlog.log("baseline_start")

    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    backup_dir = DEFAULT_STATE_DIR / "backups" / ts
    backup_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, str | bool] = {
        "timestamp": ts,
        "commands": {},
    }

    print(f"Capturing baseline to {backup_dir} ...\n")

    all_ok = True

    for name, shell_cmd in BASELINE_COMMANDS:
        out_file = backup_dir / f"{name}.txt"
        try:
            result = adb_shell(runner, shell_cmd, check=True, best_effort=True)
            content = result.stdout
            if result.returncode != 0:
                content = f"[exit code {result.returncode}]\n{result.stderr}\n{content}"
            out_file.write_text(content, encoding="utf-8")
            manifest["commands"][name] = result.returncode == 0
            if result.returncode != 0:
                all_ok = False
            tag = "\033[92mOK\033[0m" if result.returncode == 0 else "\033[93mFAIL\033[0m"
            print(f"  [{tag}] {name}")
        except (CommandExecutionError, FileNotFoundError) as exc:
            out_file.write_text(str(exc), encoding="utf-8")
            manifest["commands"][name] = False
            all_ok = False
            print(f"  [\033[91mERR\033[0m] {name}: {exc}")

    manifest_path = backup_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    ok_count = sum(1 for v in manifest["commands"].values() if v)
    total = len(manifest["commands"])
    print(f"\nBaseline saved to {backup_dir}")
    print(f"Successful: {ok_count}/{total}")

    if state:
        state.set_artifact("baselineBeforeOta", str(backup_dir))
        state.set_stage(
            "baseline_before_ota",
            STAGE_STATUS_COMPLETE if all_ok else STAGE_STATUS_FAILED,
        )

    jlog.log("baseline_complete", path=str(backup_dir), ok=ok_count, total=total)
    jlog.close()
    return backup_dir
