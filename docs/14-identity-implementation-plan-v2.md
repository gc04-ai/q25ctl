# Identity & Integrity — Revised Implementation Plan v2

**Goal**: Define two realistic implementation tracks for Play Integrity on Q25, based on (a) the Moto G72 kernel/identity baseline work and (b) the known-working ben-fix procedure.

---

## Reality Check vs. Current Approach

### What the ben-fix method actually does (ground truth)
From `analysis/ben-fix/Play Integrity Instructions.txt`, the working flow is:
1. Install ZygiskNext, Play Integrity Fork (PIF), Tricky Store, Tricky Addon.
2. Set unmount/root-hide behavior for Google Play Services (and native detector).
3. Run PIF action/manual refresh.
4. In Tricky Store UI, bulk-select packages, deselect unnecessary, set valid keystore, set security patch date.
5. Reboot and validate with KeyAttestation + native root detector.
6. Remove KSU manager app.
7. Confirm Play Store certification + Play Integrity debug status.
8. Optionally install playcurlNEXT *last* for periodic background refresh.
9. Optional COPG package spoof (Pixel XL) for Play Store compatibility.

### How different this is from our current implementation state
Our current plan was directionally right, but optimistic in automation scope. Gaps:
- **UI-driven operations were treated as script-native** (Tricky Store menu actions, Play Store debug checks).
- **Package paths/names were stale/inaccurate** (the files are directly in `analysis/ben-fix/`, not nested subfolders).
- **Root-hide details were underspecified** (`unmount disable` and app-specific hide behavior need deterministic implementation).
- **KSU-manager uninstall timing was under-modeled** (must happen post-validation, not too early).
- **PIF refresh strategy assumed reliable upstream automation**, while the working method still depends on local known-good behavior.

Bottom line: current approach is close conceptually, but **~35–45% of the ben-fix steps are still manual/interactive unless we add app-state automation hooks**.

---

## Can We Pull It In and Automate Most/All of It?

### Practical answer
- **Most**: Yes (roughly 70–85% automatable).
- **All**: Not safely/reliably today without either:
  - deterministic config-file interfaces for each module version, or
  - UI automation (fragile across updates/locales).

### What is safely automatable now
- Module deployment and ordering.
- BusyBox dependency check and install.
- Keybox file placement from local path.
- Deterministic file-based configs (where module formats are stable).
- Reboot orchestration.
- Verification command wrappers (`dumpsys`/package checks/log collection).
- Optional COPG preset import (if config file format is stable).

### What remains semi-manual unless we add UI automation
- Tricky Store in-app actions (`select all`, `deselect unnecessary`, `valid keystore`, `set security patch`, `get date`).
- Play Store hidden debug interactions to explicitly view integrity status.
- Human interpretation of edge-case attestation failures.

### Recommendation
Treat ben-fix automation as **assisted automation**: scripted deploy + scripted checks + explicit operator checklist for remaining in-app actions.

---

## Naming and CLI Structure

- Keep all features under `q25ctl attestation` namespace.
- Use mode/profile flag instead of a person-name command namespace.
- Replace `q25ctl benfix *` with:
  - `q25ctl attestation deploy --mode baseline`
  - `q25ctl attestation deploy --mode ben-fix`
  - `q25ctl attestation assist --mode ben-fix`
  - `q25ctl attestation verify --mode baseline|ben-fix`

---

## Two-Branch Revised Implementation Plan

## Branch A — Moto G72 Baseline First, Then Ben-fix Finishing Touches (Recommended)

**Intent**: Maximize hardware plausibility and long-term stability, then add minimal attestation machinery.

### A0. Mandatory prereq: clear stale Google registration
1. Run `q25ctl identity reset-google-state`.
2. Reboot.
3. Re-enroll account only after identity + attestation deploy completes.

### A1. Stabilize the identity baseline
- Keep Moto G72 profile as default handset baseline (MT6789-consistent).
- Ensure property coherence:
  - `ro.build.characteristics=phone`
  - `ro.product.first_api_level=31`
  - `ro.board.first_api_level=31`
  - **Keep `ro.build.version.sdk=34`** (match Q25 system image runtime API level).
  - board/platform consistency (`mt6789` family)
  - security patch coherence across build/vendor props
- Preserve USB/telephony/feature declarations from current phone-identity module.

### A2. Add minimal attestation layer (with explicit dependency statement)
- Deploy BusyBox-ndk first (required by module scripts).
- Deploy ZygiskNext + PIF + Tricky Store (+ addon) from local artifacts.
- Note: Tricky Store requires Zygisk stack; Branch A and Branch B therefore share similar module complexity at attestation layer.
- Place keybox from user-supplied local path (never hardcode into repo logic).
- Apply deterministic Tricky Store/PIF file configs where possible.

