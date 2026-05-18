# Q25 First-Boot Provisioner — Codex/OpenCode Project Handoff

## Purpose

Build a cross-platform provisioning toolkit for the Zinwa Q25/Q20 restomod device. The toolkit should take a fresh device from “received from Zinwa” to “usable daily-driver Android phone” with the minimum amount of manual work.

The project should automate as much as possible through `adb`, `fastboot`, and root shell commands. It should avoid full custom-ROM work at first. The immediate target is a practical first-boot provisioning/fix-pack workflow for stock Zinwa firmware.

Primary goals:

1. Apply or prepare the latest OTA baseline before personal setup.
2. Unlock bootloader.
3. Root with KernelSU Next using the matching `boot.img` from the installed firmware.
4. Assist with keyboard firmware update.
5. Provide a gated IMEI factory-defect remediation step for affected duplicated-IMEI units.
6. Apply destructive first-boot Google Messages / RCS provisioning fixes.
7. Prepare the device for Android Auto and daily-driver use.
8. Add a separate, opt-in Play Integrity / Wallet / work-app compatibility workflow.

This is not a ROM-porting project yet. It is a provisioning, repair, and compatibility automation project.

---

## Required reference links

Use these references as project inputs.

### User-provided Q25/Zinwa references

- Root Notion page: <https://duc1607.notion.site/Root-2b4709b7d17c80f1bdf2d5f2ac292924>
- Q25 Tutorials Notion page: <https://duc1607.notion.site/Q25-Tutorials-2a5709b7d17c8086a351c999e13f5551>
- Kruwusty/Q25 wiki: <https://wiki.kruwusty.dev/Home>
- Google Messages/RCS fix thread: <https://www.reddit.com/r/Zinwa/comments/1sh25at/updated_zinwa_q25_unlocking_google_messages/>

### Firmware/package references observed in exported tutorials

- Zinwa firmware / OTA / Mass Production Google Drive folder: <https://drive.google.com/drive/folders/1RlhjXInYh7t_ITkWS6fqKY4quZAAKmuT>
- No-GMS build folder from OTA tutorial: <https://drive.google.com/drive/folders/1jUPpsdgQk7A1PK6052UgtgdmAXAjum-L>
- KernelSU Next releases: <https://github.com/KernelSU-Next/KernelSU-Next/releases/>

### Optional / related community reference

- Droidian Q25 work: <https://github.com/JamiKettunen/droidian-zinwa-q25>

---

## Important fetch instruction for Codex/OpenCode

Some Notion pages may not be fetchable directly by automated tools. If any reference link fails to load, returns 404, shows a login wall, or returns incomplete content:

1. Do not guess.
2. Ask the user to provide the relevant Notion page content as one of the following:
   - Markdown export;
   - HTML export;
   - MHT/MHTML export;
   - pasted text;
   - screenshots, only if text export is not available.
3. Continue implementation using the local exported files if present.

The user has already provided MHT exports for these tutorial pages in the originating ChatGPT session:

- `Unlock Bootloader.mht`
- `Root.mht`
- `Change IMEI.mht`
- `OTA Update.mht`
- `Update Keyboard Firmware.mht`

If this repo is initialized in a fresh workspace, ask the user to copy those files into a `reference_exports/` directory.

---

## Facts extracted from the uploaded tutorial exports

These should be treated as implementation requirements until contradicted by newer upstream docs.

### OTA Update tutorial

Known steps:

1. Download files prefixed with `OTA-` from the Zinwa firmware Google Drive folder.
2. Copy the OTA package to internal storage or SD card, for example `/sdcard/Download/`.
3. On the phone, go to:
   - Settings
   - About phone
   - System updates
   - upper-right 3-dot menu
   - Local updates
   - select downloaded OTA file
   - Install Now
4. Update may take roughly 40 minutes to 1 hour.
5. Device restarts automatically when done.
6. Tutorial recommends a factory reset after OTA because the OTA process currently has flaws.

Implementation implication:

- OTA should happen before root and before Google account setup.
- The tool can push the OTA file to the phone and open relevant settings where possible, but the actual local OTA picker may remain a manual checkpoint unless a reliable update activity can be found.
- After OTA, do a clean factory reset for first-boot provisioning if the user agrees.

### Unlock Bootloader tutorial

Known steps:

1. Enable Developer Options by tapping Build Number several times.
2. Enable USB Debugging.
3. Enable OEM Unlocking.
4. Install ADB/platform-tools.
5. Run `adb devices` and approve the prompt on the phone.
6. Reboot to bootloader:

```bash
adb reboot bootloader
```

7. Unlock:

```bash
fastboot flashing unlock
```

8. Press Volume Up quickly on the phone to confirm.
9. All data is erased.
10. Reboot:

```bash
fastboot reboot
```

Implementation implication:

- Bootloader unlock can be mostly automated, but the physical confirmation cannot.
- State must be saved before unlock because it wipes the phone.
- After unlock, the tool must pause and tell the user to complete minimal setup again, re-enable USB debugging, and approve ADB again.

### Root tutorial

Known steps:

1. Bootloader must already be unlocked.
2. Use `boot.img` from the matching Zinwa OS package.
3. The tutorial says use packages in the `Mass Production` folder.
4. Copy `boot.img` to the phone Download folder.
5. Install KernelSU Next APK.
6. In KernelSU Next, choose Not installed → Proceed → Select a file → select `boot.img`.
7. KernelSU creates a patched file in Download.
8. Copy the patched file back to the computer.
9. If experienced with fastboot, `fastboot flash boot <patched file>` works.
10. Tutorial also describes SP Flash Tool flow using `flash.xml`, unticking all partitions, selecting `boot_a`, and flashing only patched boot.
11. Open KernelSU again; it should show Working.

Implementation implication:

- Normal project path should use `fastboot`, not SP Flash Tool.
- SP Flash Tool is fallback/recovery only.
- The patched `boot.img` must match the exact current firmware/build installed on the phone.
- Do not blindly flash `boot_a`. Check current slot:

```bash
fastboot getvar current-slot
```

- If the device uses A/B slots, the tool should flash the active boot slot or document the correct behavior after testing.
- Root verification should use:

```bash
adb shell su -c id
```

- If root is denied, pause and instruct the user to grant root to Shell inside KernelSU.

### Update Keyboard Firmware tutorial

Known steps:

1. Download latest keyboard firmware from Zinwa/mods.
2. Open dialer and type:

```text
*#*#1122#*#*
```

3. A secret menu opens.
4. Press `Turn off`.
5. Plug phone into computer with USB-C cable. Tutorial recommends USB-A to USB-C.
6. Hold down Hang Up button while tapping `Firmware upgrade`.
7. A new drive appears on the computer.
8. Copy firmware to the drive.
9. Drive disconnects automatically after copy.
10. Press Exit and reboot.
11. Tutorial emphasizes: reboot is required.

Implementation implication:

- Treat keyboard firmware update as semi-automated.
- The tool can validate file presence, print exact manual steps, and optionally watch for a new mounted volume.
- Do not over-automate until this flow has been tested across Windows, macOS, Linux, and WSL.

### Change IMEI tutorial

Known steps from the exported tutorial:

1. Secret dialer code can open the menu directly:

```text
*#*#6864#*#*
```

2. ADB can also launch the activity:

```bash
adb shell am start -n com.android.imeisettings/com.android.imeisettings.ImeiSettings
```

3. The tutorial says to remove the SIM card before doing this.
4. Secret menu allows entry of IMEI and pressing `Setting`.
5. Device reboots when prompted.

Project interpretation:

- The user has stated this is needed because a Zinwa factory error shipped a batch of devices with one identical duplicated IMEI.
- Include this as a gated factory-defect remediation step only.
- Do not generate IMEIs.
- Do not provide random or borrowed IMEIs.
- Do not automate silent identifier changes.
- Require user-supplied replacement IMEI and explicit confirmation.
- Place this step before Google/RCS provisioning.

---

## High-level architecture

Use a cross-platform Python CLI called `q25ctl`.

Do not make PowerShell the primary implementation. PowerShell wrappers are acceptable later, but the core should be Python so the same package can run on:

- native Linux;
- macOS;
- Windows native;
- WSL, with caveats.

### Host support policy

| Host | ADB | Fastboot | MTK/SP Flash fallback | Support stance |
|---|---:|---:|---:|---|
| Native Linux | Good | Good | Possible with udev/permissions | Primary supported |
| macOS | Good | Good | Less ideal | Primary for ADB/fastboot |
| Windows native | Good | Good | Best for SP Flash Tool fallback | Primary supported |
| WSL2 | Possible | Flaky during USB re-enumeration | Not recommended | Best-effort only |

WSL support should warn the user that Android → bootloader → preloader mode changes can disconnect/reconnect USB devices in ways that require `usbipd-win` and manual reattachment.

### Transport priority

1. Use `adb` and `fastboot` wherever possible.
2. Use root shell via KernelSU once rooted.
3. Use SP Flash Tool / MediaTek factory flashing only as documented fallback/recovery, not normal path.

---

## Repository layout

Create this structure:

```text
q25-provisioner/
├── README.md
├── pyproject.toml
├── q25ctl.py
├── q25ctl/
│   ├── __init__.py
│   ├── cli.py
│   ├── adb.py
│   ├── fastboot.py
│   ├── state.py
│   ├── logging_utils.py
│   ├── host.py
│   ├── doctor.py
│   ├── baseline.py
│   ├── ota.py
│   ├── bootloader.py
│   ├── root.py
│   ├── keyboard.py
│   ├── imei.py
│   ├── rcs.py
│   ├── google_stack.py
│   ├── daily_driver.py
│   └── integrity.py
├── modules/
│   └── q25_phone_fix/
│       ├── module.prop
│       ├── service.sh
│       └── system/
│           └── etc/
│               └── permissions/
│                   └── q25_handset_override.xml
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
├── reference_exports/
│   └── README.md
├── apks/
│   └── README.md
├── firmware/
│   └── README.md
├── tests/
│   ├── test_imei.py
│   ├── test_state.py
│   └── test_command_builders.py
└── .gitignore
```

Runtime-generated local state should be under:

```text
.q25ctl/
├── state.json
├── logs/
├── backups/
├── artifacts/
└── records/
```

