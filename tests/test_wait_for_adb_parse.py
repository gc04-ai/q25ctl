import pytest

from q25ctl.runner import CommandRunner
from q25ctl.adb import list_devices, is_authorized_device_present


class TestAdbDevicesParsing:
    def make_runner(self, stdout: str) -> CommandRunner:
        class FakeRunner(CommandRunner):
            def run(self, cmd, **kwargs):
                from q25ctl.types import RunnerResult
                return RunnerResult(cmd=cmd, returncode=0, stdout=stdout, dry_run=False)
        return FakeRunner(dry_run=False)

    def test_authorized_device(self):
        runner = self.make_runner(
            "List of devices attached\nemulator-5554\tdevice\n"
        )
        devices = list_devices(runner)
        assert len(devices) == 1
        assert devices[0] == ("emulator-5554", "device")
        assert is_authorized_device_present(runner) is True

    def test_unauthorized_device(self):
        runner = self.make_runner(
            "List of devices attached\n12345678\tunauthorized\n"
        )
        devices = list_devices(runner)
        assert len(devices) == 1
        assert devices[0] == ("12345678", "unauthorized")
        assert is_authorized_device_present(runner) is False

    def test_offline_device(self):
        runner = self.make_runner(
            "List of devices attached\nabc123\toffline\n"
        )
        devices = list_devices(runner)
        assert len(devices) == 1
        assert devices[0] == ("abc123", "offline")
        assert is_authorized_device_present(runner) is False

    def test_no_devices(self):
        runner = self.make_runner("List of devices attached\n\n")
        devices = list_devices(runner)
        assert len(devices) == 0
        assert is_authorized_device_present(runner) is False

    def test_multiple_devices(self):
        runner = self.make_runner(
            "List of devices attached\ndevice1\tdevice\ndevice2\tunauthorized\n"
        )
        devices = list_devices(runner)
        assert len(devices) == 2
        assert is_authorized_device_present(runner) is True

    def test_only_authorized_accepted(self):
        runner = self.make_runner(
            "List of devices attached\ndevice1\tunauthorized\ndevice2\toffline\n"
        )
        assert is_authorized_device_present(runner) is False
