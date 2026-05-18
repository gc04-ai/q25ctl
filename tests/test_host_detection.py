import os
from unittest.mock import patch

from q25ctl.host import detect_host_os, is_wsl, which_binary, collect_host_summary


class TestHostDetection:
    def test_detect_host_os_returns_known(self):
        os_name = detect_host_os()
        assert os_name in ("linux", "darwin", "windows", "unknown")

    def test_is_wsl_from_env(self, monkeypatch):
        monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
        assert is_wsl() is True

    def test_is_wsl_not_set_by_default(self, monkeypatch):
        monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
        val = is_wsl()
        assert isinstance(val, bool)

    def test_is_wsl_from_proc_version(self, monkeypatch):
        monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
        import q25ctl.host as host_mod
        with patch.object(host_mod, "open") as mock_open:
            mock_open.return_value.__enter__.return_value.read.return_value = (
                "Linux 5.10.16.3-microsoft-standard-WSL2"
            )
            assert is_wsl() is True

    def test_which_binary_found(self):
        path = which_binary("python" if os.name == "nt" else "python3")
        assert path is not None

    def test_which_binary_not_found(self):
        path = which_binary("this-binary-does-not-exist-12345")
        assert path is None

    def test_collect_host_summary_returns_keys(self):
        summary = collect_host_summary()
        assert "os" in summary
        assert "isWsl" in summary
        assert "adbPath" in summary
        assert "fastbootPath" in summary
