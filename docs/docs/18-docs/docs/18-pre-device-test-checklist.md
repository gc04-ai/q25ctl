# Pre-Device Emulator Test Checklist

Use this checklist before physical Q25 hardware arrives. It focuses on validating tool stability, operator workflow quality, artifact integrity, and failure handling on the Android emulator.

## Scope and Goal

- **Goal:** maximize confidence in `q25ctl` workflow behavior and documentation quality before device-specific validation is possible.
- **Out of scope:** true hardware/root behavior (KernelSU modules, keybox-backed attestation, radio/IMEI, boot image lifecycle).

## Session Metadata (fill every run)

- Date (UTC):
- Operator:
- Host OS:
- AVD name:
- AVD image:
- Branch:
- Commit SHA:

## Preconditions

- Emulator boots and is visible in `adb devices`.
- Required host tools installed (`adb`, `fastboot`, emulator binary, JDK).
- Working tree clean (or intentionally dirty with noted reason).
- Previous `.q25ctl/` artifacts preserved or archived for diffing.

## Tier-1 Smoke Matrix (run every session)

Run the full sequence in order and record status + notes.

1. `q25ctl doctor`
2. `q25ctl wait-for-adb`
3. `q25ctl baseline capture`
4. `q25ctl identity detect`
5. `q25ctl identity verify`
6. `q25ctl attestation verify --mode baseline`
7. `q25ctl attestation verify --mode ben-fix`
8. `q25ctl attestation assist --mode ben-fix --yes`

### Expected Emulator Pattern

- Commands complete without crashes.
- Identity/attestation gate failures are acceptable when tied to emulator-vs-device deltas.
- Remediation text should be specific and actionable.

## Manual Operator UX Pass (click-through)

Perform at least one manual pass of guided steps in emulator UI and capture any friction.

- Open Tricky Store flow (or equivalent target UI)
- Package selection flow
- Keystore selection flow
- Security patch date flow
- PIF refresh flow
- Play Store debug menu flow
- Key attestation / root detector app flow (if apps installed)

For each step, note:

- Was instruction text unambiguous?
- Did labels match what was on screen?
- Any missing prerequisite or ordering issue?
- Any step that should branch based on emulator limitations?

## Fault Injection Matrix (run at least one per session)

Choose one scenario each session and verify graceful handling:

- `adb` unavailable / bad path
- Device disconnects during command
- Corrupted `.q25ctl/state.json`
- Missing prior artifact referenced by follow-up command
- Re-running command sequence for idempotence

Record:

- Trigger method
- Expected behavior
- Actual behavior
- Exit code
- User-facing remediation quality

## Artifact Integrity Review

After each run, verify:

- New session artifacts created under `.q25ctl/`
- Timestamp/order consistency across logs, backups, and attestation outputs
- JSON outputs parse cleanly
- Stage transitions in `state.json` align with executed commands
- No silent partial writes

## Documentation Consistency Checks

- Update run doc with **actual** commit SHA used.
- Ensure host tool versions reflect current environment.
- Keep emulator-vs-device limitations explicit.
- Link exact artifact paths used as evidence.

## Ready-for-Device Gate (pre-arrival)

Mark **READY** only when all are true:

- Smoke matrix stable across at least 3 separate emulator sessions
- At least 3 distinct fault-injection scenarios validated
- Manual UX instructions refined from operator feedback
- Artifact/state outputs remain consistent and reviewable
- No crash-level defects open in core command path

## Hand-off Notes Template

- What improved this session:
- Known emulator-only failures observed:
- New risks discovered:
- Recommended first 5 tests on physical device:
- Blockers before device day:
