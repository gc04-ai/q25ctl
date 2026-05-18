# q25-provisioner Full Project Plan + Handoff Pack

Use this as the single source of truth for implementation and handoff.

## Goal
Build a cross-platform Python CLI (`q25ctl`) for Zinwa Q25/Q20 first-boot provisioning, with resumable state, dry-run safety, and milestone-gated delivery.

## Global Guardrails (all milestones)
- Implement only the active milestone.
- Keep Linux/macOS/Windows support.
- Detect WSL and warn about USB-mode flakiness.
- Destructive actions require explicit typed confirmation.
- Preserve global `--dry-run` behavior.
- Persist resumable state in `.q25ctl/state.json`.
- Best-effort diagnostic capture where appropriate.
- No firmware/APK redistribution in repo.
- No private keys, bypass bundles, or shady artifacts.
- IMEI support is factory-defect remediation only (no generation/cloning).

## Milestones (M1–M7)

### M1 Foundation
Scope:
1) Repo scaffold  
2) `pyproject.toml` + `q25ctl` entrypoint  
3) `q25ctl doctor`  
4) `q25ctl wait-for-adb`  
5) `q25ctl baseline capture`  
6) Persistent `.q25ctl/state.json`  
7) Docs + references skeleton  
8) `.gitignore` for firmware/APKs/logs/dumps/records/personal identifiers  
9) Unit tests for state + runner dry-run

Out of scope:
- IMEI write/remediation implementation (placeholder only)
- RCS provisioning implementation (placeholder only)
- Destructive mutation flows

### M2 OTA / Reset / Unlock / Root
Scope:
- `ota prepare`, `ota verify`
- `factory-reset` (typed confirmation)
- bootloader unlock flow with manual checkpoints
- `root prepare`, `root flash`, `root verify`

Requirements:
- No silent destructive ops
- Resume-safe state transitions across reboot/wipe
- Dry-run transcript matches real intent

### M3 Keyboard Firmware Assist
Scope:
- keyboard firmware assist command(s)
- file validation
- clear manual instructions
- optional mounted-drive detection (best effort)

### M4 IMEI Factory-Defect Remediation
Scope:
- `imei check`
- `imei remediate` (factory-defect-only path)
- validation, masking, typed confirmation, audit-friendly logs

Hard boundaries:
- No IMEI generation
- No donor/cloning behavior
- No hidden writes

### M5 Google Messages / RCS
Scope:
- `rcs provision --phone-number ...`
- `rcs verify`
- optional carrier-services assist (without APK redistribution)

Requirements:
- user-supplied number only
- clear reset/retry warnings
- resumable state updates

### M6 Daily Driver + Android Auto
Scope:
- `google verify`
- `daily-driver apply`
- `android-auto verify`
- support-bundle collection

### M7 Optional Integrity Audit
Scope:
- `integrity audit` report-only flow (best effort)

Requirements:
- no guarantees on Strong Integrity/Wallet/work apps
- no bypass claims

## Cheap-Model Execution Protocol (every milestone)
1) Implement only milestone N.  
2) Keep future milestones as placeholders.  
3) Run tests + CLI help/smoke checks.  
4) Return checkpoint packet and STOP.

Checkpoint packet must include:
- files changed
- commands run + outputs
- dry-run transcript
- risks/open questions

## Reusable Prompt Template (copy/paste to cheap model)
Implement Milestone <N> only for q25-provisioner.

Read first:
- q25-provisioner-codex-handoff.md
- q25-provisioner-codex-handoff_update.md
- full-project.md
- codex-review-planning.md (if present)

If Notion references are inaccessible/login-walled, do not guess. Ask for MHT/Markdown/HTML exports and continue from local exports.

Rules:
- Keep work strictly within Milestone <N> scope.
- Preserve cross-platform behavior and dry-run support.
- Gate destructive operations behind explicit typed confirmations.
- Keep state resumable via .q25ctl/state.json.

Before finishing:
- run tests
- run CLI help/smoke checks for new commands
- provide dry-run transcript for new behavior

STOP and return:
1) files changed
2) commands/tests + outputs
3) dry-run transcript
4) risks/open questions
Then wait for QA approval.

## Milestone-Specific Addendum Prompts

M1 addendum:
Implement Milestone 1 only:
- repo scaffold
- pyproject.toml with q25ctl entry
- q25ctl doctor
- q25ctl wait-for-adb
- q25ctl baseline capture
- persistent .q25ctl/state.json
- docs/references skeleton
- strict .gitignore
- tests for state + runner dry-run
Do NOT implement IMEI/RCS beyond placeholders. Use argparse and readable Python.

M2 addendum:
Implement Milestone 2 only:
- ota prepare/verify
- factory-reset with typed confirmation
- bootloader unlock flow with manual checkpoints
- root prepare/flash/verify
No silent destructive actions. Keep dry-run faithful. Preserve resumable state transitions.

M3 addendum:
Implement Milestone 3 only:
- keyboard firmware assist
- file validation
- clear manual operator instructions
- optional mounted-drive detection (best effort)

M4 addendum:
Implement Milestone 4 only:
- imei check
- imei remediate (factory-defect-only)
- strict validation + masking + typed confirmations
Hard stop: no IMEI generation or cloning behavior.

M5 addendum:
Implement Milestone 5 only:
- rcs provision
- rcs verify
- safe first-boot sequencing and warnings
No APK redistribution.

M6 addendum:
Implement Milestone 6 only:
- google verify
- daily-driver apply
- android-auto verify
- support bundle collection

M7 addendum:
Implement Milestone 7 only:
- integrity audit report-only flow
- realistic best-effort output
No bypass claims. No guaranteed Strong Integrity outcomes.

## QA Checklist (run every milestone)
- `python3 -m pytest -v`
- `python3 q25ctl.py --help`
- `python3 q25ctl.py <new-command> --help`
- attach dry-run transcript
- attach state transition sample
If any check fails, fix before moving to next milestone.

## Discord Post (whole project)
Hey all — I’m building q25-provisioner for Zinwa Q25/Q20 as a staged, safety-first CLI workflow.

Goal: take a fresh Q25 from out-of-box to daily-driver-ready with reproducible steps, resumable state, and fewer manual mistakes.

Roadmap:
- M1 foundation (CLI scaffold + doctor/wait-for-adb/baseline/state/tests)
- M2 OTA/unlock/root core flow
- M3 keyboard firmware assist
- M4 gated IMEI factory-defect remediation
- M5 first-boot Google Messages/RCS provisioning
- M6 Google stack + Android Auto checks
- M7 optional integrity/work-app audit (best effort)

Guardrails: cross-platform Python CLI, dry-run support, explicit confirmations for destructive actions, no firmware/APK redistribution, no bypass bundles.
