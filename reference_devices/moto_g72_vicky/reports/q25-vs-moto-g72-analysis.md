# Q25 vs Moto G72 (vicky) — Firmware/Kernel Analysis Report

**Generated**: 2026-05-18
**Sources**: Q25 factory OS package (`OS-permissions-0326-Q25-GMS`), Motorola kernel-mtk tag `MMI-S3SV32.45-24-3`, community device tree `Moto-Mediatek-Unified/device_motorola_vicky`

---

## Executive Summary

The Zinwa Q25 ships with firmware derived from a Xelex Xelex10_Ultra tablet build, then Frankensteined with an Android 14 GSI system image on top of an Android 12 vendor/factory layer. This dual-version architecture plus the tablet-derived identity causes Google services to classify the Q25 as a tablet rather than a phone.

The Moto G72 (vicky) is the ideal reference because it uses the **same MediaTek Helio G99/MT6789 SoC** and is a real telephony-first Android phone. This report catalogs every significant difference across build props, feature declarations, kernel config, USB/Android Auto, telephony/IMS, and the vendor architecture.

---

## 1. Build Properties Comparison

### 1.1 Critical Identity Issues

| Property | Q25 (current) | Q25 (needs) | Moto G72 Reference | Severity |
|---|---|---|---|---|
| `ro.build.characteristics` | `default` | `phone` | `phone` (expected in a proper phone build) | **CRITICAL** |
| `ro.product.build.fingerprint` | `Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys` | Q25 phone identity | `motorola/devonf_g/devonf:12/...` | **CRITICAL** |
| `ro.product.system.brand` | `Xelex` | `Q25` or `Zinwa` | `motorola` | **HIGH** |
| `ro.product.system.manufacturer` | `Xelex` | `Zinwa` | `motorola` | **HIGH** |
| `ro.product.system.device` | `Q25` | OK | `devonf` | OK |
| `ro.product.model_for_attestation` | *(empty)* | Should be set | Present in Moto firmware | **HIGH** |
| `ro.product.brand_for_attestation` | *(empty)* | Should be set | Present in Moto firmware | **HIGH** |
| `ro.product.name_for_attestation` | *(empty)* | Should be set | Present in Moto firmware | **HIGH** |

### 1.2 Dual SDK Architecture (Major Concern)

The Q25 firmware has a split-level architecture:

| Partition | SDK | Android Version | Build ID |
|---|---|---|---|
| **Factory (vendor)** — `q20_v12_factory` | SDK 31 | Android 12 | `SP1A.210812.016` |
| **System (GSI)** — `mssi_64_cn_armv82` | SDK 34 | Android 14 | `UP1A.231005.007` |

This means:
- The vendor blobs (radio, camera, sensors, display) are compiled for Android 12
- The system framework is Android 14
- `ro.product.first_api_level` is **34** in the system vendor.prop but **31** in the factory vendor.prop
- `ro.board.first_api_level=31` (correct, board is A12)
- The vendor `build.prop` reports SDK 31 while system reports SDK 34 — fingerprints are shared inconsistently

**Impact**: This dual-level architecture is fragile. Google Play Services may behave unpredictably because the attestation fingerprint references SDK 34/Android 14 but the vendor blobs are SDK 31. Some telephony/IMS HALs from the vendor layer may not be fully compatible with the Android 14 framework above them.

### 1.3 Missing/Empty Security Properties

| Property | Q25 | Expected | Risk |
|---|---|---|---|
| `ro.vendor.build.security_patch` | *(empty in system vendor.prop)* | Should match build | **HIGH** |
| `ro.product.board` | *(empty)* | Should identify board | MEDIUM |
| `ro.board.platform` | *(empty in system vendor.prop, correct `mt6789` in factory vendor.prop)* | Should be `mt6789` | MEDIUM |
| `ro.build.version.security_patch` | `2024-03-05` | Stale (March 2024) | **HIGH** |

### 1.4 USB Configuration Issues

