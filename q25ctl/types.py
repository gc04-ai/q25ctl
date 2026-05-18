from dataclasses import dataclass, field
from typing import Optional

# Stage statuses per project-spec §5
STAGE_STATUS_PENDING = "pending"
STAGE_STATUS_IN_PROGRESS = "in_progress"
STAGE_STATUS_COMPLETE = "complete"
STAGE_STATUS_SKIPPED = "skipped"
STAGE_STATUS_FAILED = "failed"
STAGE_STATUS_REQUIRES_USER_ACTION = "requires_user_action"

VALID_STAGE_STATUSES = {
    STAGE_STATUS_PENDING,
    STAGE_STATUS_IN_PROGRESS,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_SKIPPED,
    STAGE_STATUS_FAILED,
    STAGE_STATUS_REQUIRES_USER_ACTION,
}

# Exit codes per project-spec §4
EXIT_SUCCESS = 0
EXIT_OPERATIONAL_FAILURE = 1
EXIT_USAGE_ERROR = 2
EXIT_SAFETY_GATE_REFUSED = 3
EXIT_INTERNAL_ERROR = 4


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


def mask_serial(serial: Optional[str]) -> Optional[str]:
    if serial is None:
        return None
    if len(serial) <= 6:
        return serial[:2] + "****"
    return serial[:4] + "****" + serial[-2:]