Add `.q25ctl/`, `local/`, `records/`, `apks/*.apk`, `firmware/*`, and personal device dumps to `.gitignore`.

---

## CLI design

The CLI should support both stage-by-stage commands and a one-shot provision command with checkpoints.

### Stage commands

```bash
q25ctl doctor
q25ctl wait-for-adb
q25ctl baseline capture
q25ctl ota prepare --ota ./firmware/OTA-Q25.zip
q25ctl ota verify
q25ctl factory-reset
q25ctl bootloader unlock
q25ctl root prepare --firmware-dir ./firmware
q25ctl root flash --patched-boot ./patched_boot.img
q25ctl root verify
q25ctl keyboard firmware --file ./keyboard_firmware.bin
q25ctl imei check
q25ctl imei remediate --new-imei1 123456789012345
q25ctl rcs provision --phone-number +14805551234
q25ctl google verify
q25ctl daily-driver apply
q25ctl android-auto verify
q25ctl integrity audit
q25ctl support-bundle collect
q25ctl resume
```

### One-shot command

```bash
q25ctl provision \
  --ota ./firmware/OTA-Q25.zip \
  --firmware-dir ./firmware \
  --phone-number "+14805551234" \
  --run-imei-remediation \
  --new-imei1 "123456789012345" \
  --carrier-services-apk ./apks/CarrierServices.apk
```

The one-shot command must still pause at unavoidable manual checkpoints.

---

## Resumable state machine

This project needs a persistent state file because the device will reboot, wipe itself, or change USB modes multiple times.

State file:

```text
.q25ctl/state.json
```

Suggested fields:

```json
{
  "schemaVersion": 1,
  "device": {
    "serial": null,
    "model": null,
    "build": null,
    "androidVersion": null
  },
  "host": {
    "os": null,
    "isWsl": false,
    "adbPath": null,
    "fastbootPath": null
  },
  "stages": {
    "doctor": "pending",
    "baseline_before_ota": "pending",
    "ota_prepare": "pending",
    "ota_verify": "pending",
    "factory_reset_after_ota": "pending",
    "bootloader_unlock": "pending",
    "baseline_after_unlock": "pending",
    "root_prepare": "pending",
    "root_flash": "pending",
    "root_verify": "pending",
    "keyboard_firmware": "pending",
    "imei_remediation": "skipped",
    "rcs_provision": "pending",
    "google_verify": "pending",
    "daily_driver": "pending",
    "integrity_audit": "pending"
  },
  "artifacts": {
    "baselineBeforeOta": null,
    "baselineAfterUnlock": null,
    "bootImage": null,
    "patchedBootImage": null
  }
}
```

Stage values should be limited to:

```text
pending
running
complete
skipped
failed
requires_user_action
```

Implement `q25ctl resume` to read state and tell the user exactly what to do next.

---

## Overall flow

### Full intended first-boot flow

```text
Fresh Q25 received
  ↓
Minimal Android setup, no Google account
  ↓
Enable Developer Options, OEM Unlocking, USB Debugging
  ↓
ADB authorized
  ↓
q25ctl doctor
  ↓
q25ctl baseline capture
  ↓
Apply latest OTA if needed
  ↓
Factory reset after OTA, for clean first setup
  ↓
Minimal setup again, no Google account
  ↓
Unlock bootloader
  ↓
Device wipes
  ↓
Minimal setup again, no Google account
  ↓
Root with KernelSU using matching boot.img
  ↓
Verify root shell
  ↓
Update keyboard firmware
  ↓
Optional gated IMEI factory-defect remediation
  ↓
Destructive Google/RCS provisioning
  ↓
Reboot
  ↓
Add Google account
  ↓
Install/update Messages, Carrier Services, Google app, Maps, Android Auto
  ↓
Daily-driver checks
  ↓
Optional Play Integrity / Wallet / work-app workflow
```

Key principle:

> The Q25 should enter Google account setup only after OTA, root, keyboard firmware, IMEI remediation if needed, and phone/RCS identity fixes are complete.

---

## Stage details

## Stage 00 — Host/device doctor

Command:

```bash
q25ctl doctor
```

Checks:

- Host OS.
- Whether running under WSL.
- `adb` availability.
- `fastboot` availability.
- ADB version.
- Fastboot version.
- Connected device list.
- Whether device is authorized.
- Battery level if ADB works.
- Device properties if ADB works.
- Whether device appears to be Q25/Zinwa.
- Current build number.
- Current Android version.
- Root state.
- Bootloader state if detectable.

Commands to use:

```bash
adb devices
adb shell getprop ro.product.model
adb shell getprop ro.product.manufacturer
adb shell getprop ro.build.display.id
adb shell getprop ro.build.version.release
adb shell dumpsys battery
adb shell su -c id
```

Expected behavior:

- Print clear pass/warn/fail summary.
- Do not modify the device.
- If WSL is detected, print a specific warning about USB reattachment during bootloader/preloader transitions.

---

## Stage 01 — Wait for ADB / minimal setup checkpoint

Command:

```bash
q25ctl wait-for-adb
```

The tool should wait until `adb devices` shows an authorized device.

User must manually:

1. Skip Google account.
2. Enable Developer Options.
3. Enable OEM Unlocking.
4. Enable USB Debugging.
5. Approve the ADB trust prompt.

