# Q25 First-Boot Provisioner

Cross-platform Python CLI for first-boot provisioning of the Zinwa Q25/Q20 restomod device.

## Workflow model

The implementation now centers on **command-oriented modules** and a **guided workflow** entrypoint.

## State

- `q25ctl doctor` — host/device health checks
- `q25ctl wait-for-adb` — poll for authorized ADB connection
- `q25ctl baseline capture` — best-effort device baseline dump
- `q25ctl ota prepare|verify` — OTA prep + verification with manual checkpoint
- `q25ctl factory-reset --confirm ERASE` — explicit reset gate
- `q25ctl bootloader unlock --confirm UNLOCK` — unlock flow with manual physical confirmation
- `q25ctl root prepare|flash|verify` — root workflow, including `adb shell su -c id` verify
- `q25ctl identity detect|apply|verify|reset-google-state|report|rollback|escalate` — identity normalization pipeline (KSU module profile enforcement for phone characteristics + tiered spoofing)
- `q25ctl keyboard firmware --file <path>` — validates firmware file and prints manual update checklist with reboot reminder
- `q25ctl imei check` — reads and reports IMEI values in masked form
- `q25ctl imei remediate ...` — factory-defect-only gated remediation flow with strict confirmations and masking
- `q25ctl rcs provision --phone-number +14805551234` — safe first-boot RCS provisioning checklist with retry warnings
- `q25ctl rcs verify` — best-effort host-side verification and manual retry guidance
- `q25ctl google verify` — verify core Google stack packages
- `q25ctl daily-driver apply` — guided daily-driver hardening checklist
- `q25ctl android-auto verify` — best-effort Android Auto package check + manual in-car verify guidance
- `q25ctl support-bundle [--out-dir ...]` — collect support snapshot for troubleshooting
- `q25ctl integrity audit` — report-only, best-effort integrity/work-app readiness audit (no bypass claims)
- `q25ctl guided [--select N]` — prints a numbered “enter 1 to do X” style workflow menu and suggests exact next command

All commands are implemented in safe-assist/report form, including `q25ctl resume`.

## Supported hosts

| Host | ADB | Fastboot | Notes |
|------|-----|----------|-------|
| Linux | ✓ | ✓ | Primary target |
| macOS | ✓ | ✓ | Primary for ADB/fastboot |
| Windows | ✓ | ✓ | Primary target |
| WSL | ✓ | Flaky | USB transitions may require usbipd-win reattach |

## Prerequisites

- Python 3.11+
- ADB and Fastboot (platform-tools) on PATH
- USB cable (data-capable)
- Q25/Q20 device with developer options, USB debugging, and ADB authorized

## Quickstart

```bash
# Install
pip install .

# Check host and device
q25ctl doctor

# Wait for ADB authorization
q25ctl wait-for-adb

# Capture device baseline
q25ctl baseline capture

# All commands support dry-run
q25ctl --dry-run baseline capture
```

## One-shot command (including IMEI fix)

There is **no safe true one-shot command** for this workflow because multiple
stages require physical/manual checkpoints (OTA UI actions, bootloader keypress
confirmation, device re-setup, and optional IMEI factory-defect confirmation).

Use this copy/paste sequence instead (Linux/macOS shell), pausing where noted:

```bash
# 0) Host + device checks
q25ctl doctor
q25ctl wait-for-adb
q25ctl baseline capture

# 1) OTA (manual action in recovery UI required)
q25ctl ota prepare
# MANUAL: apply OTA on device
q25ctl ota verify

# 2) Reset + unlock (destructive; explicit confirmations required)
q25ctl factory-reset --confirm ERASE
# MANUAL: complete minimal setup, re-enable Developer Options + USB debugging
q25ctl bootloader unlock --confirm UNLOCK
# MANUAL: confirm unlock physically on phone; re-setup + re-authorize ADB
q25ctl baseline capture

# 3) Root
q25ctl root prepare --boot-image ./firmware/boot.img
# MANUAL: patch boot image on-device with KernelSU Next
q25ctl root flash --patched-boot-image ./firmware/boot_patched.img
q25ctl root verify

# 4) Identity normalization (required before RCS/Google setup)
q25ctl identity detect
q25ctl identity apply
# MANUAL: reboot device for KSU module to take effect
q25ctl identity verify
q25ctl identity report

# 5) Keyboard firmware (optional)
q25ctl keyboard firmware --file ./firmware/keyboard.bin

# 6) IMEI factory-defect remediation (optional, affected devices only)
q25ctl imei check
q25ctl imei remediate \
  --new-imei1 123456789012345 \
  --new-imei2 123456789012346 \
  --confirm-factory-defect FACTORY-DEFECT \
  --confirm-apply APPLY-IMEI

# 7) RCS + Google + daily driver + Android Auto
q25ctl rcs provision --phone-number +14805551234
q25ctl rcs verify
q25ctl google verify
q25ctl daily-driver apply
q25ctl android-auto verify

# 8) Reporting/support
q25ctl support-bundle
q25ctl integrity audit
q25ctl resume
```

