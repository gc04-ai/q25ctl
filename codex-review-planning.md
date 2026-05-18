# q25-provisioner — Milestone 1 Implementation Blueprint (Codex Review Planning)

## Purpose
This document is the implementation blueprint for a cheaper coding model to execute **Milestone 1 only** for `q25-provisioner`.

Scope is intentionally strict: scaffold + safe host tooling only.

---

## First-turn instruction for the cheaper model
Use this exact startup behavior in its first turn:

1. Read `q25-provisioner-codex-handoff.md` fully before coding.
2. Read `q25-provisioner-codex-handoff_update.md` and treat it as same-baseline unless conflicts are found.
3. Create and populate a **`references/`** folder with placeholders and instructions for source material.
4. Attempt to fetch the Notion links only if needed; if inaccessible/login-walled/incomplete, **ask the user for MHT/Markdown exports** instead of guessing.
5. Implement **Milestone 1 only**.
6. Do not implement IMEI writing or RCS provisioning logic.

Suggested wording for user ask if links fail:

> “I couldn’t reliably fetch the Notion pages. Please provide MHT/Markdown/HTML exports for the referenced tutorials (or copy them into `references/`) so I can proceed without guessing.”

---

## Milestone 1 boundaries (hard stop)
Implement only:

1. Repository structure scaffold.
2. `pyproject.toml` with `q25ctl` CLI entry point.
3. `q25ctl doctor`.
4. `q25ctl wait-for-adb`.
5. `q25ctl baseline capture`.
6. Persistent state under `.q25ctl/state.json`.
7. Docs skeleton and reference links.
8. `.gitignore` excludes firmware/APKs/local logs/dumps/records/identifiers.
9. Unit tests for state handling and command-runner dry-run behavior.

Do not implement yet:
- IMEI remediation write path.
- RCS provisioning.
- Root flash or destructive phone identity actions.

You may scaffold command modules for future milestones, but keep them as placeholders.

---

## Target repository layout (Milestone 1)

```text
.
├── README.md
├── pyproject.toml
├── q25ctl.py
├── .gitignore
├── q25ctl/
│   ├── __init__.py
│   ├── cli.py
│   ├── runner.py
│   ├── logging_utils.py
│   ├── host.py
│   ├── state.py
│   ├── adb.py
│   ├── fastboot.py
│   ├── doctor.py
│   ├── baseline.py
│   ├── placeholders.py
│   └── types.py
├── docs/
│   ├── 00-host-setup.md
│   ├── 01-reference-links.md
│   ├── 02-ota.md
│   ├── 03-unlock-bootloader.md
│   ├── 04-root-kernelsu.md
│   ├── 05-keyboard-firmware.md
│   ├── 06-imei-factory-remediation.md
│   ├── 07-rcs-google-messages.md
│   ├── 08-android-auto-daily-driver.md
│   ├── 09-play-integrity-wallet-workapps.md
│   └── troubleshooting.md
├── references/
│   ├── README.md
│   ├── links.md
│   └── expected-exports.md
├── apks/
│   └── README.md
├── firmware/
│   └── README.md
└── tests/
    ├── test_state.py
    ├── test_runner_dry_run.py
    ├── test_host_detection.py
    └── test_wait_for_adb_parse.py
```

Runtime local (gitignored):

```text
.q25ctl/
├── state.json
├── logs/
├── backups/
├── artifacts/
└── records/
```

---

## Technical architecture (simple + boring)

### CLI framework
- Use **stdlib `argparse`**.
- Keep command registration centralized in `q25ctl/cli.py`.

### Execution abstraction
- All shell command execution goes through one wrapper in `runner.py`.
- No direct `subprocess.run` outside runner.

### Device abstraction
- `adb.py`: thin wrappers like `adb([...])`, `adb_shell(str)`.
- `fastboot.py`: minimal wrappers for `doctor` checks.

### State abstraction
- `state.py` manages:
  - default schema,
  - load/create,
  - stage updates,
  - atomic save,
  - status enum validation.

### Logging
- `logging_utils.py` sets console + optional file logger under `.q25ctl/logs/`.

---

## File-by-file blueprint

## 1) `pyproject.toml`

Include:
- project metadata
- python requirement (recommended `>=3.11`)
- optional `dev` dependencies (`pytest`)
- console entry point:

```toml
[project.scripts]
q25ctl = "q25ctl.cli:main"
```

---

## 2) `q25ctl.py`
Small shim:
- imports and calls `q25ctl.cli.main()`
- supports `python q25ctl.py ...`

---