The tool should not proceed until authorization is confirmed.

---

## Stage 02 — Baseline capture

Command:

```bash
q25ctl baseline capture
```

Collect and save to a timestamped folder under `.q25ctl/backups/`:

```bash
adb shell getprop
adb shell pm list packages
adb shell pm list packages -f
adb shell pm list features
adb shell settings list global
adb shell settings list secure
adb shell settings list system
adb shell ls -al /dev/block/by-name
adb shell cat /proc/partitions
adb shell mount
adb shell wm size
adb shell wm density
adb shell dumpsys display
adb shell dumpsys battery
adb shell dumpsys telephony.registry
adb shell dumpsys iphonesubinfo
adb shell dumpsys usb
adb shell dumpsys bluetooth_manager
adb shell dumpsys location
```

Do best-effort collection. Some commands may fail without root; log failures but keep going.

Redact sensitive identifiers by default in human-readable summaries. Store raw dumps only in ignored local backup directories.

---

## Stage 03 — OTA update

Commands:

```bash
q25ctl ota prepare --ota ./firmware/OTA-Q25.zip
q25ctl ota verify
```

`ota prepare` should:

1. Verify the OTA file exists.
2. Verify filename starts with `OTA-` or warn if it does not.
3. Push it to the device:

```bash
adb push ./firmware/OTA-Q25.zip /sdcard/Download/
```

4. Attempt to open update settings if possible. Use best effort:

```bash
adb shell am start -a android.settings.SYSTEM_UPDATE_SETTINGS
```

If the exact local update activity is discovered later, implement direct launch.

Manual checkpoint:

- User selects Local updates from the updater UI and installs the package.
- Device may take 40 minutes to 1 hour.
- Device reboots automatically.

After update:

```bash
q25ctl ota verify
```

`ota verify` should capture:

```bash
adb shell getprop ro.build.display.id
adb shell getprop ro.build.fingerprint
adb shell getprop ro.build.version.incremental
adb shell getprop ro.build.version.security_patch
```

For clean first-boot setup, recommend factory reset after OTA.

### Factory reset

Command:

```bash
q25ctl factory-reset
```

Require typed confirmation:

```text
ERASE THIS Q25
```

Then either use:

```bash
adb shell recovery --wipe_data
adb reboot recovery
```

or another tested wipe path. If not reliable, document manual Settings → System → Reset options.

---

## Stage 04 — Bootloader unlock

Command:

```bash
q25ctl bootloader unlock
```

Automate:

```bash
adb reboot bootloader
fastboot flashing unlock
```

Manual checkpoint:

- User presses Volume Up on the device to confirm.
- Data is erased.

After unlock:

```bash
fastboot reboot
```

Then tool should set state to `requires_user_action` and print:

1. Complete minimal Android setup.
2. Do not add Google account.
3. Re-enable USB debugging.
4. Approve ADB.
5. Run `q25ctl resume`.

---

## Stage 05 — Root with KernelSU Next

Commands:

```bash
q25ctl root prepare --firmware-dir ./firmware
q25ctl root flash --patched-boot ./patched_boot.img
q25ctl root verify
```

### `root prepare`

Required behavior:

1. Detect current build:

```bash
adb shell getprop ro.build.display.id
adb shell getprop ro.build.fingerprint
adb shell getprop ro.build.version.incremental
```

2. Search the provided firmware directory for `boot.img`.
3. If multiple boot images exist, do not guess. Ask user to select one.
4. Warn that `boot.img` must match the installed firmware.
5. Push selected `boot.img` to phone Download directory:

```bash
adb push boot.img /sdcard/Download/q25-stock-boot.img
```

6. Tell user to open KernelSU Next and patch the copied file.

Manual checkpoint:

- User opens KernelSU Next.
- Taps Not installed → Proceed.
- Selects `/sdcard/Download/q25-stock-boot.img`.
- Waits for patched image in Download.

### `root flash`

Options:

- User supplies patched image path from host using `--patched-boot`.
- Or tool tries to pull likely patched file from `/sdcard/Download/`.

Automate:

```bash
adb reboot bootloader
fastboot getvar current-slot
fastboot flash boot patched_boot.img
fastboot reboot
```

If slot handling requires `boot_a` or `boot_b`, implement after device testing. Initial implementation should log current slot and use normal `fastboot flash boot` unless proven wrong.

### `root verify`

Commands:

```bash
adb shell su -c id
```

If denied:

- Tell user to open KernelSU.
- Grant root to Shell.
- Re-run verification.

---

## Stage 06 — Keyboard firmware update

Command:

```bash
q25ctl keyboard firmware --file ./firmware/keyboard.bin
```

Initial implementation should be assistive, not fully automatic.

The tool should:

1. Verify firmware file exists.
2. Print exact manual steps:
   - dial `*#*#1122#*#*`;
   - press Turn off;
   - connect USB;
   - hold Hang Up and tap Firmware upgrade;
   - wait for drive;
   - copy firmware;
   - press Exit;
   - reboot.
3. Optionally watch mounted volumes for a new drive.
4. If detected, offer to copy the firmware file.
5. After the user reboots, capture a post-keyboard-firmware baseline if any version indicator can be found.

