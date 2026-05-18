from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from q25ctl.state import DEFAULT_STATE_DIR

ASSIST_LOG_DIR = DEFAULT_STATE_DIR / "attestation" / "assist"


@dataclass
class AssistStep:
    step_id: str
    title: str
    instructions: str
    confirmed: bool = False
    detail: str = ""

    @property
    def status_char(self) -> str:
        return "\033[92m\u2713\033[0m" if self.confirmed else "\033[93m\u25a0\033[0m"


BEN_FIX_STEPS: list[AssistStep] = [
    AssistStep(
        step_id="open_tricky_store",
        title="Open Tricky Store",
        instructions=(
            "1. Launch Tricky Store on the device.\n"
            "2. Grant root/superuser permissions if prompted."
        ),
    ),
    AssistStep(
        step_id="bulk_select_packages",
        title="Bulk-select and deselect packages",
        instructions=(
            "1. In Tricky Store, tap 'Select all' to bulk-select packages.\n"
            "2. Tap 'Deselect unnecessary' to trim the target list.\n"
            "3. Verify that Google Play Services, Play Store, and "
            "target apps remain selected."
        ),
    ),
    AssistStep(
        step_id="valid_keystore",
        title="Set valid keystore",
        instructions=(
            "1. In Tricky Store, find the 'Valid keystore' option.\n"
            "2. Select the keystore that matches your keybox.\n"
            "3. Confirm the selection is applied."
        ),
    ),
    AssistStep(
        step_id="security_patch_date",
        title="Set security patch date",
        instructions=(
            "1. In Tricky Store, locate the 'Set security patch' option.\n"
            "2. Set the date to match your device's current security patch level.\n"
            "3. Tap 'Get date' to verify the value is stored correctly."
        ),
    ),
    AssistStep(
        step_id="pif_refresh",
        title="PIF refresh / manual action",
        instructions=(
            "1. Open Play Integrity Fork app (or module UI).\n"
            "2. Tap 'Refresh' or 'Force update' to push current props.\n"
            "3. Wait for confirmation message."
        ),
    ),
    AssistStep(
        step_id="play_store_debug",
        title="Play Store debug checks",
        instructions=(
            "1. Open Play Store > Settings > About.\n"
            "2. Tap 'Play Store version' repeatedly to reveal debug menu.\n"
            "3. Check 'Play Integrity' status in debug menu.\n"
            "4. Confirm device is listed as 'Certified'."
        ),
    ),
    AssistStep(
        step_id="key_attestation_verify",
        title="Verify with KeyAttestation + root detector",
        instructions=(
            "1. Launch KeyAttestation app.\n"
            "2. Run a full attestation check.\n"
            "3. Launch native root detector app.\n"
            "4. Verify both tools report expected pass/safe status."
        ),
    ),
    AssistStep(
        step_id="playcurlnext_optional",
        title="(Optional) Install playcurlNEXT",
        instructions=(
            "1. If playcurlNEXT was deployed, install/activate the module.\n"
            "2. Configure periodic background refresh if desired.\n"
            "3. This step is optional and can be deferred."
        ),
    ),
]


@dataclass
class AssistSession:
    mode: str
    steps: list[AssistStep] = field(default_factory=list)
    completed: bool = False
    timestamp: str = ""
    session_id: str = ""

    @property
    def all_confirmed(self) -> bool:
        return all(s.confirmed for s in self.steps)

    @property
    def confirmed_count(self) -> int:
        return sum(1 for s in self.steps if s.confirmed)


def _log_path(session_id: str) -> Path:
    ASSIST_LOG_DIR.mkdir(parents=True, exist_ok=True)
    return ASSIST_LOG_DIR / f"assist-{session_id}.json"


def _generate_session_id() -> str:
    return datetime.now(timezone.utc).strftime("assist-%Y%m%d%H%M%S")


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _confirm_step(step: AssistStep, yes_mode: bool) -> bool:
    print(f"\n  [{step.status_char}] {step.title}")
    print(f"       {step.instructions}")
    print()

    if yes_mode:
        step.confirmed = True
        return True

    try:
        response = input("  Confirm this step is complete? [Y/n]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False

    if response in ("", "y", "yes"):
        step.confirmed = True
        return True
    return False


def run_attestation_assist(
    runner,
    mode: str,
    yes: bool = False,
) -> int:
    if mode != "ben-fix":
        print(f"Assist mode '{mode}' is not yet supported. Use --mode ben-fix.")
        return 1

    session = AssistSession(
        mode=mode,
        steps=[AssistStep(**asdict(s)) for s in BEN_FIX_STEPS],
        timestamp=_now_utc(),
        session_id=_generate_session_id(),
    )

    print(f"\n=== Q25 Attestation Assist ({mode}) ===")
    print(f"Session: {session.session_id}")
    print(f"Mode:    {'non-interactive' if yes else 'interactive'}")
    print()

    if yes:
        print("Non-interactive mode: confirming all steps automatically.\n")

    for step in session.steps:
        ok = _confirm_step(step, yes_mode=yes)
        if not ok:
            print(f"\n  \033[93mStep '{step.title}' skipped.\033[0m")
            step.confirmed = False

    session.completed = session.all_confirmed
    session.timestamp = _now_utc()

    log = {
        "session_id": session.session_id,
        "mode": session.mode,
        "timestamp": session.timestamp,
        "completed": session.completed,
        "confirmed_count": session.confirmed_count,
        "total_steps": len(session.steps),
        "steps": [asdict(s) for s in session.steps],
    }
    _log_path(session.session_id).write_text(
        json.dumps(log, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"\n  Steps confirmed: {session.confirmed_count}/{len(session.steps)}")
    if session.completed:
        print("  \033[92mAll steps confirmed. Assist session complete.\033[0m")
    else:
        print("  \033[93mSome steps were not confirmed. Review and re-run if needed.\033[0m")
    print(f"  Log saved to: {_log_path(session.session_id)}")
    print()

    return 0
