# q25-provisioner Project Spec (Consolidated)

## 1) Executive Review of the Current Plan

The existing planning set is strong and production-oriented. It already has:
- A clear scope split into Milestones M1–M7.
- Safety guardrails for destructive operations and IMEI boundaries.
- Cross-platform expectations and WSL caveats.
- A resumability model via `.q25ctl/state.json`.
- QA checkpoints for each milestone.

### What is good
- Milestone gating is explicit and prevents scope creep.
- The risk posture is appropriate for device operations (typed confirmations, no silent destructive actions).
- The transport strategy (`adb`/`fastboot` first; SP Flash fallback only) is pragmatic.
- Legal/safety constraints around IMEI and integrity claims are documented.

### Gaps to tighten
- Define **exit criteria per milestone** more concretely (inputs, outputs, state transitions, and failure handling).
- Define a **uniform command contract** for every subcommand (return codes, dry-run expectations, logs).
- Add a **single operator runbook** that maps real-world sequence and reboot checkpoints.
- Add a **test matrix** across Linux/macOS/Windows/WSL with expected caveats.
- Add **artifact schema/versioning rules** for support bundles and baseline captures.

This document addresses those gaps and should be treated as the canonical implementation spec.

---

## 2) Product Goal

Deliver a cross-platform Python CLI (`q25ctl`) that provisions Zinwa Q25/Q20 from fresh state to daily-driver readiness using a safe, resumable, operator-assisted workflow.

Out of scope for this project:
- Custom ROM porting as primary path.
- Firmware/APK redistribution in-repo.
- Any IMEI generation/cloning/donor workflows.
- Any Play Integrity bypass or guaranteed wallet/work-app outcomes.

---

## 3) Non-Negotiable Guardrails

1. Implement milestone-by-milestone only.
2. Preserve global `--dry-run` semantics for every command.
3. Any destructive action must require explicit typed confirmation.
4. Persist resumable state to `.q25ctl/state.json` after each checkpoint.
5. Never perform hidden writes to device identity settings.
6. Keep logs audit-friendly and redact sensitive identifiers by default.
7. WSL must show explicit USB-mode transition warnings.

---

## 4) CLI Contract

## Global Flags
- `--dry-run`: print exact intended commands/actions without mutation.
- `--verbose`: print executed commands and relevant output.
- `--state-path`: override state file location.

### Return Codes (uniform)
- `0`: success
- `1`: expected operational failure (missing tools/device not authorized/timeout/validation failure)
- `2`: usage error (invalid arguments)
- `3`: safety gate refused (typed confirmation failed)
- `4`: internal error (unexpected exception)

### Logging Rules
- Human-readable console output by default.
- Structured timestamped records in `.q25ctl/logs/` (JSONL preferred) for major flows.
- Mask IMEI/serial in logs except in explicit user-confirmed remediation steps.

---

## 5) State Model

State path: `.q25ctl/state.json`

### Required top-level keys
- `schemaVersion`
- `host`
- `device`
- `stages`
- `artifacts`
- `stage_notes` (optional)

### Stage Status Enum
- `pending`
- `in_progress`
- `requires_user_action`
- `complete`
- `failed`
- `skipped`

### Core stage order
1. doctor
2. baseline_before_ota
3. ota_prepare
4. ota_verify
5. factory_reset_after_ota
6. bootloader_unlock
7. baseline_after_unlock
8. root_prepare
9. root_flash
10. root_verify
11. keyboard_firmware
12. imei_remediation
13. rcs_provision
14. google_verify
15. daily_driver
16. integrity_audit

### State update requirements
- Persist after every checkpoint boundary.
- Persist before any reboot-triggering or data-wiping operation.
- On resumed execution, detect first incomplete stage and print next action.

---

## 6) Milestone Delivery Spec

