import subprocess
import sys
from datetime import datetime, timezone
from typing import Optional

from q25ctl.types import RunnerResult


class CommandExecutionError(RuntimeError):
    def __init__(self, cmd: list[str], returncode: int, stderr: str):
        self.cmd = cmd
        self.returncode = returncode
        self.stderr = stderr
        super().__init__(f"Command {' '.join(cmd)} failed (exit {returncode}): {stderr.strip()}")


class CommandRunner:
    def __init__(
        self,
        dry_run: bool = False,
        verbose: bool = False,
        default_timeout: int = 60,
        log_func=None,
    ):
        self.dry_run = dry_run
        self.verbose = verbose
        self.default_timeout = default_timeout
        self.log_func = log_func or _default_log

    def run(
        self,
        cmd: list[str],
        *,
        timeout: Optional[int] = None,
        check: bool = True,
        best_effort: bool = False,
    ) -> RunnerResult:
        resolved_timeout = timeout if timeout is not None else self.default_timeout
        cmd_str = " ".join(cmd)
        self.log_func(f"Running: {cmd_str}")

        if self.dry_run:
            self.log_func(f"[dry-run] Would execute: {cmd_str}")
            return RunnerResult(
                cmd=cmd,
                returncode=0,
                stdout="[dry-run]",
                stderr="",
                dry_run=True,
            )

        if self.verbose:
            print(f"  → {cmd_str}", file=sys.stderr)

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=resolved_timeout,
            )
        except subprocess.TimeoutExpired as exc:
            msg = f"Command timed out after {resolved_timeout}s: {cmd_str}"
            self.log_func(msg)
            result = RunnerResult(
                cmd=cmd,
                returncode=-1,
                stdout=exc.stdout or "",
                stderr=exc.stderr or "",
                timed_out=True,
            )
            if check and not best_effort:
                raise CommandExecutionError(cmd, -1, msg) from exc
            return result
        except FileNotFoundError:
            msg = f"Binary not found: {cmd[0]}"
            self.log_func(msg)
            if best_effort:
                return RunnerResult(cmd=cmd, returncode=-1, stdout="", stderr=msg)
            raise CommandExecutionError(cmd, -1, msg) from None

        result = RunnerResult(
            cmd=cmd,
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
        )

        if proc.returncode != 0:
            self.log_func(f"Exit {proc.returncode}: {cmd_str}")
            if check and not best_effort:
                raise CommandExecutionError(cmd, proc.returncode, proc.stderr or "")

        if self.verbose and proc.stdout:
            for line in proc.stdout.strip().splitlines():
                print(f"  | {line}", file=sys.stderr)

        return result


def _default_log(msg: str) -> None:
    ts = datetime.now(timezone.utc).isoformat()
    print(f"[{ts}] {msg}", file=sys.stderr)
