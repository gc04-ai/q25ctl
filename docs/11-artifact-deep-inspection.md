# Artifact Deep Inspection — Q25 Drive Firmware Analysis

Generated from local download, unzip, and binary inspection of 4 artifact directories.

## Artifact Inventory

| File | Type | Size | SHA-256 | Status |
|------|------|------|---------|--------|
| `OS-permissions-0326-Q25-GMS.zip` | Full flash OS | 2.7 GB | `080541c5...55f499` | ✅ Valid, unzipped |
| `OTA-permissions-0326-Q25-GMS.zip` | A/B OTA | 2.1 GB | `c6d7e4ca...2f4b3d` | ✅ Valid, unzipped |
| `Update_Keyboard_Firmware.pdf` | Documentation | 1.6 MB | `3f5dd8d9...d7ee4` | ✅ Extracted |
| `Q25_KB_FW-v1.2_Release.uf2` | Keyboard firmware | 59 KB | `68c9339b...f1262` | ✅ Strings scanned |
| `OTA-new-camera-0120-Q25-GMS/` | A/B OTA (0120) | 1.9 GB | — | ✅ User-provided, unzipped |
| `SP1A.210812.016RELEASE-KEYS/` | Full flash OS (0120) | 5.5 GB | — | ✅ User-provided, unzipped |

### Missing (Google Drive API blocked)
- `s64_SP1A.210812.016RELEASE-KEYS.zip` — likely superseded by the user-provided `SP1A.210812.016RELEASE-KEYS/` dir
- `VEXT_Q20_V12_FACTORY-USERDEBUG12SP1A.210812.0162025472RELEASE-KEYS.zip` — downloaded but corrupt, not yet re-acquired
- `OS-new-camera-0120-Q25-GMS.zip` — the full flash OS counterpart to the OTA

## Directory Layout

```
analysis/drive_artifacts/
├── downloads/           # Raw downloads
│   ├── OS-permissions-0326-Q25-GMS.zip
│   ├── OTA-permissions-0326-Q25-GMS.zip
│   ├── Update_Keyboard_Firmware.pdf
│   └── Q25_KB_FW-v1.2_Release.uf2
├── unzipped/            # Extracted artifacts
│   ├── OS-permissions-0326-Q25-GMS/    → SP1A.210812.016RELEASE-KEYS/
│   ├── OTA-permissions-0326-Q25-GMS/   → payload.bin, META-INF/
│   ├── OTA-new-camera-0120-Q25-GMS/    → payload.bin, META-INF/
│   └── SP1A.210812.016RELEASE-KEYS/    → Full flash images + build props
└── reports/             # Generated reports
    ├── sha256.txt
    ├── file_sizes.txt
    ├── keyboard_pdf_text.txt
    ├── keyboard_uf2_strings.txt
    ├── OS-permissions-0326-Q25-GMS_ziplist.txt
    ├── OTA-permissions-0326-Q25-GMS_ziplist.txt
    └── os_vs_ota_comparison.txt
```

## Key Findings

### 1. Device Identity — Q25 Masquerading as Xelex Tablet

The most critical finding is that **all builds share the same tablet fingerprint**:

```
Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys
```

This fingerprint is hardcoded across all partitions and all build dates. It identifies as:
- **Brand**: Xelex
- **Model**: Xelex10_Ultra (a tablet device, not a phone)
- **Android**: 14, API level 34
- **Build ID**: UP1v (Android 14 Developer Preview / likely fake)
- **Date**: 2024-04-27
- **Tags**: release-keys

Meanwhile, the actual device properties identify as:
- **Device**: Q25
- **Manufacturer**: Xelex (same)
- **Model**: Q25

Furthermore, `ro.build.characteristics=default` (not `phone`), which reinforces the tablet classification at the Android framework level.

**Two fingerprint groups found**: The build props carry one fingerprint (`Xelex/Xelex10_Ultra/Xelex10_Ultra:14/...`) while the OTA metadata carries a slightly different one (`Xelex/Q25/Q25:14/...`). Both are problematic but the discrepancy means there are TWO locations that need identity correction — partition-level build props AND OTA metadata.