## M1 Foundation
Must include:
- Repository scaffold, packaging, and `q25ctl` entrypoint.
- `doctor`, `wait-for-adb`, `baseline capture`.
- Persistent state initialization/merge.
- docs/references skeleton.
- strict `.gitignore` for payloads/logs/sensitive data.
- unit tests for state + runner dry-run.

Must not include:
- real IMEI or RCS mutation flows.
- destructive mutation flows.

Acceptance:
- `pytest` passes.
- help output works for root command and new M1 subcommands.
- dry-run outputs command intent.

## M2 OTA / Reset / Unlock / Root
Must include:
- `ota prepare`, `ota verify`.
- `factory-reset` typed confirmation gate.
- bootloader unlock flow with manual physical checkpoints.
- root prepare/flash/verify path with firmware-match checks.

Acceptance:
- no silent destructive behavior.
- reboot/wipe-safe state transitions.
- root verify using `adb shell su -c id`.

## M3 Keyboard Firmware Assist
Must include:
- firmware file validation.
- explicit manual steps and reboot reminder.
- optional mounted-drive detection (best effort).

## M4 IMEI Factory-Defect Remediation
Must include:
- gated `imei check` and `imei remediate` path only.
- strict typed confirmations and masking.

Hard stop:
- no generation/cloning/donor logic.

## M5 RCS Provisioning
Must include:
- `rcs provision --phone-number` and `rcs verify`.
- clear destructive-reset warnings and retry paths.

## M6 Daily Driver / Android Auto
Must include:
- `google verify`, `daily-driver apply`, `android-auto verify`.
- support bundle collector.

## M7 Integrity Audit (Optional)
Must include:
- report-only audit mode.
- explicit best-effort and no-guarantee language.

---

## 7) Operator Run Sequence (Golden Path)

1. `q25ctl doctor`
2. `q25ctl wait-for-adb`
3. `q25ctl baseline capture`
4. `q25ctl ota prepare` -> manual OTA local update on phone
5. `q25ctl ota verify`
6. `q25ctl factory-reset` (confirmed)
7. Re-enable developer options + USB debugging
8. `q25ctl bootloader unlock` (manual volume confirmation)
9. Minimal setup + re-authorize ADB
10. `q25ctl baseline capture` (post-unlock variant)
11. `q25ctl root prepare`
12. Patch boot image via KernelSU Next on-device
13. `q25ctl root flash`
14. `q25ctl root verify`
15. `q25ctl keyboard` (assist)
16. Optional gated `q25ctl imei remediate`
17. `q25ctl rcs provision`
18. `q25ctl google verify`
19. `q25ctl daily-driver`
20. Optional `q25ctl integrity audit`

---

## 8) Test & QA Matrix

For each milestone:
- Unit tests for changed modules.
- CLI help/smoke tests for new commands.
- At least one dry-run transcript showing intended actions.
- At least one state transition sample before/after.

Platforms:
- Linux: primary
- macOS: primary
- Windows: primary
- WSL2: best-effort (documented USB reattach caveats)

---

## 9) Documentation Requirements

Each milestone must produce a checkpoint packet containing:
1. files changed
2. commands run + output summary
3. dry-run transcript
4. risks/open questions

All operator-facing docs should prioritize:
- exact command lines
- manual checkpoint prompts
- expected output examples
- safe rollback/recovery guidance

---

## 10) Open Risks to Track

- Device/firmware variance across batches may alter OTA/root behavior.
- A/B slot handling must be validated on hardware before fully automated flashing logic.
- WSL transport instability during USB mode changes.
- RCS behavior may vary by carrier/region and requires explicit expectation-setting.

---

## 11) Definition of Done (Project-Level)

Project is complete when:
- M1–M7 are implemented per scope without cross-milestone leakage.
- All destructive steps are confirmation-gated and resume-safe.
- Documentation includes reproducible operator runbook + troubleshooting.
- No policy violations on IMEI handling or integrity-bypass claims.
- Representative validation completed on Linux + at least one of macOS/Windows, with WSL caveats documented.