## 3) `q25ctl/types.py`
Define basic dataclasses / TypedDicts:
- `RunnerResult`
- `DoctorCheckResult`
- constants for stage statuses:
  - `pending`, `running`, `complete`, `skipped`, `failed`, `requires_user_action`

---

## 4) `q25ctl/runner.py`
Implement:

- `class CommandRunner` with ctor flags:
  - `dry_run: bool = False`
  - `verbose: bool = False`
  - `default_timeout: int = 60`
- `run(cmd: list[str], *, timeout=None, check=True, capture_output=True, text=True, best_effort=False) -> RunnerResult`

Behavior:
- In `dry_run`, do not execute; return success-ish stub with command echo.
- On real run:
  - use `subprocess.run`
  - capture stdout/stderr
  - raise custom error if `check=True` and return code non-zero
  - if `best_effort=True`, never raise; return failed result
- log command + result

Define custom exception:
- `class CommandExecutionError(RuntimeError)`

---

## 5) `q25ctl/host.py`
Functions:
- `detect_host_os() -> str`  (`linux`, `darwin`, `windows`, `unknown`)
- `is_wsl() -> bool`
- `which_binary(name: str) -> str | None`
- `collect_host_summary() -> dict`

WSL detection heuristic:
- check `/proc/version` contains `microsoft` OR env markers (`WSL_DISTRO_NAME`)

---

## 6) `q25ctl/state.py`

Define `ProvisionState` class:

- classmethod `load(path: Path) -> ProvisionState`
  - if missing: initialize defaults and save
- `save() -> None` (atomic write)
- `set_stage(name: str, status: str, note: str | None = None)`
- `set_host_info(...)`
- `set_device_info(...)`
- `next_action() -> str`

Default schema should include at least:
- `schemaVersion: 1`
- host/device sections
- stage map including `doctor`, `baseline_before_ota` and future placeholders
- artifacts map placeholders

Validation:
- reject unknown stage statuses
- preserve forward compatibility fields when possible

Path:
- default state file at `.q25ctl/state.json`

---

## 7) `q25ctl/adb.py`

Functions:
- `adb(runner, args: list[str], **kwargs)`
- `adb_shell(runner, cmd: str, *, root=False, **kwargs)`
- `list_devices(runner) -> list[tuple[serial, status]]`
- `is_authorized_device_present(runner) -> bool`
- `wait_for_authorized_device(runner, timeout_sec=180, poll_interval=2) -> str | None`
- `getprop(runner, name: str) -> str`

Parser for `adb devices` output must handle:
- `device`
- `unauthorized`
- `offline`
- blank/no devices

---

## 8) `q25ctl/fastboot.py`
Minimal wrappers needed for `doctor`:
- binary presence and version check
- avoid milestone-2 behavior

---

## 9) `q25ctl/doctor.py`
Implement read-only health checks:

Checks:
- host OS
- WSL warning
- `adb` presence + version
- `fastboot` presence + version
- `adb devices`
- if authorized device exists, query:
  - `ro.product.model`
  - `ro.product.manufacturer`
  - `ro.build.display.id`
  - `ro.build.version.release`
  - battery snapshot (`dumpsys battery` best-effort)
  - root check (`su -c id` best-effort)

Output:
- clear PASS/WARN/FAIL lines
- no side effects on device

State updates:
- write host and discovered device info
- set stage `doctor` to `complete` if minimum checks pass, else `failed`

---

## 10) `q25ctl/baseline.py`
Implement `baseline capture`:

- create timestamped folder under `.q25ctl/backups/YYYYmmdd-HHMMSS/`
- run command list (best-effort each):
  - `adb shell getprop`
  - `adb shell pm list packages`
  - `adb shell pm list packages -f`
  - `adb shell pm list features`
  - `adb shell settings list global`
  - `adb shell settings list secure`
  - `adb shell settings list system`
  - `adb shell ls -al /dev/block/by-name`
  - `adb shell cat /proc/partitions`
  - `adb shell mount`
  - `adb shell wm size`
  - `adb shell wm density`
  - `adb shell dumpsys display`
  - `adb shell dumpsys battery`
  - `adb shell dumpsys telephony.registry`
  - `adb shell dumpsys iphonesubinfo`
  - `adb shell dumpsys usb`
  - `adb shell dumpsys bluetooth_manager`
  - `adb shell dumpsys location`

Write each command output to separate text files.
Create a simple `manifest.json` with success/failure per command.

State:
- update artifact path for baseline capture
- set stage `baseline_before_ota` complete/failed (threshold-based; suggest complete if majority succeed and adb available)

Privacy note:
- raw dumps remain local and gitignored.

---

