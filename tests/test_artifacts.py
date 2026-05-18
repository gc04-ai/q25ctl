from unittest.mock import patch

from q25ctl.artifacts import cmd_artifacts_fetch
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