| Property | Q25 | Normal Phone | Impact |
|---|---|---|---|
| `persist.sys.usb.config` | `none` | `mtp,adb` | USB defaults to no function |
| `ro.sys.usb.storage.type` | `mtp` | `mtp` | OK |
| `ro.sys.usb.charging.only` | `yes` | `no` | **Charging-only default** |
| `ro.sys.usb.bicr` | `no` | — | Unusual |

These USB defaults are tablet-oriented. A phone should default to MTP+ADB when USB debugging is enabled, not charging-only.

### 1.5 Other Notable Props

- `qemu.hw.mainkeys=1` — Enables soft navigation bar (correct, Q25 has no hardware nav keys)
- `ro.fota.type=phone` — Ironically, the FOTA config correctly identifies as phone type
- `ro.hodafone.sim_signal_cheat=true` — **Sim signal cheating enabled** (spoofs signal strength)
- `ro.hodafone.wifi_signal_cheat=true` — **WiFi signal cheating enabled**
- `ro.opa.eligible_device=true` — Google Assistant eligibility OK
- `ro.com.google.gmsversion=14_202403` — GMS bundle version OK
- `ro.build.ab_update=true` — A/B partition updates enabled
- `ro.vendor.mtk_rild_read_imsi=1` — IMSI reading enabled (privacy concern)

---

## 2. Feature XML / Permissions Comparison

### 2.1 What Q25 Has vs What It Should Have

| Feature | Q25 Status | Moto G72 Status | Required for Phone |
|---|---|---|---|
| `android.hardware.type.tablet` | **PRESENT** (from Xelex base) | NOT present | Must be removed |
| `android.hardware.telephony` | **MISSING** from permissions | Present | **REQUIRED** |
| `android.hardware.telephony.gsm` | **MISSING** | Present | **REQUIRED** |
| `android.hardware.telephony.cdma` | Unknown | Present | Needed for CDMA carriers |
| `android.hardware.telephony.ims` | Unknown | Present | **REQUIRED** for VoLTE/VoWiFi |
| `android.hardware.usb.accessory` | Unknown | Present | **REQUIRED** for Android Auto |
| `android.hardware.usb.host` | Unknown | Present | Good to have |
| `android.hardware.bluetooth` | Unknown | Present | Should match hardware |
| `android.hardware.bluetooth_le` | Unknown | Present | Should match hardware |
| `android.hardware.location.gps` | Unknown | Present | **REQUIRED** |
| `android.hardware.fingerprint` | N/A (no sensor) | Present | Not needed |
| `android.hardware.nfc` | N/A (no hardware) | Unknown | Not needed |
| `android.hardware.camera.flash-autofocus` | Unknown | Present | Should match hardware |
| `android.hardware.sensor.accelerometer` | Unknown | Present | Should match hardware |
| `android.hardware.sensor.proximity` | Unknown | Present | Should match hardware |

### 2.2 KernelSU Module Already Addresses This

The `q25_handset_override.xml` in our existing `q25_phone_identity` KernelSU module correctly removes the tablet feature and asserts telephony features. This is the right approach for runtime fix, but ideally these should be fixed at the image level.

---

## 3. Kernel Config Comparison

### 3.1 Q25 Kernel — What We Know

We could not extract the full Q25 kernel config (no live device available, boot.img extraction tools not installed). From the factory `ProjectConfig.mk`, `HardwareConfig.txt`, and other build configs in the firmware artifacts, we know:

- **Platform**: MT6789 (MediaTek Helio G99)
- **Kernel version**: Unknown (likely 5.10 or 5.15 based on GKI compatibility)
- **Build system**: MediaTek ALPS (Android Legacy Platform Solution) branch `alps-mp-u0.mssi1`

### 3.2 Moto G72 (vicky) Kernel Config

From `mgk_64_k510_defconfig` + ext_config chain:

| Area | Moto G72 Config | Notes |
|---|---|---|
| **Kernel Base** | Linux 5.10.110 (android12-5.10 GKI) | GKI-compliant with vendor modules |
| **USB** | `CONFIG_USB_MTU3=m`, `CONFIG_USB_MTK_HDRC=m`, `CONFIG_USB_MTK_OTG=y`, `CONFIG_USB_POWER_DELIVERY=m` | MTK USB dual-role, PD, OTG |
| **USB SWITCH** | `CONFIG_USB_SWITCH_ET7480=m` | USB switch/mux for Type-C |
| **TYPEC** | `CONFIG_TYPEC_MUX_*` (FUSB304, PTN36241G, PS5169, PS5170, DP_SELECTOR, FSA4480) | Full Type-C mux/switch support |
| **INPUT** | Inherited from GKI defconfig | General input subsystem |
| **KEYBOARD** | `CONFIG_KEYBOARD_MTK_KPD=m`, `CONFIG_KEYBOARD_MTK_PMIC=m` | MTK keypad + PMIC key (power/volume) |
| **TOUCH** | `CONFIG_TOUCHSCREEN_MTK_TOUCH="GT9886 GT9896S NT36672C"` | Multiple touch controllers |
| **NFC** | `CONFIG_NFC_CHIP_SUPPORT=y`, `CONFIG_NFC_ST21NFC=m`, `CONFIG_NFC_ST54_SPI=m` | NFC support present |
| **THERMAL** | `CONFIG_MTK_THERMAL=y`, plus LVTS, PMIC, MD, CHARGER, BACKLIGHT, BOARD thermal drivers | Full MTK thermal stack |
| **POWER MGMT** | `CONFIG_MTK_LPM_MT6789=m`, `CONFIG_MTK_SWPM_MT6789=m`, `CONFIG_MTK_TINYSYS_SSPM_SUPPORT=m` | Full low-power management |
| **SECURITY** | `CONFIG_MTK_SECURITY_SW_SUPPORT=m` | MTK security |
| **TEE** | `CONFIG_TRUSTONIC_TEE_SUPPORT=m`, `CONFIG_MTK_SVP_ON_MTEE_SUPPORT=y` | Trustonic TEE + secure video path |
| **CHARGING** | `CONFIG_CHARGER_SGM415XX=m`, `CONFIG_MOTO_CHG_WT6670F_SUPPORT=y`, `CONFIG_WT6670F_QC3P=m` | QC3.0 charging, SGM415xx charger |
| **DISPLAY** | `CONFIG_DRM_PANEL_CSOT_NT37701A_655_FHDP_DPHY_CMD_144HZ=m` (vicky-specific panel) | 144Hz FHD+ panel |
| **ZRAM** | `CONFIG_ZRAM_WRITEBACK=y` | ZRAM writeback enabled |

### 3.3 Key Differences to Investigate

| Config Area | Why Important for Q25 |
|---|---|
| **USB Type-C MUX** | Moto G72 has FSA4480, FUSB304, PTN36241G muxes. Q25 may need different mux config for USB/charger |
| **Charger IC** | Moto uses SGM415XX + WT6670F (QC3). Q25 likely uses different charger IC — **must identify** |
| **Touchscreen** | Moto uses GT9886/GT9896S/NT36672C. Q25 likely uses different panel/touch — **must identify from fw** |
| **Display Panel** | Moto has CSOT NT37701A 144Hz panel. Q25 display is different — **must identify** |
| **Camera Sensors** | Moto: Samsung HM6 (108MP?), GM1, 4H7, HI1634Q, OV02B10. Q25 camera setup is unknown |
| **NFC** | Moto has ST21NFC/ST54. Q25 likely **has no NFC hardware** — config should differ |
| **Fingerprint** | Moto has fingerprint sensor. Q25 does **not** — config should not include |
| **Keyboard Matrix** | Q25 has physical keyboard — **Moto G72 does not**, so Q25 needs `CONFIG_KEYBOARD_MATRIX` or GPIO keyboard that Moto doesn't use |
| **Battery/Charging** | Batteries differ between devices — Q25 charging IC/battery profile likely different |

---

## 4. Telephony / IMS Analysis

### 4.1 What Q25 Has

