# KSU First-Boot Identity Normalization Plan (Deepseek Execution Guide)

## Purpose

This document converts the recent deep artifact analysis into a concrete implementation plan for the **first-boot KernelSU patcher**. The goal is to replace ad-hoc manual ADB patching with a deterministic, profile-based, testable workflow.

This is designed as an execution guide that Deepseek can run with directly.

---

## Why the approach is changing

The latest artifact inspection indicates the core issue is not a single app bug, but a broader identity/classification mismatch in stock firmware:

- Partition/runtime fingerprint points to `Xelex10_Ultra` tablet identity.
- OTA metadata identity is a different fingerprint group (`Xelex/Q25/Q25:14/...`).
- `ro.build.characteristics` indicates non-phone defaults.
- Attestation identity fields are empty.
- Vendor/system SDK split (31 vs 34) introduces additional integrity risk.

**Implication:** The first-boot patcher must be an identity normalization pipeline with verification and staged escalation, not a one-shot prop tweak.

---

## Strategy decision (current)

### Keep as base
- Keep Zinwa-shipped stock firmware as the base platform.

### Change workflow
- Move from manual ADB sequences to a **versioned KernelSU module + orchestrator**.
- Make first boot run an auditable apply/reset/verify pipeline.

### Do not do yet
- Do **not** jump straight to a full custom ROM unless staged systemless profiles fail under controlled testing.

---

## Target outcomes

1. Device advertises as **phone-class** by default.
2. Google registration state is reset cleanly after identity changes.
3. RCS and Google Messages behavior are tested from fresh state.
4. Escalation to Moto G72 spoof profile is controlled and reversible.
5. Every run emits machine-readable and human-readable audit output.

---

## High-level architecture

Implement the first-boot patcher as five phases:

1. **Detect**
2. **Apply profile**
3. **Registration sanitize**
4. **Verify after reboot**
5. **Escalate (if required)**

### Phase 1 — Detect

Collect baseline before changing anything:

- `getprop` snapshot (full and filtered)
- Current feature XML state (tablet/telephony flags)
- Security patch date
- SDK split indicators (system vs vendor props)
- Active profile marker (if previously applied)

Write outputs to:

- `/data/local/tmp/q25_identity/baseline.props.txt`
- `/data/local/tmp/q25_identity/baseline.summary.json`

### Phase 2 — Apply profile

Profiles must be explicit and versioned:

- `minimal_phone` (default)
- `moto_g72` (first escalation)
- `pixel7_panther_fallback` (last resort)

Apply via systemless KernelSU module content (`system.prop`, `service.sh`, permissions XML).

### Phase 3 — Registration sanitize

After profile apply, clear stale Google registration state before testing:

- reset secure `android_id`
- clear GMS, GSF, Messages, Carrier Services, Play Store (policy-driven)
- reboot

This step is mandatory for clean test validity.

### Phase 4 — Verify after reboot

Post-reboot verification must confirm:

- Effective profile marker
- `ro.build.characteristics=phone`
- tablet feature unavailable and telephony features present
- selected identity props applied
- evidence package created

### Phase 5 — Escalate

Escalate only when objective checks fail (e.g., RCS registration fails after clean state and proper wait period).

- `minimal_phone` → `moto_g72`
- `moto_g72` → optional full-fingerprint mode
- Pixel fallback only with explicit justification

---

## Module and tool layout

## KernelSU module path

`modules/q25_phone_identity/`

Proposed structure:

```text
modules/q25_phone_identity/
├── module.prop
├── service.sh
├── post-fs-data.sh
├── system.prop
├── system/
│   └── etc/
│       └── permissions/
│           └── q25_handset_override.xml
└── config/
    ├── profile.conf
    └── state.json
```

## Orchestrator command surface

Add or extend a controller command set (e.g., `q25ctl identity ...`):

- `q25ctl identity detect`
- `q25ctl identity apply --profile <name> [--full-fingerprint]`
- `q25ctl identity reset-google-state`
- `q25ctl identity verify`
- `q25ctl identity report`
- `q25ctl identity rollback`

---

## Detailed implementation plan

## Milestone 0 — Safety + rollback (must-have before identity writes)

### Tasks
1. Add preflight checks:
   - root present
   - KernelSU active
   - writable module staging path
2. Capture full baseline artifacts.
3. Add rollback metadata:
   - previous profile
   - timestamps
   - last-known-good verification status

### Deliverables
- `state.json` schema with:
  - `current_profile`
  - `previous_profile`
  - `apply_time_utc`
  - `verify_status`
  - `escalation_reason`

---

## Milestone 1 — `minimal_phone` default profile

### Behavior
- Enforce phone characteristics.
- Remove tablet hardware feature.
- Assert telephony-related features.
- Preserve Q25 brand/model identity initially.

### Property/feature objectives
- `ro.build.characteristics=phone`
- unavailable feature: `android.hardware.type.tablet`
- present features:
  - `android.hardware.telephony`
  - `android.hardware.telephony.gsm`
  - `android.hardware.telephony.data`
  - `android.hardware.telephony.messaging`
  - `android.hardware.telephony.calling`

### Validation gates
- Gate A: phone characteristic active post reboot
- Gate B: tablet feature removed
- Gate C: telephony features visible

