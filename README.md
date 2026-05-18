# Q25 First-Boot Provisioner

Cross-platform Python CLI for first-boot provisioning of the Zinwa Q25/Q20 restomod device.

## Current milestone

**Milestone 7 — Integrity audit (report-only)** (implemented)

## State

- `q25ctl doctor` — host/device health checks
- `q25ctl wait-for-adb` — poll for authorized ADB connection
- `q25ctl baseline capture` — best-effort device baseline dump
- `q25ctl ota prepare|verify` — OTA prep + verification with manual checkpoint
- `q25ctl factory-reset --confirm ERASE` — explicit reset gate
- `q25ctl bootloader unlock --confirm UNLOCK` — unlock flow with manual physical confirmation
- `q25ctl root prepare|flash|verify` — root workflow, including `adb shell su -c id` verify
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

## Not implemented yet

Remaining scaffolded command:
`resume`.

All milestone command groups M1–M7 are now implemented in report/safe-assist form.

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
