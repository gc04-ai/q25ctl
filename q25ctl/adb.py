import time
from typing import Optional

from q25ctl.runner import CommandRunner, CommandExecutionError


def adb(runner: CommandRunner, args: list[str], **kwargs):
    return runner.run(["adb"] + args, **kwargs)


def adb_shell(runner: CommandRunner, cmd: str, *, root: bool = False, **kwargs):
    shell_args = ["shell"]
    if root:
        shell_args += ["su", "-c", cmd]
    else:
        shell_args += [cmd]
    return adb(runner, shell_args, **kwargs)


def list_devices(runner: CommandRunner) -> list[tuple[str, str]]:
    try:
        result = adb(runner, ["devices"], check=True, best_effort=False)
    except (CommandExecutionError, FileNotFoundError):
        return []
    devices: list[tuple[str, str]] = []
    for line in result.stdout.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("*") or line.startswith("List"):
            continue
        parts = line.split("\t")
        if len(parts) >= 2:
            serial = parts[0].strip()
            status = parts[1].strip()
            if serial and status:
                devices.append((serial, status))
    return devices


def is_authorized_device_present(runner: CommandRunner) -> bool:
    for _, status in list_devices(runner):
        if status == "device":
            return True
    return False


def wait_for_authorized_device(
    runner: CommandRunner,
    timeout_sec: int = 180,
    poll_interval: float = 2.0,
) -> Optional[str]:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        devices = list_devices(runner)
        for serial, status in devices:
            if status == "device":
                return serial
        time.sleep(poll_interval)
    return None


def getprop(runner: CommandRunner, name: str) -> Optional[str]:
    try:
        result = adb_shell(runner, f"getprop {name}", check=True)
        val = result.stdout.strip()
        return val if val else None
    except (CommandExecutionError, FileNotFoundError):
        return None