From vendor.prop:
- `vendor.rild.libpath=mtk-ril.so` — Standard MTK RIL
- `vendor.rild.libargs=-d /dev/ttyC0` — Modem device
- `ro.vendor.mtk_rild_read_imsi=1` — IMSI reading
- `ro.vendor.num_md_protocol=2` — Dual modem protocol
- `ro.vendor.mtk_protocol1_rat_config=C/Lf/Lt/W/G` — 2G/3G/4G/5G? rat config
- `ro.vendor.mtk_lte_support=1` — LTE support
- `ro.vendor.mtk_c2k_support=1` — CDMA2000 support
- Multiple IMS packages: RIL, ImsService, CarrierConfig references in RIL logging
- `persist.vendor.wfc.sys_wfc_support=1` — WiFi Calling support
- `telephony.lteOnCdmaDevice=1`
- `ro.telephony.default_network=10,10,10,10` — Preferred network type

### 4.2 Likely Gaps

| Area | Concern |
|---|---|
| **IMS HAL compatibility** | Vendor SDK 31 IMS blobs running on SDK 34 framework — potential incompatibility |
| **CarrierConfig** | Q25 vendor/produce `CarrierConfig` files may be Xelex tablet defaults, not phone defaults |
| **Telephony permissions** | Missing `android.hardware.telephony.*` feature declarations affect Play Store listing and Google Messages behavior |
| **VoLTE/VoWiFi** | May work, may not — depends on IMS HAL/framework compatibility across the SDK gap |

---

## 5. USB / Android Auto Analysis

### 5.1 Issues Found

| Issue | Detail |
|---|---|
| Default USB mode | `persist.sys.usb.config=none` — disables MTP/ADB by default |
| Charging-only default | `ro.sys.usb.charging.only=yes` — USB defaults to charge-only |
| No accessory mode config | No `ro.sys.usb.accessory` or Android Auto-specific init in visible props |
| USB initialization | Q25 uses `init.mt6789.usb.rc` (MTK standard), but default gadget config not visible in props |

### 5.2 Moto G72 Reference

From device.mk:
- `android.hardware.usb.accessory.xml` — Declares USB accessory mode support
- `android.hardware.usb.host.xml` — Declares USB host mode support
- Proper USB HAL service: `android.hardware.usb-service.mediatek`, `android.hardware.usb.gadget-service.mediatek`

### 5.3 Android Auto Impact

Android Auto requires:
1. Phone identity (not tablet) — our KSU module addresses this
2. USB accessory mode — may not work with `persist.sys.usb.config=none`
3. Google app + Maps + Android Auto app — need to verify presence
4. Battery optimization whitelisting for Google services

Android Auto wired is likely **blocked** until USB default mode is fixed.

---

## 6. Vendor Architecture — Factory vs System Split

### 6.1 Current Architecture

```
Q25 Factory Image (q20_v12_factory) — SDK 31 / Android 12
├── vendor/ (blobs for radio, camera, sensors, display, WiFi, BT)
├── product/
├── odm/
├── boot.img (kernel + ramdisk — Android 12 based)
├── vendor_boot.img
├── dtbo.img
├── modem/md1img
├── preloader, lk, tee, gz, scp, sspm, spmfw, mcupm, dpm
│
└── overlays → GSI system image (mssi_64_cn_armv82) — SDK 34 / Android 14
    ├── system/
    ├── system_ext/
    └── product/ (partial)
```

This is a **GSI overlay architecture** — the vendor partition is A12 native, and the system is a generic A14 system image. This explains many of the issues:
- `ro.product.first_api_level=31` (board) vs `34` (system)
- System build.prop references `sys_mssi_64_cn_armv82` (generic MTK system image)
- Factory build.prop references `vext_q20_v12_factory` (vendor extension)

### 6.2 Moto G72 Reference Architecture

From BoardConfig.mk:
- Single Android version (12 or 13 with proper build)
- Shipping API level 31 (same as Q25 factory side)
- Proper partition layout with ODM_DLKM and VENDOR_DLKM
- ELF prebuilt kernel (GKI-compatible `Image.gz` with DTB embedded)

### 6.3 Implications for Patching

