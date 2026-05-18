import subprocess
import sys

import pytest

from q25ctl.runner import CommandRunner, CommandExecutionError


class TestCommandRunnerDryRun:
    def setup_method(self):
        self.runner = CommandRunner(dry_run=True, verbose=False)
        self.real_runner = CommandRunner(dry_run=False, verbose=False)

    def test_dry_run_does_not_execute(self):
        result = self.runner.run(["./nonexistent-binary"])
        assert result.dry_run is True
        assert result.returncode == 0

    def test_dry_run_includes_command_preview(self):
        result = self.runner.run(["adb", "devices"])
        assert result.cmd == ["adb", "devices"]
        assert "[dry-run]" in result.stdout

    def test_checked_failure_raises(self):
        with pytest.raises(CommandExecutionError):
            self.real_runner.run([sys.executable, "-c", "exit(1)"], check=True)

    def test_best_effort_does_not_raise(self):
        result = self.real_runner.run(
            ["./nonexistent-binary"],
            check=True,
            best_effort=True,
        )
        assert result.returncode != 0

    def test_default_timeout_applied(self):
        runner = CommandRunner(dry_run=True, default_timeout=30)
        assert runner.default_timeout == 30

    def test_successful_command(self):
        result = self.real_runner.run(
            [sys.executable, "-c", "print('hello')"],
            check=True,
        )
        assert result.returncode == 0
        assert "hello" in result.stdout

    def test_verbose_output(self, capsys):
        runner = CommandRunner(dry_run=False, verbose=True)
        runner.run([sys.executable, "-c", "print('test')"], check=True)
        captured = capsys.readouterr()
        assert "test" in captured.err

    def test_real_execution_not_dry(self):
        result = self.real_runner.run([sys.executable, "-c", "print('ok')"])
        assert result.dry_run is False
        assert result.returncode == 0
