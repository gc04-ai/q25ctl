# Q25 Provisioner Test Plan: Emulator vs Real Device

## Purpose

This plan defines a practical, high-confidence testing strategy for `q25ctl` that balances:

- fast iteration in local/CI environments, and
- mandatory real-hardware validation for device-specific operations.

It is specifically designed for Zinwa Q25/Q20 workflows that include OTA, bootloader transitions, root patch/flash, identity normalization, attestation flows, and manual/operator checkpoints.

---

## Key principle

Use **three tiers** of testing:

1. **Tier 0: Pure host/unit tests** (no Android target)
2. **Tier 1: Android emulator smoke/integration tests** (non-destructive, generic Android behavior)
3. **Tier 2: Real Q25/Q20 hardware validation** (all critical milestones and release gates)

A change can pass Tier 0 and Tier 1 and still be **not releasable** until Tier 2 passes.

---

## Why emulator is not enough for this project

The project’s critical workflows depend on real hardware behavior that AVD/emulator cannot faithfully reproduce:

- Q25 firmware/OTA package compatibility and on-device updater behavior
- physical bootloader confirmation steps and USB mode transitions
- MediaTek/Q25-specific boot and slot behavior
- KernelSU Next patch/flash workflow matching exact installed firmware
- keyboard firmware secret menu / USB mass-storage behavior
- attestation stack behavior tied to real device properties and root module state

Therefore, emulator testing is useful for confidence in CLI behavior and non-destructive command flow, but not as a substitute for hardware signoff.

---

## Scope matrix by command family

| Command/Area | Tier 0 (Unit) | Tier 1 (Emulator) | Tier 2 (Real Q25) | Notes |
|---|---:|---:|---:|---|
| `q25ctl --help`, command parsing | ✅ | ✅ | ✅ | Keep CLI UX stable |
| State machine / resume logic | ✅ | ✅ | ✅ | Validate persistence and stage transitions |
| `doctor`, host tool detection | ✅ | ✅ | ✅ | Real USB auth only in Tier 2 |
| `wait-for-adb` behavior | ✅ (mock) | ✅ | ✅ | Real cable/device issues only Tier 2 |
| `baseline capture` parsers | ✅ | ✅ | ✅ | Q25-specific props verified Tier 2 |
| OTA prepare/verify | ✅ (dry-run + validation) | ⚠️ limited | ✅ required | OTA apply flow is hardware/UI specific |
| Factory reset / unlock gates | ✅ | ⚠️ partial | ✅ required | Physical confirmations + wipes |
| Root prepare/flash/verify | ✅ | ❌ | ✅ required | Boot image must match real firmware |
| Keyboard firmware assist | ✅ | ❌ | ✅ required | Secret menu and USB-drive behavior |
| Identity apply/verify/report | ✅ | ✅ (basic props) | ✅ required | Q25 profile correctness on hardware |
| IMEI remediation guardrails | ✅ | ❌ | ✅ required | Legal/safety and vendor UI path |
| Attestation deploy/assist/verify/harden | ✅ | ⚠️ partial | ✅ required | Module behavior + Play cert on device |
| RCS/Google/Android Auto verify | ✅ (logic only) | ❌ | ✅ required | Carrier/services are real-world only |

Legend:
- ✅ supported and required
- ⚠️ possible but limited confidence
- ❌ not meaningful/unsupported

---

## Tier 0: Host-only (unit + dry-run) plan

## Objectives

- Catch regressions quickly for all code paths that do not require a live device.
- Enforce command contracts, exit codes, and safety gates.
- Validate deterministic behavior for state and reports.

## Environment

- Python 3.11+
- repo checked out
- no Android tools/device required for most tests

## Execution checklist

1. **Static command surface checks**
   - Verify every command and subcommand help output exits successfully.
   - Confirm required flags are enforced (`--mode`, `--keybox`, confirmations, etc.).

2. **Unit tests**
   - Run full suite: `pytest -q`
   - Keep targeted suites for rapid iteration:
     - `tests/test_attestation_*.py`
     - `tests/test_identity.py`
     - `tests/test_cli*.py`

3. **Dry-run transcript checks**
   - For destructive or device-writing commands, run dry-run and confirm:
     - no unexpected hard failures
     - expected stage/state updates
     - operator-facing remediation text present

4. **State compatibility checks**
   - Create a state file from current branch.
   - Re-run commands idempotently and ensure stable behavior.

## Minimum pass criteria (Tier 0)

- `pytest -q` passes.
- No command has regressed help/argument parsing.
- No destructive command bypasses confirmation gates.
- Dry-run for milestone-critical commands remains operational.

---

## Tier 1: Emulator smoke plan (optional but useful)

## Objectives

- Validate ADB transport assumptions and best-effort shell parsing against a real Android userspace (without Q25-specific expectations).
- Catch brittle parsing/timeout issues not visible in pure mocks.

## Suggested setup

1. Install Android SDK platform-tools and emulator.
2. Create a standard AVD (recent API level).
3. Boot emulator and verify:
   - `adb devices` shows authorized target.
   - `adb shell getprop` works.

## What to test on emulator

1. **Connectivity and baseline commands**
   - `q25ctl doctor`
   - `q25ctl wait-for-adb`
   - `q25ctl baseline capture`

2. **Non-destructive verifications**
   - `q25ctl identity detect`
   - `q25ctl identity verify` (expect possible failures due to non-Q25 props; focus on graceful reporting)
   - `q25ctl attestation verify --mode baseline|ben-fix` (expect SOFT/HARD fail but require actionable output, no crashes)

3. **Assist/checklist UX**
   - `q25ctl attestation assist --mode ben-fix --yes`
   - ensure logs/checkpoints are persisted