**Impact for Google Play Services**: Google Play Services, Google Messages, RCS, Play Store, and Android Auto all use `ro.product.build.fingerprint` to classify the device. Being classified as a tablet by Google server-side logic likely causes:
- Google Messages to behave as a tablet (no phone-number RCS, different layout)
- RCS provisioning failures (tablets don't get phone-number-based RCS)
- Play Store compatibility filtering based on tablet profile
- Android Auto behavior differences

**Impact for Google Play Integrity**: The mismatch between fingerprint and actual device will cause Play Integrity failures. Additionally, all three attestation properties are empty strings (`model_for_attestation`, `brand_for_attestation`, `name_for_attestation`), meaning the device effectively has no attested identity — a common trait in uncertified/white-box Android devices.

#### Phone Identity Spoofing Strategy (Moto G72)

The recommended fix is a **systemless KernelSU phone-identity module** that overrides device properties at boot via `resetprop`. Full details in `analysis/q25-moto-g72-identity-spoofing.md`.

**Preferred spoof target: Moto G72**
- Shares the same MediaTek Helio G99 / MT6789 SoC family as the Q25
- Is a real telephony-capable Android phone (not a tablet)
- Motorola Android is closer to stock than Samsung/MIUI/Realme skins
- More hardware-plausible to Google server-side checks than Pixel 7 (which uses Google Tensor)

**Three-stage escalation profile:**

| Stage | Profile | What it does |
|---|---|---|
| 1 | `minimal_phone` | Set `ro.build.characteristics=phone`, remove tablet feature XML, add telephony features. Preserves Q25 identity. |
| 2 | `moto_g72` | Conservative Moto G72 product props (manufacturer, brand, model). Optionally full fingerprint if needed (`--full-fingerprint`). |
| 3 | `pixel7_panther_fallback` | Last resort. Pixel 7 fingerprint. Less plausible since Pixel 7 is Tensor, not Helio G99. |

**Additional findings from deep inspection relevant to spoofing:**

1. **Empty attestation fields must be populated with Moto G72 values**: The stock `ro.product.model_for_attestation=""`, `ro.product.brand_for_attestation=""`, `ro.product.name_for_attestation=""` are all empty. The spoofing module MUST populate these with values from the Moto G72 device tree (`vicky`). See below for source references.

2. **Dual SDK mismatch complicates things**: The vendor partition claims SDK 31 (Android 12) while system claims SDK 34 (Android 14). Simply overriding `ro.build.version.sdk` at the system level may not fully align the two partitions. This mismatch may cause additional Play Integrity issues beyond the fingerprint problem.

3. **OTA metadata has its own fingerprint**: The `META-INF/com/android/metadata` file in OTA packages carries `Xelex/Q25/Q25:14/...` — different from the partition-level `Xelex/Xelex10_Ultra/Xelex10_Ultra:14/...`. If the spoofing module only overrides partition props, the OTA client may still see the wrong identity during update checks.

4. **Google registration reset is mandatory**: After any identity change, the following must be cleared: `android_id` (secure setting), `com.google.android.gms`, `com.google.android.gsf`, `com.google.android.apps.messaging`, and Play Store data (`com.android.vending`). Otherwise stale tablet-classification state persists.

#### Moto G72 Source References

The Moto G72 (codename `vicky`) is the preferred spoof target. Its identity can be
extracted from published sources:

- **Device tree** (build props, attestation values, feature flags):
  https://github.com/Moto-Mediatek-Unified/device_motorola_vicky

- **Official Motorola kernel source for Android 12** (MT6789, matching Q25 vendor SDK 31):
  https://github.com/MotorolaMobilityLLC/kernel-mtk/releases/tag/MMI-S3SV32.45-24-3
  Release tag: `MMI-S3SV32.45-24-3` — S3 = Android 12 (Snowcone)

- **Official Motorola kernel source for Android 13** (MT6789, upgrade path):
  https://github.com/MotorolaMobilityLLC/kernel-mtk/releases/tag/MMI-T2SVS33.68-21-8-2
  Release tag: `MMI-T2SVS33.68-21-8-2` — T2 = Android 13 (Tiramisu)

These sources should be mined for:
- Exact `ro.product.*` and attestation property values from `device_motorola_vicky`
- Defconfig and kernel config for any G72-specific hardware quirks
- Partition layout and A/B slot configuration
- Seccomp and SELinux policy baselines

### 2. Dual Android Version (SDK 31 + 34)

Each OS build contains **two build.prop trees** with conflicting Android versions:

| Config Dir | ro.build.version.release | SDK | Build ID |
|---|---|---|---|
| `q20_v12_factory/` (vendor) | **12** | 31 | SP1A.210812.016 |
| `mssi_64_cn_armv82/` (system) | **14** | 34 | UP1A.231005.007 |

The factory/vendor side declares Android 12 with MediaTek SP1A.210812.016, while the system image declares Android 14 with a generic AOSP build ID. This is not a normal Android build — genuine devices have matching SDK versions across all partitions.

Possible explanations:
- The Android 12 vendor partition from a MediaTek BSP was paired with a newer Android 14 GSI-style system image
- The fingerprint value `UP1v` (Android 14 DP1) does not match the build ID `UP1A.231005.007` (Android 14 QPR1) — another inconsistency
- This likely indicates cross-ported/cobbled firmware rather than an OEM-sanctioned build

### 3. OTA Signing — Self-Signed, Non-Standard

Both OTA packages (0326 and 0120) are signed by the same **self-signed certificate**:

```
Subject/O/OU/CN: hodafone
Email: hodafone@foxmail.com
Location: ShenZhen, GuangDong, CN
Valid: 2021-09-23 to 2049-02-08
SHA-256 Fingerprint: DC36B260E7C48D6E0B276908731F48C7CE1A1307
2048-bit RSA
```

This is not a standard Android platform release key. It's a single self-signed certificate with no CA chain. For an A/B OTA to be accepted by recovery, the device's vbmeta or recovery must trust this key — which means the entire trust chain is in the hands of the same self-signed authority.

Both OTAs target the same device identity (`pre-device=Q25`, `ota-type=AB`).

### 4. MediaTek MT6789 Platform (Helio G99 Class)

Confirmed from scatter files:
```xml
<general name="MTK_PLATFORM_CFG">
    <platform>MT6789</platform>
    <project>q20_v12_factory</project>
```

Partitions: 40+ including preloader, pgpt, misc, para, expdb, frp, nvcfg, nvdata, protect1/2, seccfg, persist, md1img, gz, lk, boot, vendor_boot, dtbo, tee, super, vbmeta*

### 5. Keyboard Firmware — RP2040-based with Android Integration

Keyboard firmware details (from UF2 strings):
- **Build date**: Aug 28 2025
- **Framework**: Solder Party RP2040 keyboard firmware
- **Target board**: `bbq20kbd_breakout` (BBQ20KBD is the open-source keyboard controller)
- **Interfaces**: Keyboard HID, Mouse HID, Generic HID, CDC Serial
- **Special features**: I2C Puppet mode (allows host MCU to control keyboard), double-reset to BOOTSEL
- **Bootloader**: `boot2_generic_03h`

Firmware update process (from PDF — 5 pages):
1. Dial `*#*#1122#*#*` → opens secret firmware update menu
2. Press "Turn off" button → keyboard enters bootloader mode
3. Plug phone into computer via USB-C (preferably USB-A to USB-C)
4. Hold Hang Up button + tap "Firmware upgrade" → exposes USB mass storage
5. Copy `.uf2` file → drive auto-disconnects
6. Press "Exit" and **reboot the phone**

The UF2 format indicates an RP2040 MCU managing the physical keyboard hardware. The "I2C Puppet" mode and dual HID interfaces suggest the keyboard can operate as a standalone USB HID device when connected to a host computer (tinkerer feature noted in PDF page 4).

### 6. Security Concerns Summary

| Issue | Severity | Detail |
|---|---|---|
| Tablet fingerprint on phone | HIGH | `Xelex10_Ultra` tablet identity on Q25 phone — Play Integrity failure, Google Messages/RCS breakage |
| Dual Android version | HIGH | SDK 31 (vendor) vs SDK 34 (system) mismatch |
| Self-signed OTA cert | MEDIUM | No platform key chain, self-signed by "hodafone" |
| Stale security patch | MEDIUM | March 2024, no updates for 2+ years |
| Empty attestation props | HIGH | No model/brand/name for Play Integrity attestation |
| Dual fingerprint group | MEDIUM | Partition props vs OTA metadata carry different fingerprints — both need fixing |
| MDDB/APDB in OS zip | LOW | Modem calibration data potentially exposed |
| Opaque build origin | MEDIUM | Built by "zinwa@ubuntu-server", no reproducible build |

### 7. Moto G72 Identity Spoofing Plan

A separate analysis document (`analysis/q25-moto-g72-identity-spoofing.md`) details a systemless
KernelSU-based phone identity normalization module. Key points:

- **Root cause**: The Q25 stock firmware exposes a tablet identity (`Xelex/Xelex10_Ultra/Xelex10_Ultra`).
  This causes Google Play Services to classify the Q25 as a tablet, breaking RCS, Google Messages,
  Play Store compatibility, and Play Integrity.

- **Fix approach**: Systemless property overrides via KernelSU module (`q25_phone_identity`),
  not direct `/system/build.prop` edits. Three escalation profiles: `minimal_phone` →
  `moto_g72` → `pixel7_panther_fallback`.

- **Why Moto G72 first**: Same MT6789/Helio G99 SoC as Q25 — makes hardware plausibility
  checks more likely to pass than spoofing a Tensor-based Pixel 7. The Moto G72 codename is
  `vicky` — its device tree and kernel source are publicly available for extracting exact
  build properties, attestation values, and hardware config.

- **Moto G72 source references**:
  - Device tree: https://github.com/Moto-Mediatek-Unified/device_motorola_vicky
  - Kernel (Android 12): https://github.com/MotorolaMobilityLLC/kernel-mtk/releases/tag/MMI-S3SV32.45-24-3
  - Kernel (Android 13): https://github.com/MotorolaMobilityLLC/kernel-mtk/releases/tag/MMI-T2SVS33.68-21-8-2
  - The attestation props (`model_for_attestation`, `brand_for_attestation`,
    `name_for_attestation`) should all be sourced from the Moto G72, not left empty.

- **Google registration reset required**: After identity changes, `android_id`, GMS, GSF,
  Google Messages, and Play Store data must be cleared before re-registration.

- **q25ctl integration**: Planned CLI commands for identity audit, profile application,
  Google registration reset, and RCS verification.

### 8. Reference Reports

See companion reports in `analysis/drive_artifacts/reports/`:
- `os_vs_ota_comparison.txt` — Full side-by-side comparison with build prop diffs
- `sha256.txt` — File hashes for download verification
- `file_sizes.txt` — File sizes
- `keyboard_pdf_text.txt` — PDF content extraction (keyboard firmware update instructions)
- `keyboard_uf2_strings.txt` — UF2 firmware string extraction
- `*_ziplist.txt` — ZIP file listings