Tip: use `q25ctl guided` as the main workflow menu, and `q25ctl resume` to recover after interruptions.

## Command reference

### Core

- `q25ctl doctor`  
  Host + connected-device health checks; records host/device state.
- `q25ctl wait-for-adb [--timeout N]`  
  Polls until authorized ADB appears.
- `q25ctl baseline capture`  
  Captures a baseline snapshot.
- `q25ctl resume`  
  Prints next stage and suggested command from state.

### OTA / reset / unlock / root

- `q25ctl ota prepare`
- `q25ctl ota verify [--expected-build BUILD_ID]`
- `q25ctl factory-reset --confirm ERASE`
- `q25ctl bootloader unlock --confirm UNLOCK`
- `q25ctl root prepare --boot-image PATH`
- `q25ctl root flash --patched-boot-image PATH`
- `q25ctl root verify`

### Identity normalization

- `q25ctl identity detect` — collect baseline identity artifacts (props, features, android_id)
- `q25ctl identity apply [--profile {minimal_phone|moto_g72|pixel7_panther_fallback}] [--full-fingerprint]` — deploy KSU module with profile enforcement
- `q25ctl identity reset-google-state` — clear Google registration (android_id, GMS, GSF, Messages, Carrier Services, Play Store app data)
- `q25ctl identity verify` — check gates: phone characteristic, tablet feature removed, telephony features present
- `q25ctl identity report` — generate markdown + JSON report on device and host
- `q25ctl identity rollback --confirm ROLLBACK` — revert to previous profile
- `q25ctl identity escalate --reason <text>` — advance to next spoof tier when verification fails

All identity commands support `--dry-run`.

### Keyboard

- `q25ctl keyboard firmware --file PATH`

### IMEI factory-defect remediation

- `q25ctl imei check`
- `q25ctl imei remediate --new-imei1 <15d> --new-imei2 <15d> --confirm-factory-defect FACTORY-DEFECT --confirm-apply APPLY-IMEI`

### RCS

- `q25ctl rcs provision --phone-number +E164_NUMBER`
- `q25ctl rcs verify`

### Google / daily driver / Android Auto / support bundle

- `q25ctl google verify`
- `q25ctl daily-driver apply`
- `q25ctl android-auto verify`
- `q25ctl support-bundle [--out-dir PATH]`

### Integrity (report-only)

- `q25ctl integrity audit`

## Common usage patterns

- **Preview commands without execution**
  ```bash
  q25ctl --dry-run ota prepare
  ```

- **Use non-default state file (parallel devices / separate runs)**
  ```bash
  q25ctl --state-path .q25ctl/device-a.json resume
  ```

- **Recover after interruption**
  ```bash
  q25ctl resume
  # run printed suggested command next
  ```

- **Collect troubleshooting artifacts**
  ```bash
  q25ctl support-bundle --out-dir ./support
  ```

## IMEI factory-defect remediation

Some Zinwa Q25 units reportedly shipped with a factory modem-identity defect
where multiple devices shared the same IMEI. This project includes a gated
remediation workflow for affected devices only (Milestone 4).

This project does not generate IMEIs and does not provide IMEI-cloning guidance.
The user must supply the corrected IMEI and confirm that they are remediating a
factory defect on a device they own. The tool stores only masked IMEI values by default.

Perform this step before Google account setup, RCS provisioning, Android Auto
setup, or Play Integrity work.

## Testing

```bash
pip install -e ".[dev]"
pytest
```

## License

Community project. See source files for details.


### Pull firmware/OTA artifacts

```bash
python3 -m pip install --user gdown
q25ctl artifacts fetch --out-dir ./firmware --include-nogms
q25ctl artifacts inventory --out-file docs/10-firmware-drive-inventory.txt
```

If Google Drive rate-limits or blocks unauthenticated pulls, retry with a logged-in `gdown` setup or download manually from `docs/01-reference-links.md`.
