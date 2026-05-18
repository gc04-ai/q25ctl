import os
import platform
import shutil
from typing import Optional


def detect_host_os() -> str:
    raw = platform.system().lower()
    if raw == "linux":
        return "linux"
    if raw == "darwin":
        return "darwin"
    if raw == "windows":
        return "windows"
    return "unknown"


def is_wsl() -> bool:
    if "WSL_DISTRO_NAME" in os.environ:
        return True
    try:
        with open("/proc/version") as f:
            content = f.read().lower()
            return "microsoft" in content or "wsl" in content
    except FileNotFoundError:
        pass
    except OSError:
        pass
    return False


def which_binary(name: str) -> Optional[str]:
    return shutil.which(name)


def collect_host_summary() -> dict:
    os_name = detect_host_os()
    wsl = is_wsl() if os_name == "linux" else False
    return {
        "os": os_name,
        "isWsl": wsl,
        "adbPath": which_binary("adb"),
        "fastbootPath": which_binary("fastboot"),
    }
