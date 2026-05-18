from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from q25ctl.artifacts import cmd_artifacts_fetch, cmd_artifacts_inventory
from q25ctl.types import EXIT_OPERATIONAL_FAILURE, EXIT_SUCCESS


def test_artifacts_fetch_requires_gdown(tmp_path):
    with patch("q25ctl.artifacts.shutil.which", return_value=None):
        rc = cmd_artifacts_fetch(out_dir=str(tmp_path), include_nogms=False)
    assert rc == EXIT_OPERATIONAL_FAILURE


def test_artifacts_fetch_success(tmp_path):
    with patch("q25ctl.artifacts.shutil.which", return_value="/usr/bin/gdown"), patch(
        "q25ctl.artifacts._run_gdown_folder", return_value=True
    ) as mocked:
        rc = cmd_artifacts_fetch(out_dir=str(tmp_path), include_nogms=True)

    assert rc == EXIT_SUCCESS
    assert mocked.call_count == 2


def test_artifacts_inventory_writes_file(tmp_path):
    fake = "\n".join(
        [
            "Retrieving folder abc Parent",
            "Retrieving folder def Child",
            "Processing file aaa alpha.zip",
            "Processing file bbb beta.txt",
        ]
    )
    cp = SimpleNamespace(returncode=0, stdout=fake, stderr="")
    out_file = tmp_path / "inv.txt"
    with patch("q25ctl.artifacts.shutil.which", return_value="/usr/bin/gdown"), patch(
        "q25ctl.artifacts.subprocess.run", return_value=cp
    ):
        rc = cmd_artifacts_inventory(url=None, out_file=str(out_file))
    assert rc == EXIT_SUCCESS
    text = out_file.read_text()
    assert "Folders (2):" in text
    assert "- Parent" in text
    assert "Files (2):" in text
    assert "- alpha.zip" in text