Do not block the entire project on perfect keyboard automation.

---

## Stage 07 — IMEI factory-defect remediation

Command:

```bash
q25ctl imei remediate --new-imei1 123456789012345
```

Optional dual value, only if device/firmware supports it:

```bash
q25ctl imei remediate --new-imei1 123456789012345 --new-imei2 123456789012352
```

### Placement

This stage must run:

- after root verification;
- before Google/RCS provisioning;
- before Google account login;
- before Play Integrity work;
- before Android Auto setup.

### Required guardrails

The tool must require:

1. Explicit command or explicit `--run-imei-remediation` flag in one-shot provisioning.
2. User-supplied IMEI value.
3. 15-digit numeric validation.
4. Luhn checksum validation.
5. Typed confirmation phrase.
6. SIM removal warning.
7. Before-state capture.
8. Post-write reboot.
9. User verification that corrected IMEI is visible on the device.
10. Stop-before-RCS behavior if verification fails.

Confirmation phrase:

```text
I AM REMEDIATING A FACTORY DUPLICATED IMEI ON MY OWN Q25
```

### Prohibited behavior

Do not implement:

- IMEI generator;
- random IMEI creation;
- borrowed donor suggestions;
- third-party lookup;
- silent write;
- automatic fallback value;
- storing full IMEI in repo or logs by default.

### Allowed automation

Use the known activity launch:

```bash
adb shell am start -n com.android.imeisettings/com.android.imeisettings.ImeiSettings
```

Initial mode should be `safe`:

1. Validate new IMEI.
2. Require typed confirmation.
3. Launch Q25 IMEI settings activity.
4. Tell user to remove SIM if not already removed.
5. User enters supplied IMEI manually and taps Setting.
6. Device reboots when prompted.
7. Tool waits for reconnect.
8. Tool prompts user to verify Settings → About phone → IMEI.
9. Tool continues only after user types `YES`.

Optional later mode:

```bash
q25ctl imei remediate --new-imei1 123456789012345 --ui-auto
```

Only implement `--ui-auto` after testing with `uiautomator` on a real Q25. It should be disabled by default.

### IMEI validation pseudocode

Implement robust tests for this.

```python
def is_valid_imei(imei: str) -> bool:
    if not imei.isdigit() or len(imei) != 15:
        return False
    digits = [int(c) for c in imei]
    total = 0
    for i, d in enumerate(digits):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d = (d % 10) + 1
        total += d
    return total % 10 == 0
```

Store only masked IMEI in records:

```text
**********12345
```

---

## Stage 08 — RCS / Google Messages first-boot provisioning

Command:

```bash
q25ctl rcs provision --phone-number +14805551234
```

This is the core v0.1 compatibility fix.

### Problem statement

The Q25 reportedly identifies to Google/Android in ways that make Google Messages and related services treat it as a tablet. That breaks or hides phone-only behavior such as Messages pairing/RCS flows. Known fixes are scattered across Reddit/wiki/Notion; this project should consolidate them into a repeatable first-boot flow.

### Required behavior

Once root works, `q25ctl rcs provision` should:

1. Install the KernelSU module `q25_phone_fix`.
2. Force phone identity properties.
3. Remove/override tablet hardware feature.
4. Assert telephony feature XML if needed.
5. Reboot to activate module.
6. Reset Android ID so Google sees corrected identity from first registration.
7. Clear Google Play Services.
8. Clear Google Messages.
9. Clear Carrier Services if present.
10. Install Carrier Services APK if the user supplied one.
11. Apply Google Messages aspect-ratio compatibility flags.
12. Write RCS phone-number settings.
13. Set `bugle_rcs_enabled=1`.
14. Reboot.
15. Tell user to add Google account only after reboot.

### KernelSU module contents

`modules/q25_phone_fix/module.prop`:

```properties
id=q25_phone_fix
name=Q25 First-Boot Phone Identity Fix
version=0.1.0
versionCode=1
author=Q25 community
description=Corrects Zinwa Q25 phone identity, tablet feature flag, and Google Messages/RCS eligibility.
```

`modules/q25_phone_fix/service.sh`:

```sh
#!/system/bin/sh

# Zinwa Q25 first-boot identity correction.
# Keep this intentionally narrow.

resetprop ro.build.characteristics phone

# Known handset identity profile used by the community for Google Messages/RCS eligibility.
# Make this profile configurable later; keep it explicit in v0.1.
resetprop ro.product.model "Pixel 7"
resetprop ro.product.name panther
resetprop ro.product.device panther
resetprop ro.product.manufacturer Google
resetprop ro.product.brand google
resetprop ro.product.model.for.attestation "Pixel 7"
```

`modules/q25_phone_fix/system/etc/permissions/q25_handset_override.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<permissions>
    <unavailable-feature name="android.hardware.type.tablet" />
    <feature name="android.hardware.telephony" />
    <feature name="android.hardware.telephony.gsm" />
    <feature name="android.hardware.telephony.data" />
    <feature name="android.hardware.telephony.messaging" />
    <feature name="android.hardware.telephony.calling" />
</permissions>
```

### Commands to apply after module activation

Use root for settings where needed.