4. **Dry-run destructive commands**
   - `q25ctl --dry-run ...` for unlock/flash/harden pathways

## What NOT to do on emulator

- Do not treat OTA/root/attestation success as representative.
- Do not attempt Q25 firmware flashing to emulator.
- Do not make release decisions from emulator-only results.

## Minimum pass criteria (Tier 1)

- No unexpected crashes with live ADB responses.
- Clear, actionable diagnostics for non-applicable checks.
- Log/state artifacts generated as expected.

---

## Tier 2: Real-device validation (release-gating)

## Objectives

- Prove end-to-end operability on the actual hardware target.
- Validate all high-risk, device-specific operations and checkpoints.

## Required hardware

- Zinwa Q25/Q20 test device (dedicated test unit recommended)
- reliable USB cable + host ports
- host with `adb` and `fastboot`
- matching firmware artifacts (OTA + boot image)

## Pre-flight requirements

- Backup any needed test data from device.
- Confirm artifact provenance and checksums.
- Confirm operator understands destructive steps.
- Start fresh run state file for traceability.

## End-to-end validation sequence

1. **Stage 00: host/device doctor**
   - run doctor, confirm tools and authorization
2. **Baseline capture**
   - collect initial state
3. **OTA path**
   - prepare, manual apply, verify
4. **Reset + unlock path**
   - typed confirmations and physical confirm gates
5. **Root path**
   - prepare, patch on-device with KernelSU Next, flash matched boot, verify root
6. **Identity path**
   - detect, apply, reboot, verify, report
7. **Attestation path**
   - deploy (baseline then ben-fix if needed), assist checklist, verify, optional harden + re-verify
8. **Optional keyboard firmware path**
   - execute manual checklist and confirm post-reboot behavior
9. **Optional IMEI remediation path (affected devices only)**
   - strict gate flow and masked logging
10. **RCS/Google/AA checks**
    - provision and verify with clear evidence capture

## Evidence to capture for each run

- command transcript (timestamped)
- generated state file snapshots per stage
- produced reports/logs (identity + attestation + verification)
- manual checkpoint notes (what was confirmed physically)
- failures, remediations attempted, final disposition

## Minimum pass criteria (Tier 2)

- No safety-gate bypasses.
- All required stage outcomes either pass or fail with explicit, reproducible remediation.
- At least one complete “golden path” run on target hardware for release candidate.

---

## Regression cadence

## On every PR

- Tier 0 required.
- Tier 1 recommended for changes touching ADB parsing/transport/timeout handling.

## On milestone completion

- Tier 0 + Tier 1 + targeted Tier 2 slice for changed areas.

## Before release tags

- Full Tier 2 golden-path run on real Q25/Q20.
- If risky areas changed (root/identity/attestation), run at least one additional confirmation pass.

---

## Failure triage guide

## If Tier 0 fails

- Treat as code regression first.
- Add/adjust unit tests before touching device.

## If Tier 1 fails but Tier 0 passes

- Investigate ADB/session assumptions, parser brittleness, timeout tuning.
- Re-run same commands on hardware before declaring blocker.

## If Tier 2 fails

- Classify severity:
  - **Blocker:** destructive safety issue, root/flash mismatch risk, unrecoverable state
  - **Major:** milestone objective not achievable
  - **Minor:** diagnostics clarity/UX issue with workaround
- Capture exact step, command, and observed device state.
- Add targeted regression tests in Tier 0 when possible.

---

## Suggested command bundles

## Fast local verification

```bash
pytest -q
```

## Attestation-focused loop

```bash
pytest -q tests/test_attestation_cli.py tests/test_attestation_preflight.py tests/test_attestation_deploy.py tests/test_attestation_verify.py tests/test_attestation_hardening.py
```

## Emulator smoke loop

```bash
q25ctl doctor
q25ctl wait-for-adb
q25ctl baseline capture
q25ctl identity detect
q25ctl identity verify
q25ctl attestation verify --mode baseline
q25ctl attestation verify --mode ben-fix
q25ctl attestation assist --mode ben-fix --yes
```

## Real-device golden-path skeleton

```bash
q25ctl doctor
q25ctl wait-for-adb
q25ctl baseline capture
q25ctl ota prepare
# MANUAL OTA APPLY
q25ctl ota verify
q25ctl factory-reset --confirm ERASE
# MANUAL setup + USB debug re-enable
q25ctl bootloader unlock --confirm UNLOCK
# MANUAL physical confirm + setup + ADB auth
q25ctl root prepare --boot-image ./firmware/boot.img
# MANUAL patch in KernelSU Next
q25ctl root flash --patched-boot-image ./firmware/boot_patched.img
q25ctl root verify
q25ctl identity detect
q25ctl identity apply
# MANUAL reboot
q25ctl identity verify
q25ctl identity report
q25ctl attestation deploy --mode baseline --keybox ./keybox.xml
q25ctl attestation verify --mode baseline
q25ctl attestation deploy --mode ben-fix --enable-playcurlnext
q25ctl attestation assist --mode ben-fix
q25ctl attestation verify --mode ben-fix
```

---

## Signoff template

Use this per validation run:

- **Branch/commit:**
- **Operator:**
- **Date (UTC):**
- **Test tier:** Tier 0 / Tier 1 / Tier 2
- **Environment:** host OS, tool versions, device serial/model (masked as needed)
- **Commands executed:**
- **Result summary:** pass/fail by stage
- **Evidence artifacts:** file paths
- **Known limitations:**
- **Go/No-Go recommendation:**

---

## Practical recommendation

- Treat emulator as a **speed tool**, not a release gate.
- Treat real Q25/Q20 validation as **mandatory** for any milestone that touches OTA, unlock, root, identity, attestation, keyboard firmware, IMEI remediation, or carrier-integrated behavior.