### A3. Introduce assisted-manual finishing step
- Output exact operator prompts for remaining Tricky Store in-app steps.
- Reboot + run scripted verification (certification, package state, detector app status).

### A4. Optional enhancement path
- Add playcurlNEXT only after base pass is confirmed.
- Add COPG profile for Play Store compatibility only when needed.
- When COPG mode is used, document target packages and why:
  - Play Store (`com.android.vending`) for storefront compatibility
  - Google Play Services (`com.google.android.gms`) for attestation/service behavior
  - Google Services Framework (`com.google.android.gsf`) for registration compatibility
  - Google Wallet (`com.google.android.apps.walletnfcrel`) for payments compatibility

**Expected result**: Better long-term identity plausibility via Moto G72 baseline. Attestation complexity remains similar to Branch B once Zygisk/Tricky Store are enabled.

---

## Branch B — Shift Toward Ben-fix-Aligned Automation

**Intent**: Reproduce the known-working ben-fix flow as faithfully as possible, minimizing operator work.

### B0. Mandatory prereq: clear stale Google registration
1. Run `q25ctl identity reset-google-state`.
2. Reboot.
3. Re-enroll account only after identity + attestation deploy completes.

### B1. Build deploy command
`q25ctl attestation deploy --mode ben-fix`
- Install modules in required order:
  1) BusyBox-ndk
  2) ZygiskNext
  3) PIF
  4) Tricky Store
  5) Tricky Addon
  6) (optional, last) playcurlNEXT
- Deploy keybox (`--keybox <local-path>`).
- Seed app target lists and root-hide config files where supported.

### B2. Build assist command
`q25ctl attestation assist --mode ben-fix`
- Guide operator through the specific in-app Tricky Store actions that cannot be guaranteed via files.
- Confirm each checkpoint interactively (non-GUI prompt in terminal).

### B3. Build verify command
`q25ctl attestation verify --mode ben-fix`
- Validate module presence + boot persistence.
- Validate Play Store certification state.
- Validate detector/key-attestation helper outputs (where machine-readable).
- Emit a pass/fail report with remediation hints.

### B4. Post-verify hardening
- Offer optional KSU manager uninstall step (guarded, explicit confirmation).
- Re-run verification after uninstall.

**Expected result**: Fastest path to replicate community success; slightly higher fragility due to dependency on module/UI behavior changes.

---

## Verification Method (Play Integrity)

To remove ambiguity, verification should be explicitly two-layered:

1. **Primary scripted check** (automatable):
   - Launch Play Integrity checker app from adb (`am start ...`) and parse result signal from logcat/known output markers.
   - Persist raw logs as build artifacts for auditability.

2. **Operator fallback check** (manual):
   - Use Play Store debug page and confirm integrity labels + certification state manually.

This avoids requiring a custom server-side Play Integrity API integration in first implementation.

---

## Delivery Plan (Execution)

### Phase 1 (common prerequisites)
1. Normalize artifact inventory and checksums for files in `analysis/ben-fix/`.
2. Implement strict module install ordering and idempotent deploy behavior.
3. Add rollback metadata for all identity/attestation commands.
4. Add BusyBox dependency checks to preflight and fail fast with remediation.

### Phase 2A (Branch A track)
1. Finalize Moto G72 property coherence rules (including `first_api_level=31` + runtime SDK 34 rule).
2. Add attestation deploy/verify commands with assisted manual checklist.
3. Validate RCS + Wallet + Play certification on clean reprovision.

### Phase 2B (Branch B track)
1. Implement `attestation deploy --mode ben-fix` + `attestation assist --mode ben-fix` + `attestation verify --mode ben-fix`.
2. Add optional playcurlNEXT enablement only after successful baseline verification.
3. Add guarded KSU-manager uninstall flow and post-check.

### Decision gate
After one full validation cycle on both branches:
- Prefer **Branch A** if both branches pass (better long-term identity baseline).
- Use **Branch B** as rapid recovery path when branch A regressions occur.

---

## Safety Constraints

1. **Never commit keybox material in implementation logic**; accept runtime local path input.
2. **No IMEI/NVRAM/modem writes** in any identity or attestation command.
3. **Always provide rollback** for deploy commands.
4. **Detect module conflicts** before install and abort with actionable message.
5. **Gate destructive actions** (KSU-manager uninstall) behind explicit confirmation flags.
6. **Preflight BusyBox availability** and block execution if module-script dependencies are unsatisfied.

---

## Success Criteria

A branch is considered complete when:
- Device reports phone-class identity consistently after reboot.
- Play Store is certified.
- Play Integrity BASIC + DEVICE pass consistently across reboots.
- RCS activation and Wallet provisioning succeed in normal usage.
- Recovery path (rollback or alternate branch) is documented and tested.