```bash
adb shell su -c 'settings delete secure android_id'
adb shell pm clear com.google.android.gms
adb shell pm clear com.google.android.apps.messaging
adb shell pm clear com.google.android.carrier
adb shell am compat enable OVERRIDE_MIN_ASPECT_RATIO_LARGE com.google.android.apps.messaging
adb shell am compat enable OVERRIDE_MIN_ASPECT_RATIO com.google.android.apps.messaging
adb shell am compat enable OVERRIDE_MIN_ASPECT_RATIO_MEDIUM com.google.android.apps.messaging
adb shell su -c 'settings put global rcs_phone_number +14805551234'
adb shell su -c 'settings put secure rcs_phone_number +14805551234'
adb shell su -c 'settings put global bugle_rcs_enabled 1'
```

Phone number must be supplied by user. Do not infer it.

### Carrier Services

Support:

```bash
q25ctl rcs provision --carrier-services-apk ./apks/CarrierServices.apk
```

If no APK supplied:

- Check whether `com.google.android.carrier` is installed.
- If missing, tell user to install/update Carrier Services from Play Store after Google account login.
- Do not bundle Google APKs in repo.

### Verification

Command:

```bash
q25ctl rcs verify
```

Check:

```bash
adb shell getprop ro.build.characteristics
adb shell getprop ro.product.model
adb shell getprop ro.product.name
adb shell getprop ro.product.device
adb shell getprop ro.product.manufacturer
adb shell getprop ro.product.brand
adb shell pm list features | grep -i tablet
adb shell pm list features | grep -i telephony
adb shell pm list packages | grep -i carrier
adb shell settings get secure rcs_phone_number
adb shell settings get global rcs_phone_number
adb shell settings get global bugle_rcs_enabled
adb shell dumpsys platform_compat com.google.android.apps.messaging | grep -i OVERRIDE_MIN_ASPECT_RATIO
```

Expected:

- `ro.build.characteristics` = `phone`
- tablet feature absent/unavailable
- telephony features present
- RCS phone number set
- Messages compatibility overrides enabled

---

## Stage 09 — Google app stack verification

Command:

```bash
q25ctl google verify
```

Check installed/enabled state of:

- Google Play Services: `com.google.android.gms`
- Play Store: `com.android.vending`
- Google Messages: `com.google.android.apps.messaging`
- Carrier Services: `com.google.android.carrier`
- Google app: `com.google.android.googlequicksearchbox`
- Google Maps: `com.google.android.apps.maps`
- Android Auto: `com.google.android.projection.gearhead`

Commands:

```bash
adb shell pm list packages | grep -E 'gms|vending|messaging|carrier|googlequicksearchbox|maps|gearhead'
adb shell dumpsys package com.google.android.gms
adb shell dumpsys package com.google.android.apps.messaging
adb shell dumpsys package com.google.android.carrier
adb shell dumpsys package com.google.android.projection.gearhead
```

Do not silently install random APKs. If user provides APKs in `apks/`, allow explicit install.

---

## Stage 10 — Daily-driver / Android Auto setup

Command:

```bash
q25ctl daily-driver apply
q25ctl android-auto verify
```

Scope:

- Android Auto readiness.
- Google app stack sanity.
- Battery/background permission exemptions.
- Display/density sanity for square screen.
- Keyboard/trackpad checks.
- Default app checks.
- Support bundle collection.

### Android Auto checks

Verify:

- Android version is 9+.
- Android Auto package installed.
- Google app installed and enabled.
- Maps installed and enabled.
- Google Play Services installed.
- Bluetooth available and enabled.
- Location services available/enabled.
- USB debugging/data mode is not causing a problem.
- Battery restrictions are not applied to Android Auto, Maps, Messages, Carrier Services, Google app.

Commands may include:

```bash
adb shell getprop ro.build.version.release
adb shell pm list packages | grep -i gearhead
adb shell pm list packages | grep -i maps
adb shell pm list packages | grep -i googlequicksearchbox
adb shell settings get secure location_mode
adb shell dumpsys bluetooth_manager
adb shell dumpsys usb
adb shell dumpsys package com.google.android.projection.gearhead
```

Manual tests:

1. Test wired Android Auto first.
2. Only test wireless after wired works.
3. Use a known good data-capable cable.
4. Keep Google app enabled; Android Auto voice controls can break if Google app is disabled.

### Battery exemption targets

Consider interactive commands or docs for exempting:

- Messages
- Carrier Services
- Google Play Services
- Android Auto
- Maps
- Google app

Automating battery optimization exemptions may require version-specific commands. Implement only after verifying on Q25.

### Display/density profile

The Q25 square display may cause tablet layouts if density/smallest-width is wrong.

Provide commands to inspect:

```bash
adb shell wm size
adb shell wm density
adb shell dumpsys display
```

Do not apply density changes by default until tested. Provide a profile mechanism:

```bash
q25ctl display profile phone-square
q25ctl display reset
```

Candidate densities to test later:

```text
280
300
320
340
```

---

## Stage 11 — Play Integrity / Wallet / work-app compatibility

Command:

```bash
q25ctl integrity audit
```

This must remain opt-in and separate from RCS provisioning.

Scope:

- Report bootloader state.
- Report root state.
- Report KernelSU modules.
- Check Play Store certification if possible.
- Instruct user to run a Play Integrity checker app.
- Document expected/realistic outcomes.
- Validate Android Auto after any integrity/root-hide changes.
- Validate Wallet if user wants it.
- Validate Outlook/Teams/Intune separately.

Do not promise:

- Strong Integrity;
- Google Wallet success;
- banking app success;
- corporate Intune enrollment;
- permanent bypasses.

Do not bundle:

- private keyboxes;
- patched paid APKs;
- hardcoded leaked identifiers;
- anything that depends on questionable private material.

Realistic targets:

| Item | Target |
|---|---|
| RCS | Should work after v01 |
| Messages pairing | Should work after v01 |
| Android Auto wired | Reasonable v02 target |
| Android Auto wireless | Car-dependent |
| Play Store certification | Attempt/check |
| Basic Integrity | Reasonable target depending on modules |
| Device Integrity | Possible but module-dependent |
| Strong Integrity | Do not promise |
| Google Wallet | Do not promise |
| Banking/work apps | App-specific |

---

## Safety, legal, and project boundaries

### IMEI remediation

The tool may support IMEI remediation only for the stated factory-defect scenario where affected Q25 units shipped with a duplicated IMEI.

Required README language:

```md
## IMEI factory-defect remediation

Some Zinwa Q25 units reportedly shipped with a factory modem-identity defect where multiple devices shared the same IMEI. This project includes a gated remediation workflow for affected devices only.

This project does not generate IMEIs and does not provide IMEI-cloning guidance. The user must supply the corrected IMEI and confirm that they are remediating a factory defect on a device they own. The tool stores only masked IMEI values by default.

Perform this step before Google account setup, RCS provisioning, Android Auto setup, or Play Integrity work.
```

### Google APKs

Do not redistribute Google APKs in the repository. Allow user-supplied APKs in ignored `apks/` directory.

### Firmware

Do not commit Zinwa firmware packages to git. Provide `firmware/README.md` explaining where the user should place files.

### Secrets and personal identifiers

Do not commit:

- IMEIs;
- phone numbers;
- Android IDs;
- device serials;
- logs with personal identifiers;
- firmware images;
- APKs.

Use `.gitignore` aggressively.

---

## Initial implementation plan for Codex/OpenCode

### Milestone 1 — scaffold and safe host tooling

Deliver:

- `pyproject.toml`
- `q25ctl` CLI entry point
- subprocess helper
- structured logging
- state file support
- `doctor`
- `wait-for-adb`
- `baseline capture`
- docs skeleton

Acceptance criteria:

- `q25ctl doctor` runs on Linux/macOS/Windows.
- Missing `adb`/`fastboot` produce clear errors.
- WSL detection warns but does not fail.
- `baseline capture` creates timestamped folder and best-effort dumps.

### Milestone 2 — OTA/unlock/root flow

Deliver:

- `ota prepare`
- `ota verify`
- `factory-reset` with typed confirmation
- `bootloader unlock`
- `root prepare`
- `root flash`
- `root verify`

Acceptance criteria:

- OTA package can be pushed to device.
- Build info is captured before/after OTA.
- Bootloader unlock command runs and marks state as requiring user action after wipe.
- Root prepare finds or asks for `boot.img`.
- Root flash uses fastboot and logs current slot.
- Root verify detects KernelSU shell access.

### Milestone 3 — keyboard firmware assist

Deliver:

- `keyboard firmware --file ...`
- exact manual instructions in CLI
- optional mounted-drive detection where practical
- post-reboot checkpoint

Acceptance criteria:

- User can follow the CLI output without opening the original tutorial.
- Tool does not pretend the step is fully automatic unless implemented/tested.

### Milestone 4 — IMEI factory-defect remediation

Deliver:

- IMEI validation library and tests
- `imei check`
- `imei remediate --new-imei1 ...`
- typed confirmation
- activity launch
- before/after capture
- masked local record
- verification checkpoint

Acceptance criteria:

- Invalid IMEIs are rejected.
- Full IMEI is not stored in logs by default.
- Tool launches the Q25 IMEI settings activity.
- Tool stops before RCS if user does not verify success.

### Milestone 5 — RCS/Google Messages provisioning

Deliver:

- KernelSU module files
- module installer
- `rcs provision --phone-number ...`
- `rcs verify`
- Carrier Services APK optional install
- destructive first-boot reset flow

Acceptance criteria:

- Module appears under `/data/adb/modules/q25_phone_fix`.
- Props become phone/Pixel profile after reboot.
- Tablet feature is absent/unavailable.
- Telephony features present.
- Android ID reset occurs only at intended point.
- Messages compat flags enabled.
- RCS phone number settings written.

### Milestone 6 — daily-driver and Android Auto

Deliver:

- `google verify`
- `daily-driver apply`
- `android-auto verify`
- support bundle collection
- docs for Android Auto testing

Acceptance criteria:

- Missing/disabled Google packages are clearly reported.
- Android Auto readiness is reported without promising success.
- Support bundle gathers useful logs and package info.

### Milestone 7 — Play Integrity / Wallet / work apps

Deliver:

