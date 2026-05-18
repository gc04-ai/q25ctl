# Attestation Operator Runbook — v2 Implementation

## Overview

This runbook covers both implementation tracks for Play Integrity attestation on Q25:

- **Branch A (Standard Path)** — Moto G72 identity baseline + minimal attestation layer.  
  Recommended as the primary path for long-term stability.
- **Branch B (Recovery Path)** — Full ben-fix automation stack.  
  Use when Branch A regresses or fails to achieve certification.

Both paths share the same CLI namespace (`q25ctl attestation`) and differ only in the `--mode` flag.

---

## Prerequisites (Both Branches)

1. Device is rooted with KernelSU active.
2. ADB authorized device is connected (`q25ctl doctor` → PASS).
3. Required artifact files present in `analysis/ben-fix/`:
   - BusyBox-ndk, ZygiskNext, PIF, Tricky Store, Tricky Addon
   - Optional: playcurlNEXT, KeyAttestation APK, native-root-detector APK
4. Keybox XML file available on local filesystem (never committed to repo).

---

## Branch A — Standard Path (Recommended)

### Step A0: Clear stale Google registration

```bash
q25ctl identity reset-google-state
adb reboot
```

### Step A1: Deploy baseline attestation stack

```bash
q25ctl attestation deploy --mode baseline --keybox /path/to/keybox.xml
```

This deploys ZygiskNext → PIF → Tricky Store → Tricky Addon in order.  
BusyBox-ndk is not deployed in baseline mode (identity module handles its own dependencies).

### Step A2: Run assist checklist (UI steps)

```bash
q25ctl attestation assist --mode ben-fix
```

Follow the interactive prompts for:
1. Open Tricky Store
2. Bulk-select / deselect packages
3. Set valid keystore
4. Set security patch date
5. PIF refresh / manual action
6. Play Store debug checks
7. KeyAttestation + root detector verification
8. (Optional) playcurlNEXT

Use `--yes` for non-interactive mode in scripted pipelines.

### Step A3: Verify deployment

```bash
q25ctl attestation verify --mode baseline
```

Checks:
- Module presence and boot persistence
- Play Store certification state (best-effort)
- Key Attestation helper availability
- DroidGuard / Google Services activity

Expected result: PASS or SOFT_FAIL.

### Step A4: Post-verify hardening

```bash
q25ctl attestation harden --uninstall-ksu-manager --confirm HARDEN
```

This removes the KernelSU manager app and re-runs verification automatically.

---

## Branch B — Recovery Path

### Step B1: Deploy ben-fix attestation stack

```bash
q25ctl attestation deploy --mode ben-fix --keybox /path/to/keybox.xml
```

Deploys BusyBox-ndk → ZygiskNext → PIF → Tricky Store → Tricky Addon in strict order.  
Add `--enable-playcurlnext` to also deploy playcurlNEXT (always last).

### Step B2: Run assist checklist

```bash
q25ctl attestation assist --mode ben-fix
```

Same interactive checklist as Branch A, step A2.

### Step B3: Verify deployment

```bash
q25ctl attestation verify --mode ben-fix
```

Checks all modules + boot persistence + Play Store certification + attestation helpers.

### Step B4: Post-verify hardening

```bash
q25ctl attestation harden --uninstall-ksu-manager --confirm HARDEN
```

---

## Decision Gate

After completing one full validation cycle on both branches:

| Condition | Action |
|-----------|--------|
| Both branches pass | **Prefer Branch A** (better long-term identity baseline) |
| Branch A fails, Branch B passes | Use Branch B as rapid recovery path |
| Both branches fail | Escalate — review module configs, keybox, and device state |

### Verification criteria for go/no-go

- `q25ctl attestation verify --mode <mode>` reports PASS or SOFT_FAIL
- Play Store shows device as **Certified**
- Play Integrity returns **BASIC + DEVICE** pass consistently across reboots
- RCS activation and Wallet provisioning succeed in normal usage

---

## Rollback Cookbook

### Rollback a deployment

```bash
# List deployment IDs
ls .q25ctl/attestation/deployments.json

# Rollback a specific deployment
q25ctl attestation rollback --id deploy-20260518-120000
```

This removes installed modules in reverse order (last-installed, first-removed).

### Rollback identity profile

```bash
q25ctl identity rollback --confirm ROLLBACK
```

### Full cleanup (manual)

If automated rollback is insufficient:

```bash
# Remove all attestation modules
adb shell su -c 'rm -rf /data/adb/modules/busybox-ndk'
adb shell su -c 'rm -rf /data/adb/modules/zygisknext'
adb shell su -c 'rm -rf /data/adb/modules/pif'
adb shell su -c 'rm -rf /data/adb/modules/tricky_store'
adb shell su -c 'rm -rf /data/adb/modules/tricky_addon'
adb shell su -c 'rm -rf /data/adb/modules/playcurlnext'

# Reset identity to minimal phone profile
q25ctl identity apply --profile minimal_phone
adb reboot
```

---

## Safety Constraints (Reminder)

1. Never commit keybox material to git.
2. No IMEI/NVRAM/modem writes in any identity or attestation command.
3. All destructive operations require explicit confirmation flags.
4. Run preflight checks before any deploy:

```bash
# Manual preflight
q25ctl attestation deploy --mode ben-fix  # runs preflight automatically
```

---

## File Reference

| File | Purpose |
|------|---------|
| `q25ctl/attestation_artifacts.py` | Artifact inventory + SHA256 validation |
| `q25ctl/attestation_preflight.py` | BusyBox/conflict/command preflight checks |
| `q25ctl/attestation_state.py` | Deployment record persistence |
| `q25ctl/attestation_assist.py` | Operator checklist engine |
| `q25ctl/attestation_verify.py` | Module presence, certification, attestation checks |
| `q25ctl/attestation.py` | CLI handlers for deploy/assist/verify/rollback/harden |
| `analysis/ben-fix/` | Required module artifacts |
