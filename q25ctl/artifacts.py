from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SUCCESS

ZINWA_FW_FOLDER = "https://drive.google.com/drive/folders/1RlhjXInYh7t_ITkWS6fqKY4quZAAKmuT"
NOGMS_FOLDER = "https://drive.google.com/drive/folders/1jUPpsdgQk7A1PK6052UgtgdmAXAjum-L"


def _run_gdown_folder(url: str, out_dir: Path) -> bool:
    cmd = [
        "gdown",
        "--folder",
        url,
        "-O",
        str(out_dir),
    ]
    try:
        cp = subprocess.run(cmd, check=False, capture_output=True, text=True)
    except OSError as exc:
        print(f"Failed to start gdown for {url}: {exc}")
        return False

    if cp.returncode != 0:
        print(f"gdown failed for {url}")
        if cp.stderr.strip():
            print(cp.stderr.strip())
        return False

    if cp.stdout.strip():
        print(cp.stdout.strip())
    return True


def cmd_artifacts_fetch(out_dir: str | None, include_nogms: bool = False) -> int:
    gdown_path = shutil.which("gdown")
    if not gdown_path:
        print("Missing dependency: gdown")
        print("Install with: python3 -m pip install --user gdown")
        return EXIT_OPERATIONAL_FAILURE

    target = Path(out_dir or "./firmware").expanduser()
    target.mkdir(parents=True, exist_ok=True)

    print(f"Downloading Zinwa firmware/OTA bundle into: {target}")
    ok_main = _run_gdown_folder(ZINWA_FW_FOLDER, target / "zinwa")

    ok_nogms = True
    if include_nogms:
        print(f"Downloading optional no-GMS bundle into: {target}")
        ok_nogms = _run_gdown_folder(NOGMS_FOLDER, target / "nogms")

    if ok_main and ok_nogms:
        print("Artifact download completed.")
        return EXIT_SUCCESS
    return EXIT_OPERATIONAL_FAILURE