- `integrity audit`
- module audit
- root/bootloader state report
- docs for Play Integrity expectations
- docs for Wallet/Intune/Teams/Outlook testing

Acceptance criteria:

- Tool reports state and next actions.
- Tool does not bundle questionable modules or secrets.
- README clearly states what can and cannot be guaranteed.

---

## Implementation notes

### Python subprocess wrapper

Create one wrapper for command execution. Requirements:

- print commands in verbose mode;
- capture stdout/stderr;
- support timeout;
- raise clear exceptions;
- write command results to logs;
- allow best-effort mode for optional dumps.

### ADB helper examples

Functions to implement:

```python
def adb(args: list[str], *, timeout: int = 60, check: bool = True) -> CompletedProcess: ...
def adb_shell(cmd: str, *, root: bool = False, timeout: int = 60, check: bool = True) -> CompletedProcess: ...
def wait_for_device(timeout: int = 180) -> None: ...
def is_authorized() -> bool: ...
def getprop(name: str) -> str: ...
def push(local: Path, remote: str) -> None: ...
def pull(remote: str, local: Path) -> None: ...
```

Root shell helper:

```python
def adb_root_shell(cmd: str) -> CompletedProcess:
    return adb(["shell", "su", "-c", cmd])
```

### Fastboot helper examples

```python
def fastboot(args: list[str], *, timeout: int = 60, check: bool = True) -> CompletedProcess: ...
def get_current_slot() -> str | None: ...
def flash_boot(image: Path) -> None: ...
```

### State helper

```python
class ProvisionState:
    def load(path: Path) -> "ProvisionState": ...
    def save(self) -> None: ...
    def set_stage(self, name: str, status: str, note: str | None = None) -> None: ...
    def next_action(self) -> str: ...
```

### Confirmation helper

Use one reusable typed confirmation helper:

```python
def require_typed_confirmation(prompt: str, required: str) -> None:
    entered = input(prompt)
    if entered != required:
        raise SystemExit("Confirmation failed; stopping.")
```

---

## Testing plan

### Unit tests

Required immediately:

- IMEI validation success/failure cases.
- Masking of IMEI.
- State file load/save.
- Command builder escaping.
- Host detection.

### Dry-run mode

Implement global flag:

```bash
q25ctl --dry-run provision ...
```

Dry-run should print intended commands and state transitions without running destructive operations.

### No-device test mode

Implement simulated command backend for unit tests.

### Manual test matrix

Test on:

- Windows native;
- macOS;
- native Linux;
- WSL2 with warning.

Device stages to validate:

1. ADB authorized detection.
2. Baseline capture.
3. OTA push.
4. Bootloader unlock command.
5. Root flash path.
6. KernelSU shell grant.
7. RCS module install.
8. RCS verify.
9. Android Auto verify.

---

## README outline

Top-level `README.md` should include:

1. What this project does.
2. What it does not do.
3. Supported hosts.
4. Required tools.
5. Required files:
   - OTA package;
   - Mass Production firmware folder containing matching `boot.img`;
   - KernelSU Next APK;
   - optional Carrier Services APK;
   - optional keyboard firmware file.
6. First-boot sequence.
7. One-shot command.
8. Stage-by-stage commands.
9. IMEI remediation warning and confirmation behavior.
10. RCS/Google Messages fix details.
11. Android Auto notes.
12. Play Integrity limitations.
13. Troubleshooting.
14. How to collect support bundle.

---

## Priority decisions already made

1. Use Python, not PowerShell, as the core.
2. Prefer ADB/fastboot over SP Flash Tool.
3. Treat SP Flash Tool as fallback/recovery only.
4. Put OTA before root and RCS.
5. Put IMEI factory remediation after root and before RCS.
6. Make RCS provisioning destructive by default because it is a first-boot flow.
7. Do not add Google account until after RCS phone identity setup.
8. Keep Play Integrity separate and opt-in.
9. Do not generate or suggest IMEIs.
10. Do not redistribute firmware or Google APKs.

---

## First prompt for Codex/OpenCode

Use this as the first implementation instruction:

```text
You are building q25-provisioner, a cross-platform Python CLI for first-boot provisioning of the Zinwa Q25/Q20 restomod device.

Read q25-provisioner-codex-handoff.md fully before implementing. If the Notion links cannot be fetched, ask me to provide the MHT/Markdown exports rather than guessing. Use the facts already summarized in this handoff as the baseline requirements.

Start with Milestone 1 only:

1. Create the repository structure.
2. Add pyproject.toml with a q25ctl CLI entry point.
3. Implement q25ctl doctor.
4. Implement q25ctl wait-for-adb.
5. Implement q25ctl baseline capture.
6. Implement persistent state under .q25ctl/state.json.
7. Add docs skeleton and reference links.
8. Add .gitignore that excludes firmware, APKs, local logs, device dumps, records, and personal identifiers.
9. Add unit tests for state handling and command-runner dry-run behavior.

Do not implement IMEI writing yet. Do not implement RCS provisioning yet. Scaffold the modules and commands, but keep destructive actions behind explicit confirmations and dry-run support.

Prefer clean, readable, boring Python over cleverness. The CLI must be usable on Linux, macOS, and Windows. WSL should be detected and warned about because USB mode changes can be flaky.
```