## 11) `q25ctl/placeholders.py`
Add stub handlers for future commands (`ota`, `bootloader`, `root`, `keyboard`, `imei`, `rcs`, etc.):
- print: “Not implemented in Milestone 1.”
- return non-zero exit code or clean warning (choose one and document).

---

## 12) `q25ctl/cli.py`

Structure:
- global flags: `--dry-run`, `--verbose`, `--state-path`
- commands:
  - `doctor`
  - `wait-for-adb`
  - `baseline capture`
  - placeholder groups for future milestones

`wait-for-adb` behavior:
- poll authorized device until timeout
- print explicit manual prerequisites:
  1. Skip Google account
  2. Enable Developer options
  3. Enable OEM unlocking
  4. Enable USB debugging
  5. Approve adb trust dialog

State updates:
- set a stage marker when device authorization is achieved (can use `baseline_before_ota` precheck note or add `adb_ready` stage)

---

## 13) `.gitignore`
Must include, at minimum:

```gitignore
# Runtime
.q25ctl/
local/
records/

# Firmware and APK payloads
firmware/*
!firmware/README.md
apks/*.apk

# Logs and dumps
*.log
*.tmp
*.bak
*dump*
*bugreport*

# Personal/device identifiers
*imei*
*serial*
*android_id*

# Python
__pycache__/
*.pyc
.pytest_cache/
.venv/
```

Tune patterns carefully to avoid hiding source files.

---

## 14) Docs skeleton

Minimum content approach:
- `docs/01-reference-links.md` should centralize all required links from handoff.
- each other doc can be a short scaffold with:
  - status (planned/in-progress)
  - intended command(s)
  - manual checkpoints

`references/README.md` should explain:
- what to place there (MHT/HTML/Markdown exports)
- that this directory is source-of-truth fallback when Notion access fails

`references/expected-exports.md` should list:
- Unlock Bootloader
- Root
- Change IMEI
- OTA Update
- Update Keyboard Firmware

---

## 15) `README.md` (Milestone 1 version)
Include:
- project purpose
- current milestone scope
- supported hosts (Linux/macOS/Windows + WSL warning)
- prerequisites (`adb`, `fastboot`, Python)
- quickstart:
  - install
  - `q25ctl doctor`
  - `q25ctl wait-for-adb`
  - `q25ctl baseline capture`
- explicit “not implemented yet” section for IMEI/RCS/root flows

---

## Testing blueprint (required)

Use `pytest`.

### `tests/test_state.py`
Cases:
1. missing state file creates defaults
2. save/load roundtrip preserves values
3. invalid stage status raises error
4. `next_action()` returns meaningful pending step

### `tests/test_runner_dry_run.py`
Cases:
1. dry-run does not call subprocess
2. returned result includes command preview
3. best-effort failure does not raise
4. checked failure raises `CommandExecutionError`

### `tests/test_host_detection.py`
Cases:
1. WSL detection from env marker
2. WSL detection from mocked `/proc/version`
3. binary resolution returns None when absent

### `tests/test_wait_for_adb_parse.py`
Cases:
1. authorized device recognized
2. unauthorized device not accepted
3. offline device not accepted
4. multiple devices parse robustly

---

## Suggested implementation order (for cheaper model)

1. `pyproject.toml`, package skeleton, CLI wiring.
2. `runner.py` + tests.
3. `state.py` + tests.
4. `host.py` + tests.
5. `adb.py` parse/wait + tests.
6. `doctor.py`.
7. `baseline.py`.
8. docs + references folder + `.gitignore`.
9. final polish of README.

This order minimizes rework and keeps tests green early.

---

## Quality gates before merging Milestone 1

Must pass:
- `pytest`
- `q25ctl --help`
- `q25ctl doctor --help`
- `q25ctl baseline capture --help`

Manual sanity:
- run `q25ctl doctor` on machine without `adb` to verify clear errors/warnings.
- run `q25ctl --dry-run baseline capture` to verify no device mutation.

---

## Non-goals / safety reminders

- No IMEI write automation yet.
- No RCS destructive resets yet.
- No bootloader/root flashing in milestone 1.
- Do not commit firmware images/APKs/logs/device dumps.
- Prefer clear, explicit, boring code over abstraction-heavy patterns.

---

## Hand-off completion criteria

The cheaper model is done when:
1. Milestone 1 files exist with working command scaffolding.
2. Unit tests for state + dry-run runner are present and passing.
3. `references/` folder is created and populated with clear fetch/export instructions.
4. If Notion pages are inaccessible, it explicitly asks user for MHT/Markdown exports.
5. No Milestone 2+ behavior was implemented beyond placeholders.