| Patch Layer | Safe? | Notes |
|---|---|---|
| **systemless (KSU module)** | ✅ Safe | Already implemented as `q25_phone_identity` |
| **build.prop edits (system)** | ✅ Safe | Fix characteristics, fingerprint, model props |
| **feature XML (system)** | ✅ Safe | Tablet unavailable, telephony asserted |
| **vendor_boot ramdisk** | ⚠️ Risky | Contains init.rc, fstab — easy to break |
| **boot.img (kernel)** | ⚠️ Risky | Must match vendor blobs |
| **super/system image rebuild** | ⚠️ High risk | Would replace GSI with custom build |
| **vendor image rebuild** | ❌ Very risky | Vendor blobs are A12-specific, rebuilding requires MTK source |
| **modem/radio** | ❌ NEVER | IMEI/NVRAM risk, brick potential |

---

## 7. Key Action Items

### Immediate (safe, runtime-fixable via KSU module)

1. **Already done**: `ro.build.characteristics=phone` enforcement
2. **Already done**: Tablet feature removal + telephony feature assertion
3. **Already done**: Tiered spoof profiles (minimal_phone, moto_g72, pixel7_panther_fallback)

### Short-term (image-level, low risk)

4. Fix `ro.build.characteristics` from `default` to `phone` in `product.prop`
5. Remove `Xelex/Xelex10_Ultra` fingerprint references from all build.prop files
6. Set empty attestation properties (`ro.product.model_for_attestation`, etc.)
7. Fix `ro.vendor.build.security_patch` to not be empty
8. Fix `ro.board.platform` and `ro.product.board` to not be empty
9. Change USB default from `persist.sys.usb.config=none` to `mtp,adb`
10. Change `ro.sys.usb.charging.only` from `yes` to `no`
11. Add `android.hardware.telephony*` feature XML files to system/product

### Medium-term (vendor image, more testing needed)

12. Investigate IMS HAL compatibility across SDK 31→34 gap
13. Test Android Auto wired with USB defaults fixed
14. Test VoLTE/VoWiFi with proper feature declarations
15. Remove signal cheating props (`ro.hodafone.sim_signal_cheat`, `ro.hodafone.wifi_signal_cheat`)

### Long-term / Research

16. Extract Q25 kernel config from boot.img or live device
17. Identify Q25-specific hardware (touch panel, display, charger IC, keyboard matrix, camera sensors) for proper kernel config
18. Test Moto G72 light/full spoof profiles beyond the minimal_phone profile
19. Source-available Android build from MTK ALPS with Q25 board configuration

---

## 8. Risk Register

| Risk | Severity | Mitigation |
|---|---|---|
| GSI overlay breaks after OTA | HIGH | Always keep factory restore path |
| IMS HAL incompatible with A14 framework | MEDIUM | Test VoLTE/VoWiFi after fixes |
| USB accessory mode brick | LOW | USB changes are runtime-reversible |
| Moto G72 spoof fingerprint mismatch | MEDIUM | Start with minimal_phone; escalate only if needed |
| Dual SDK causes Play Integrity failure | HIGH | Fix attestation props first |
| Vendor blob compatibility with custom kernel | HIGH | Never flash different kernel without vendor matching |

---

## 9. Source Material Locations

```
Reference source:
  reference_devices/moto_g72_vicky/
    kernel_source/          — Motorola kernel-mtk tag MMI-S3SV32.45-24-3 (5.10.110)
    device_tree/            — Moto-Mediatek-Unified/device_motorola_vicky (LineageOS 22.1)
    reports/                — This report

Q25 firmware artifacts:
  analysis/drive_artifacts/unzipped/OS-permissions-0326-Q25-GMS/SP1A.210812.016RELEASE-KEYS/
    mssi_64_cn_armv82/      — System side (Android 14 / SDK 34)
    q20_v12_factory/        — Factory side (Android 12 / SDK 31)
    *.img                   — Partition images (boot, super, vendor_boot, dtbo, vbmeta, etc.)

Q25 OTA artifacts:
  analysis/drive_artifacts/unzipped/OTA-permissions-0326-Q25-GMS/
    payload.bin             — OTA payload (2.28 GB)
  analysis/drive_artifacts/unzipped/OTA-new-camera-0120-Q25-GMS/
    payload.bin             — Newer OTA (2.07 GB, camera update)
```
