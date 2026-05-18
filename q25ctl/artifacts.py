from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SUCCESS

ZINWA_FW_FOLDER = "https://drive.google.com/drive/folders/1RlhjXInYh7t_ITkWS6fqKY4quZAAKmuT"
NOGMS_FOLDER = "https://drive.google.com/drive/folders/1jUPpsdgQk7A1PK6052UgtgdmAXAjum-L"
PRIMARY_FW_FOLDER = "https://drive.google.com/drive/u/0/folders/1dQ3V04yze6P7fXzjs7HB1Plg4L-vDGyQ"


def _require_gdown() -> bool:
    if not shutil.which("gdown"):
        print("Missing dependency: gdown")
        print("Install with: python3 -m pip install --user gdown")
        return False
    return True


def _run_gdown_folder(url: str, out_dir: Path) -> bool:
    cmd = ["gdown", "--folder", url, "-O", str(out_dir)]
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
    if not _require_gdown():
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


def cmd_artifacts_inventory(url: str | None, out_file: str | None) -> int:
    if not _require_gdown():
        return EXIT_OPERATIONAL_FAILURE

    folder_url = url or PRIMARY_FW_FOLDER
    cmd = ["gdown", "--folder", folder_url, "-O", "/tmp/q25-artifacts-inspect"]
    cp = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if cp.returncode != 0:
        print("Failed to inspect Drive folder with gdown.")
        if cp.stderr.strip():
            print(cp.stderr.strip())
        return EXIT_OPERATIONAL_FAILURE

    folders: list[str] = []
    files: list[str] = []
    for line in cp.stdout.splitlines():
        fm = re.search(r"Retrieving folder \S+ (.+)$", line)
        if fm:
            name = fm.group(1).strip()
            if name != "completed":
                folders.append(name)
        f2 = re.search(r"Processing file \S+ (.+)$", line)
        if f2:
            files.append(f2.group(1).strip())

    lines = [f"Source: {folder_url}", "", f"Folders ({len(folders)}):"]
    lines.extend(f"- {x}" for x in folders)
    lines.append("")
    lines.append(f"Files ({len(files)}):")
    lines.extend(f"- {x}" for x in files)
    output = "\n".join(lines) + "\n"

    if out_file:
        path = Path(out_file).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output)
        print(f"Wrote inventory to {path}")
    else:
        print(output)

    return EXIT_SUCCESS
