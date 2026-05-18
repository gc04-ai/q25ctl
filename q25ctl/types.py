from dataclasses import dataclass, field
from typing import Optional

STAGE_STATUS_PENDING = "pending"
STAGE_STATUS_RUNNING = "running"
STAGE_STATUS_COMPLETE = "complete"
STAGE_STATUS_SKIPPED = "skipped"
STAGE_STATUS_FAILED = "failed"
STAGE_STATUS_REQUIRES_USER_ACTION = "requires_user_action"

VALID_STAGE_STATUSES = {
    STAGE_STATUS_PENDING,
    STAGE_STATUS_RUNNING,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_SKIPPED,
    STAGE_STATUS_FAILED,
    STAGE_STATUS_REQUIRES_USER_ACTION,
}


@dataclass
class RunnerResult:
    cmd: list[str]
    returncode: int = 0
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    dry_run: bool = False

    @property
    def success(self) -> bool:
        return self.returncode == 0


@dataclass
class DoctorCheckResult:
    name: str
    status: str  # PASS, WARN, FAIL
    message: str