If any gate fails, mark `verify_status=failed` and stop escalation until fixed.

---

## Milestone 2 — registration reset pipeline

### Behavior
Create a controlled, repeatable reset routine:

1. Delete secure `android_id`
2. Clear app data for:
   - `com.google.android.gms`
   - `com.google.android.gsf`
   - `com.google.android.apps.messaging`
   - `com.google.android.carrier`
   - `com.android.vending`
3. Reboot
4. Post-boot prompt/checklist for account sign-in and RCS re-check

### Logging
Write step-by-step result codes to:

- `/data/local/tmp/q25_identity/reset-google-state.log`

---

## Milestone 3 — `moto_g72` conservative profile

### Behavior
Only apply a conservative set first:

- manufacturer/brand/model family values aligned to Moto G72
- keep full fingerprint spoofing disabled by default

### Option
- `--full-fingerprint` enables broader product/device/name/fingerprint override set

### Rule
Do not auto-enable full fingerprint on first escalation.

---

## Milestone 4 — attestation fields normalization

### Behavior
Populate previously empty attestation-related identity fields under spoof profiles.

### Constraint
Values must come from vetted Moto G72 source material and be version-controlled in profile definitions.

---

## Milestone 5 — verification/reporting contract

### Produce two outputs per run

1. Human-readable markdown report:
   - `/data/local/tmp/q25_identity/report.md`
2. Machine-readable JSON:
   - `/data/local/tmp/q25_identity/report.json`

### Required sections
- Profile requested/applied
- Pre vs post key prop diff
- Feature-state diff
- Reset actions + exit codes
- Known limitations and warnings

### Known limitation to always report
- OTA metadata fingerprint surface cannot be directly changed by runtime systemless props; runtime identity and OTA package metadata may differ.

---

## Milestone 6 — escalation policy engine

### Inputs
- verification gates
- user test outcomes (RCS, Messages behavior)
- optional Play Integrity signals

### Policy
- Default = hold at `minimal_phone`
- Escalate to `moto_g72` only on objective failure
- Escalate to `pixel7_panther_fallback` only with explicit reason text recorded

Record reason in `state.json`.

---

## Data model (proposed)

```json
{
  "current_profile": "minimal_phone",
  "previous_profile": null,
  "apply_time_utc": "2026-05-18T00:00:00Z",
  "verify_status": "pass|fail|partial",
  "gates": {
    "phone_characteristics": true,
    "tablet_feature_removed": true,
    "telephony_features_present": true
  },
  "google_state_reset": {
    "android_id_deleted": true,
    "clears": {
      "com.google.android.gms": 0,
      "com.google.android.gsf": 0,
      "com.google.android.apps.messaging": 0,
      "com.google.android.carrier": 0,
      "com.android.vending": 0
    }
  },
  "limitations": [
    "OTA metadata fingerprint surface may differ from runtime identity"
  ],
  "escalation_reason": ""
}
```

---

## Test plan for Deepseek execution

## Test cycle A (baseline)
1. Run detect only.
2. Archive baseline artifacts.
3. Confirm tool emits valid JSON.

## Test cycle B (`minimal_phone`)
1. Apply `minimal_phone`.
2. Run reset pipeline.
3. Reboot and verify gates.
4. Run RCS/Messages sanity checks.

## Test cycle C (`moto_g72` conservative)
Run only if cycle B fails.

## Test cycle D (`moto_g72 --full-fingerprint`)
Run only if cycle C fails and document why.

## Test cycle E (`pixel7_panther_fallback`)
Last resort only with explicit approval and rollback plan.

---

## Definition of done

Implementation is considered complete when:

1. First-boot patcher supports all three profiles with state tracking.
2. `minimal_phone` is default and reproducible.
3. Google reset sequence is integrated and logged.
4. Verification gates run automatically after reboot.
5. Reports are generated in markdown + JSON.
6. Escalation requires objective failure and records rationale.
7. Rollback to previous profile is available and tested.

---

## Risks and mitigations

### Risk: dual SDK split still breaks backend checks
- **Mitigation:** represent as explicit warning in reports; do not over-attribute all failures to fingerprint.

### Risk: spoof profile causes app compatibility side effects
- **Mitigation:** conservative profile first, full-fingerprint gated behind explicit flag.

### Risk: stale Google registration masks real outcome
- **Mitigation:** mandatory reset pipeline and reboot before test assertions.

### Risk: OTA behavior remains inconsistent
- **Mitigation:** log OTA/runtime identity split as known limitation and avoid claiming OTA identity is fixed systemlessly.

---

## Recommended immediate next tasks for Deepseek

1. Implement `state.json` lifecycle + report writer.
2. Implement `minimal_phone` profile end-to-end with verify gates.
3. Integrate registration reset routine and reboot orchestration.
4. Add `moto_g72` conservative profile scaffold (without full fingerprint default).
5. Add CLI/report warnings for OTA metadata identity surface limitation.
6. Run Test cycles A and B, publish artifacts.

---

## Notes for future ROM decision

Only escalate to a flashable full ROM path if multiple controlled profile cycles fail to produce stable phone-class behavior and acceptable Google/RCS results after clean reset conditions.
