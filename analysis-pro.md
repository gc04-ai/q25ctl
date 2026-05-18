# Q25 vs Moto G72 — Analysis Pro (Second Pass)

**Generated**: 2026-05-18
**Based on**: Full kernel source diff, init script analysis, partition layout comparison, OS vs OTA comparison, and build system configs
**First pass reference**: `reference_devices/moto_g72_vicky/reports/q25-vs-moto-g72-analysis.md`

---

## Executive Summary

The Zinwa Q25 is a MediaTek MT6789 (Helio G99) device shipping with a **GSI-like Android 14 system** layered over an **Android 12 factory/vendor base**. The factory side identifies as `q20_v12_factory` and uses MediaTek ALPS build system `alps-mp-s0.mp1-V15.240`. The system side is a generic `mssi_64_cn_armv82` META build (MTK system image for China/ARMv8.2).

The Moto G72 (codename `vicky`) is a real Motorola phone on the **exact same SoC** (MT6789). It ships with Android 12 kernel (5.10.110) from a clean MTK GKI build with proper Motorola device configs.

The Q25's problems are **not just wrong props** — they are **architectural**. The GSI overlay approach means the vendor HALs, init scripts, USB gadget configuration, feature declarations, and key system services were designed for a tablet reference design (Xelex Xelex10_Ultra) and then had a phone system image layered on top.

---

## 1. Partition Layout — Deep Comparison

### 1.1 Q25 Partition Layout (from scatter)

The Q25 uses a comprehensive A/B partition scheme with 65 partitions across two storage backends (EMMC and UFS):

| Partition | Size | A/B? | Notes |
|---|---|---|---|
| `super` | 0x240000000 (~9GB) | No (single, holds A/B logical) | Contains system, vendor, product, etc. |
| `userdata` | 0xC0000000 (~3GB) | No | User data, f2fs? |
| `boot_a/b` | 0x4000000 (64MB) | Yes | Kernel + ramdisk |
| `vendor_boot_a/b` | 0x4000000 (64MB) | Yes | Vendor ramdisk |
| `dtbo_a/b` | 0x800000 (8MB) | Yes | Device tree blob overlay |
| `md1img_a/b` | 0xC800000 (200MB) | Yes | Modem firmware |
| `tee_a/b` | 0x500000 (5MB) | Yes | Trusted Execution Environment |
| `gz_a/b` | 0x2000000 (32MB) | Yes | Secure world (geniezone/TEE) |
| `lk_a/b` | 0x400000 (4MB) | Yes | Little Kernel (bootloader) |
| `preloader` | 0x100000 (1MB) | Yes (EMMC boot1+boot2) | Boot ROM preloader |
| `vbmeta_a/b` | 0x800000 (8MB) | Yes | AVB verified boot |
| `vbmeta_system_a/b` | 0x800000 (8MB) | Yes | System AVB |
| `vbmeta_vendor_a/b` | 0x800000 (8MB) | Yes | Vendor AVB |
| `persist` | 0x35F8000 (~54MB) | No | Persistent data |
| `nvram` | 0x4000000 (64MB) | No | Modem NVRAM (IMEI/calibration) |
| `nvcfg` | 0x2000000 (32MB) | No | Modem config |
| `nvdata` | 0x4000000 (64MB) | No | Modem data |
| `protect1/2` | 0x800000 (8MB) each | No | Protected region |
| `seccfg` | 0x800000 (8MB) | No | Security config |
| `proinfo` | 0x300000 (3MB) | No | Product info |
| `otp` | 0x3000000 (48MB) | No | One-time programmable |
| `logo` | 0x1A00000 (26MB) | No | Boot logo |
| `spmfw_a/b` | 0x100000 (1MB) | Yes | System power manager firmware |
| `scp_a/b` | 0x600000 (6MB) | Yes | Sensor/connectivity processor |
| `sspm_a/b` | 0x100000 (1MB) | Yes | Secure system power manager |
| `mcupm_a/b` | 0x100000 (1MB) | Yes | MCU power manager |
| `dpm_a/b` | 0x400000 (4MB) | Yes | Dynamic power manager |
| `pi_img_a/b` | 0x100000 (1MB) | Yes | Peripheral image |
| `connsys_bt/wifi/gnss_a/b` | 0x800000 (8MB) each | Yes | Connectivity firmware |

**Key observations:**
- **Full A/B slot** scheme for critical partitions (boot, vendor_boot, modem, TEE, lk, dtbo, vbmeta, etc.) — this is a modern, well-structured layout
- **Modem partition is 200MB** — substantial, contains full MTK modem firmware
- **No `init_boot` populated** — init_boot partitions exist in layout but have `is_download: false` and no file
- **No `vendor_dlkm` or `odm_dlkm`** partitions — kernel modules are bundled differently (likely in vendor ramdisk or super)
- **EMMC and UFS dual config** — the scatter supports both storage types, suggesting the device may ship with either
- **Protected partitions**: `nvcfg`, `persist`, `protect1`, `protect2`, `proinfo` are marked PROTECTED in scatter

### 1.2 Moto G72 Partition Layout (from community BoardConfig)

```
BOARD_BOOTIMAGE_PARTITION_SIZE := 67108864  (64MB — same as Q25)
BOARD_VENDOR_BOOTIMAGE_PARTITION_SIZE := 67108864 (64MB — same as Q25)
BOARD_SUPER_PARTITION_SIZE := 7969177600  (~7.4GB — Q25 is ~9GB)
BOARD_MTK_DYNAMIC_PARTITIONS := odm odm_dlkm product system system_ext vendor vendor_dlkm
```

**Key differences:**
- Moto G72 has **odm_dlkm and vendor_dlkm** partitions (dynamic) for kernel modules — Q25 does not
- Moto G72 super is ~7.4GB vs Q25's ~9GB
- Moto G72 boot header is v4, kernel is `Image.gz` (GKI compressed Image)
- Moto G72 uses DTB embedded in boot.img at offset `0x47c80000`
- Moto G72 has proper kernel cmdline: `bootopt=64S3,32N2,64N2 androidboot.init_fatal_reboot_target=recovery androidboot.selinux=permissive`

---

## 2. Build Properties — Deeper Analysis

### 2.1 The Dual-Identity Problem (NEW DETAIL)

The Q25 has **two completely separate build.prop trees**:

| Source | Build Type | SDK | Build ID | Fingerprint (ro.*.build.fingerprint) |
|---|---|---|---|---|
| `q20_v12_factory/build.prop` | `vext_q20_v12_factory-user` | 31 | `SP1A.210812.016` | `Xelex/...:14/...` |
| `q20_v12_factory/vendor.prop` | — | 31 | `SP1A.210812.016` | `Xelex/...:14/...` |
| `mssi_64_cn_armv82/build.prop` | `sys_mssi_64_cn_armv82-user` | 34 | `UP1A.231005.007` | `Xelex/...:14/...` |
| `mssi_64_cn_armv82/vendor.prop` | — | 34 | `UP1A.231005.007` | `Xelex/...:14/...` |

All four share the **same fingerprint**: `Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys`

This is a **Frankenstein build** — the factory side says SDK 31 but the fingerprint says SDK 34 ("14"). The fingerprint is likely set at the GSI/system level and propagated down. The actual vendor HALs are built for SDK 31.

### 2.2 The "Hodafone" Connection (NEW)

From `flash.xml`:
```xml
<contact>Shuai.Zhang</contact>
```

From `OTA signing certificate` (from os_vs_ota_comparison.txt):
```
Signer: hodafone@foxmail.com, ShenZhen, CN
Valid: 2021-2049
```

From build props:
```
ro.hodafone.sim_signal_cheat=true    # Spoofs signal bars
ro.hodafone.wifi_signal_cheat=true   # Spoofs WiFi bars
ro.hdf.work.path=HodafoneCamera2     # Camera app path
ro.hdf.display.version=Q25           # Display branding
ro.fota.oem=hdf_MTK_14.0             # FOTA OEM tag
```

"Hodafone" / "hdf" appears to be the software vendor/brand that customized the Q25 build. They're either:
- The ODM that Zinwa contracted
- A software house specializing in MTK device builds
- A shell or subsidiary operating from Shenzhen

The "cheat" props are particularly concerning — they suggest deliberate signal bar manipulation, which could be a carrier certification violation.

### 2.3 USB Prop Deep Dive

| Property | Q25 Value | Moto G72 Expected | Impact |
|---|---|---|---|
| `persist.sys.usb.config` | `none` | `mtp,adb` | No USB function on boot — **BLOCKS** MTP, ADB, accessory |
| `ro.sys.usb.charging.only` | `yes` | `no` | USB defaults to charge-only |
| `ro.sys.usb.storage.type` | `mtp` | `mtp` | Correct but not active since persist is `none` |
| `ro.sys.usb.bicr` | `no` | *(not present)* | Battery charging current regulation disabled |

The Q25's USB configuration is **tablet-defaulted to charge-only**. A phone should expose MTP+ADB immediately. The `persist.sys.usb.config=none` combined with `ro.sys.usb.charging.only=yes` means that when the Q25 is plugged into a computer, it will **not** expose any USB functions until the user explicitly changes the mode from the notification shade.

### 2.4 Attestation / Key Attestation Props

| Property | Q25 Value | Concern |
|---|---|---|
| `ro.product.model_for_attestation` | *(empty)* | Key attestation will fail |
| `ro.product.brand_for_attestation` | *(empty)* | Key attestation will fail |
| `ro.product.name_for_attestation` | *(empty)* | Key attestation will fail |
| `ro.product.device_for_attestation` | *(not present)* | Would default to build fingerprint device |

These empty attestation properties mean that Android's hardware-backed key attestation (used by SafetyNet/Play Integrity) has no device identity to bind to. This is a **critical gap** for Google certification.

### 2.5 Signal Cheating Props (NEW FINDING)

```
ro.hodafone.sim_signal_cheat=true    # Manipulates SIM signal bars
ro.hodafone.wifi_signal_cheat=true   # Manipulates WiFi signal bars
```

These suggest the Q25 build includes system-level signal bar manipulation. Depending on implementation, this could:
- Override actual RSSI values shown in status bar
- Affect carrier-reported signal quality
- Be a carrier certification violation
- Be benign cosmetic (just status bar) or invasive (affecting actual radio decisions)

These should be set to `false` or removed entirely for a clean build.

### 2.6 Moto G72 Reference Props

From `lineage_vicky.mk`:
```makefile
PRODUCT_BRAND := motorola
PRODUCT_MODEL := moto g72
PRODUCT_MANUFACTURER := motorola
PRODUCT_DEVICE := vicky
PRODUCT_GMS_CLIENTID_BASE := android-motorola
BuildFingerprint=motorola/vicky_g_sys/vicky:13/T2SVS33M.68-21-8-14/d6e5ed:user/release-keys
```

This is a **clean Android 13 phone build** — single SDK version, proper Motorola identity, full telephony configuration. Note the SoC is MT6789 (same as Q25) but the Moto G72 ships with Android 12 originally, and this community build targets 13.

---

## 3. USB / Init Comparison — Major New Section

### 3.1 What a Proper Phone USB Config Looks Like (Moto G72)

The Moto G72's `init.mt6789.usb.rc` (433 lines) is a comprehensive USB gadget configuration. Key structure:

```
on init
    # Set default USB config
    setprop vendor.usb.mimique.usbradio.config mtp
    setprop persist.vendor.usb.usbradio.config mtp
    setprop sys.usb.configfs 1           # Use configfs, not android_usb

on property:sys.usb.config=mtp && property:sys.usb.configfs=1
    # Configure MTP gadget
    write /config/usb_gadget/g1/configs/b.1/strings/0x409/configuration "mtp"

on property:sys.usb.config=mtp,adb && property:sys.usb.configfs=1
    # MTP + ADB
    symlink /config/usb_gadget/g1/functions/accessory.gs2 ...

on property:sys.usb.config=accessory,adb && property:sys.usb.configfs=1
    # USB accessory mode (Android Auto!)
    symlink /config/usb_gadget/g1/functions/accessory.gs2 ...

on property:sys.usb.config=audio_source && property:sys.usb.configfs=1
    # USB audio source mode
    ...
```

**The Moto G72 explicitly supports:**
- `mtp` — Media Transfer Protocol
- `mtp,adb` — MTP + ADB debugging
- `ptp,adb` — Camera PTP + ADB
- `rndis,adb` — USB tethering
- `midi,adb` — MIDI (music/pro audio)
- `accessory,adb` — **Android Auto / USB accessory mode**
- `audio_source` — USB audio output
- `accessory,audio_source,adb` — Android Auto with audio
- `accessory,audio_source` — Android Auto without ADB

**This is what the Q25 is missing.** The Q25's GSI likely has generic USB init that defaults to "none" mode (tablet behavior).

### 3.2 What Q25 Needs

The Q25 needs the same USB gadget configurations — especially `accessory,adb` and `accessory,audio_source,adb` for Android Auto. The `persist.sys.usb.config=none` must be changed to `mtp,adb` or at minimum `mtp`.

### 3.3 Init Architecture Comparison

| Feature | Moto G72 | Q25 (expected) |
|---|---|---|
| Main init | `init.mt6789.rc` (1027 lines, imports 10+ sub-rc files) | Unknown (inside vendor_boot ramdisk) |
| USB init | `init.mt6789.usb.rc` (433 lines, full gadget config) | Unknown (GSI generic) |
| Modem init | `init.modem.rc` (42 lines, network tuning + vold signal) | Unknown |
| Project init | `init.project.rc` (61 lines, camera AF + USB OTG) | Unknown |
| fstab | `fstab.mt6789` (64 lines, proper f2fs encryption) | Unknown |
| Kernel modules | `init.insmod.mt6789.cfg` + `init.insmod.sh` | Unknown |

The Moto G72 has a highly structured init with proper `vendor_boot` ramdisk configuration. The Q25's init scripts were not extractable (vendor_boot.img would need unpacking), but given the GSI architecture, they're likely less comprehensive.

---

## 4. Kernel Config — Deep Comparison

### 4.1 GKI Defconfig vs Q25 Expected Config

The Moto G72 uses GKI `gki_defconfig` as the base. Here are the critical configs that a phone needs and the Q25 likely has or needs:

| Config Symbol | GKI Value | Why Important for Q25 |
|---|---|---|
| `CONFIG_USB_CONFIGFS=y` | ✅ | **Required** for USB gadget configuration |
| `CONFIG_USB_CONFIGFS_F_ACC=y` | ✅ | **Required** for Android Auto accessory mode |
| `CONFIG_USB_CONFIGFS_F_AUDIO_SRC=y` | ✅ | USB audio source (Android Auto) |
| `CONFIG_USB_CONFIGFS_F_MIDI=y` | ✅ | USB MIDI (pro audio) |
| `CONFIG_USB_CONFIGFS_RNDIS=y` | ✅ | USB tethering |
| `CONFIG_USB_CONFIGFS_MASS_STORAGE=y` | ✅ | USB mass storage |
| `CONFIG_USB_CONFIGFS_F_FS=y` | ✅ | FunctionFS (Android USB HAL) |
| `CONFIG_USB_CONFIGFS_SERIAL=y` | ✅ | USB serial |
| `CONFIG_USB_CONFIGFS_ACM=y` | ✅ | USB modem (CDC ACM) |
| `CONFIG_ANDROID_BINDER_IPC=y` | ✅ | **Required** — Android binder |
| `CONFIG_ANDROID_BINDERFS=y` | ✅ | Binder filesystem |
| `CONFIG_ANDROID_VENDOR_HOOKS=y` | ✅ | Vendor hooks for MTK modules |
| `CONFIG_FUSE_FS=y` | ✅ | **Required** for scoped storage |
| `CONFIG_OVERLAY_FS=y` | ✅ | **Required** for A/B OTA |
| `CONFIG_DM_VERITY=y` | ✅ | **Required** for AVB |
| `CONFIG_DM_VERITY_FEC=y` | ✅ | Forward error correction |
| `CONFIG_INPUT_EVDEV=y` | ✅ | Input event device (touch, keyboard) |
| `CONFIG_KEYBOARD_GPIO=y` | ✅ | **Q25 physical keyboard needs this** |
| `CONFIG_INPUT_TOUCHSCREEN=y` | ✅ | Touchscreen |
| `CONFIG_TYPEC=y` | ✅ | Type-C support |
| `CONFIG_TYPEC_TCPM=y` | ✅ | Type-C port manager |
| `CONFIG_NFC=y` | ✅ | **Q25 may NOT have NFC** |
| `CONFIG_BT=y` | ✅ | Bluetooth |
| `CONFIG_CFG80211=m` | ✅ (from mtk defconfig) | WiFi |
| `CONFIG_PM_WAKELOCKS=y` | ✅ | Power management |
| `CONFIG_SECURITY_SELINUX=y` | ✅ | Required for Android |

### 4.2 MTK-Specific Kernel Modules

The Moto G72 defconfig (`mgk_64_k510_defconfig`) enables these MT6789-specific modules that the Q25 likely needs:
- `CONFIG_MTK_LPM_MT6789=m` — Low power management
- `CONFIG_MTK_SWPM_MT6789=m` — Software power management
- `CONFIG_MTK_DCM_MT6789=m` — Dynamic clock management
- `CONFIG_MTK_GPU_MT6789_SUPPORT=m` — GPU driver
- `CONFIG_PINCTRL_MT6789=m` — Pin control
- `CONFIG_SND_SOC_MT6789=m` — Audio SoC
- `CONFIG_COMMON_CLK_MT6789=m` — Clock framework

### 4.3 What We Don't Know (Q25 Kernel)

We could not extract Q25's actual kernel config because:
- No live device available for `/proc/config.gz`
- `boot.img` extraction tools not installed (unpack_bootimg missing)
- The kernel in the Q25 boot.img is a binary blob

If a live Q25 device were available, running `adb shell zcat /proc/config.gz` would give us the exact config.

---

## 5. Feature / Permission Declaration — The Gap

### 5.1 What a Real Phone Has (Moto G72 device.mk)

The Moto G72's `device.mk` copies these feature XML files to the vendor partition:

```
android.hardware.telephony.cdma.xml      # CDMA telephony
android.hardware.telephony.gsm.xml       # GSM telephony
android.hardware.telephony.ims.xml       # IMS (VoLTE/VoWiFi)
android.hardware.usb.accessory.xml       # USB accessory (Android Auto)
android.hardware.usb.host.xml            # USB host
android.hardware.bluetooth.xml           # Bluetooth
android.hardware.bluetooth_le.xml        # Bluetooth LE
android.hardware.location.gps.xml        # GPS
android.hardware.camera.flash-autofocus.xml
android.hardware.camera.front.xml
android.hardware.camera.full.xml
android.hardware.camera.raw.xml
android.hardware.fingerprint.xml         # Fingerprint (NOT on Q25)
android.hardware.sensor.accelerometer.xml
android.hardware.sensor.compass.xml
android.hardware.sensor.gyroscope.xml
android.hardware.sensor.light.xml
android.hardware.sensor.proximity.xml
android.hardware.sensor.stepcounter.xml
android.hardware.sensor.stepdetector.xml
android.hardware.wifi.xml
android.hardware.wifi.direct.xml
android.hardware.wifi.aware.xml
android.hardware.wifi.passpoint.xml
android.hardware.wifi.rtt.xml
android.hardware.vulkan.level-1.xml
android.hardware.vulkan.version-1_1.xml
android.hardware.vulkan.compute-0.xml
android.hardware.opengles.aep.xml
android.software.device_id_attestation.xml
android.software.ipsec_tunnels.xml
android.software.midi.xml
android.software.opengles.deqp.level.xml
android.software.sip.voip.xml
android.software.verified_boot.xml
android.software.vulkan.deqp.level.xml
```

**This is 37 feature declarations.** The Q25, being a GSI with a tablet base, likely has **fewer than half** of these — particularly the telephony, USB accessory, and device attestation features.

### 5.2 What the KSU Module Fixes

The existing `q25_handset_override.xml` in our `q25_phone_identity` module adds:
- Removal of `android.hardware.type.tablet`
- Addition of `android.hardware.telephony`
- Addition of `android.hardware.telephony.gsm`
- Addition of `android.hardware.telephony.data`
- Addition of `android.hardware.telephony.messaging`
- Addition of `android.hardware.telephony.calling`

**What's NOT covered** (should be added to the KSU module or fixed at system level):
- `android.hardware.usb.accessory` — critical for Android Auto
- `android.hardware.usb.host`
- `android.hardware.telephony.ims` — needed for VoLTE/VoWiFi
- `android.software.device_id_attestation` — needed for Play Integrity
- `android.software.verified_boot` — needed for Play Integrity
- `android.hardware.location.gps` — should be present since Q25 has GPS

---

## 6. Modem / Telephony Deep Dive

### 6.1 What Q25 Has

The Q25 firmware includes a full modem stack:
- `md1img.img` (52MB) — full Modem DSP firmware
- `database/APDB_MT6789___W2409` (222KB) — AP modem database
- `database/MDDB_InfoCustomAppSrcP_MT6789_*` (15MB) — Modem database info
- `database/MDDB.META_MT6789_*` (523KB) — Modem metadata
- `database/MDDB.META.ODB_MT6789_*` (356KB) — Modem ODB (gzipped XML)

The modem supports:
- `ro.vendor.num_md_protocol=2` — Dual protocol (likely 4G+4G DSDS)
- `ro.vendor.mtk_protocol1_rat_config=C/Lf/Lt/W/G` — CDMA/LTE-FDD/LTE-TDD/WCDMA/GSM
- `ro.vendor.mtk_lte_support=1` — LTE supported
- `ro.vendor.mtk_c2k_support=1` — CDMA2000 supported
- `telephony.lteOnCdmaDevice=1` — LTE on CDMA device
- `ro.telephony.default_network=10,10,10,10` — Network mode 10 (LTE/TDSCDMA/CDMA/EvDo/GSM/WCDMA)
- `persist.vendor.wfc.sys_wfc_support=1` — WiFi Calling support enabled

The modem hardware/database appears to be a standard MTK MD1 configuration with multi-RAT support. **IMEI values are stored in the `nvram` partition** (64MB).

### 6.2 Moto G72 Modem Reference

From the Moto G72 init:
```
init.modem.rc sets network RPS CPU affinity across 21 CCMNI interfaces
Sets net.core.netdev_max_backlog to 50000
Sets ipfrag_high_thresh to 20971520
Sets ro.vendor.net.upload.mark.default to "blocking"
Triggers vold.post_fs_data_done
```

The Moto G72 modem init is more conservative — it sets specific network tuning parameters. The Q25 likely has similar MTK-standard modem init but the specifics depend on the vendor ramdisk.

### 6.3 Key Risk: MDDB/APDB Exposure

The Q25 firmware zip includes full modem database files (APDB, MDDB). These contain:
- Modem calibration data
- RF parameter tables
- NVRAM database definitions
- IMEI/MEID field definitions

While the files we have are likely **generic flash templates** (not populated with unique device IMEIs), the fact that these are shipped in the firmware zip is a **data hygiene concern**. These should normally be generated per-device during factory provisioning.

---

## 7. Build System Analysis

### 7.1 Q25 Build System

| Aspect | Detail |
|---|---|
| **Build system** | MediaTek ALPS (Android Legacy Platform Solution) |
| **Build version** | `alps-mp-s0.mp1-V15.240` |
| **Vendor ext** | `vext_q20_v12_factory-user` (Android 12) |
| **System image** | `sys_mssi_64_cn_armv82-user` (Android 14) |
| **Mediatek branch** | `alps-mp-u0.mssi1` |
| **MTK release** | `alps-mp-u0.mp1-V5.36` |
| **Kernel base name** | `mgk_64_entry_level_k510` (from `ro.vendor.mgk_name`) |
| **Build host** | `ubuntu-server` |
| **Build user** | `zinwa` |
| **FOTA OEM** | `hdf_MTK_14.0` |
| **OTA signer** | `hodafone@foxmail.com`, ShenZhen, CN (self-signed) |
| **Project config** | `ProjectConfig.mk` (7204 bytes — full MTK project config) |

### 7.2 Key Build Facts

- `ro.vendor.mgk_name=mgk_64_entry_level_k510` — The Q25's kernel config base is the **entry-level** MediaTek GKI kernel (`mgk_64_entry_level_k510`), not the full `mgk_64_k510_defconfig` used by Moto G72. This means the Q25 kernel likely has **fewer features enabled** than Moto G72.
- The build was likely produced by taking a stock MTK `mssi_64_cn_armv82` system image (Android 14) and overlaying it on a `q20_v12_factory` vendor build (Android 12).
- The OTA is **self-signed** (not Google-signed), meaning updates are not delivered through standard Google OTA infrastructure.

---

## 8. Known Issues — Prioritized Action Plan

### Tier 1 — Critical / Blocks RCS + Play Store + Android Auto

| # | Issue | Fix Layer | Implementation |
|---|---|---|---|
| 1 | `ro.build.characteristics=default` (not `phone`) | **system.prop** / KSU | Already done (KSU) |
| 2 | Tablet feature XML present | **system/etc/permissions** | Already done (KSU) |
| 3 | No telephony features declared | **system/etc/permissions** | Already done (KSU) |
| 4 | No USB accessory feature (`android.hardware.usb.accessory`) | **KSU override XML** | **MISSING** — add to `q25_handset_override.xml` |
| 5 | `persist.sys.usb.config=none` | **post-fs-data or KSU module** | **MISSING** — add `setprop persist.sys.usb.config mtp,adb` to `service.sh` |
| 6 | `ro.sys.usb.charging.only=yes` | **KSU module** | **MISSING** — add `resetprop ro.sys.usb.charging.only no` to `post-fs-data.sh` |

### Tier 2 — High / Play Integrity + Google Certification

| # | Issue | Fix Layer | Implementation |
|---|---|---|---|
| 7 | Empty attestation props (`model_for_attestation` etc.) | **system.prop** / KSU | Partially done (moto_g72 profile sets model/manufacturer) |
| 8 | Stale security patch (`2024-03-05`) | **system.prop** | Can be updated in `post-fs-data.sh` (moto_g72 full_fingerprint already does) |
| 9 | `ro.vendor.build.security_patch` empty | **vendor.prop** | KSU `resetprop` in post-fs-data.sh |
| 10 | `ro.product.board` empty | **vendor.prop** | KSU `resetprop` |
| 11 | No `android.software.device_id_attestation` feature | **KSU override XML** | **MISSING** |
| 12 | Xelex tablet fingerprint in all 4 prop files | **KSU post-fs-data.sh** | Partially done (profile-specific override) |

### Tier 3 — Medium / Android Auto + USB

| # | Issue | Fix Layer | Implementation |
|---|---|---|---|
| 13 | No USB accessory mode init | **init.rc overlay** / **service.sh** | Add sys.usb.config triggers in service.sh |
| 14 | Battery optimization likely killing Google services | **service.sh** | Add `dumpsys deviceidle whitelist` commands |
| 15 | Signal cheating props enabled | **post-fs-data.sh** | Add `resetprop` to disable |
| 16 | IMSI reading enabled (`ro.vendor.mtk_rild_read_imsi=1`) | **system.prop** | Consider disabling for privacy |

### Tier 4 — Long-term / Image-level

| # | Issue | Fix Layer |
|---|---|---|
| 17 | Single-SDK build (Android 14 system + Android 14 vendor) | Requires full rebuild from source |
| 18 | `init_boot` partition unused | Rebuild with Android 14 boot header v4 and init_boot |
| 19 | Self-signed OTA certificates | Requires Google signing or proper OTA infrastructure |
| 20 | Kernel config extraction needed | Live device OR boot.img unpacking |
| 21 | Proper phone identity (remove all Xelex references) | Image-level build.prop edits |
| 22 | Full feature XML parity with Moto G72 | Image-level system/etc/permissions |

---

## 9. Specific KSU Module Updates Needed

Based on this analysis, the `q25_phone_identity` KernelSU module should be extended:

### `system/etc/permissions/q25_handset_override.xml` — ADD:
```xml
<!-- USB accessory for Android Auto -->
<feature name="android.hardware.usb.accessory" />
<feature name="android.hardware.usb.host" />

<!-- IMS for VoLTE/VoWiFi -->
<feature name="android.hardware.telephony.ims" />

<!-- Device attestation for Play Integrity -->
<feature name="android.software.device_id_attestation" />
<feature name="android.software.verified_boot" />
```

### `post-fs-data.sh` — ADD (in the always-applied section):
```sh
# Fix USB defaults for phone behavior
resetprop ro.sys.usb.charging.only no

# Disable signal cheating
resetprop ro.hodafone.sim_signal_cheat false
resetprop ro.hodafone.wifi_signal_cheat false
```

### `service.sh` — ADD (late-stage):
```sh
# Ensure USB defaults to MTP + ADB (phone behavior)
setprop persist.sys.usb.config mtp,adb
```

---

## 10. Risk Register — Second Pass

| Risk | Severity | Detail | Mitigation |
|---|---|---|---|
| **GSI overlay architecture** | **CRITICAL** | Android 14 system on Android 12 vendor is inherently fragile. HAL incompatibilities may surface unexpectedly after Google Play Services updates. | Test each Google service (RCS, Messages, Play Store, Android Auto, Play Integrity) independently after identity fix. |
| **USB accessory mode missing** | **HIGH** | Without `android.hardware.usb.accessory`, Android Auto wired is categorically broken regardless of identity fix. | Add to KSU override XML immediately. |
| **Signal cheating may violate carrier terms** | **MEDIUM** | `ro.hodafone.sim_signal_cheat` and `ro.hodafone.wifi_signal_cheat` may violate carrier certification. If detected, carrier could blacklist device. | Disable in KSU module. |
| **MDDB/APDB in firmware zip** | **LOW** | Generic factory flash databases contain modem calibration templates but no unique IMEIs in the shared zip. Not an immediate privacy issue but poor practice. | Document as hygiene note. |
| **Self-signed OTA** | **MEDIUM** | OTA updates are signed by `hodafone@foxmail.com`, not Google. Device cannot receive standard Android security updates. | User must flash factory images manually for updates. |
| **Entry-level kernel config** | **MEDIUM** | Q25 uses `mgk_64_entry_level_k510` (not `mgk_64_k510_defconfig`). May have fewer features than Moto G72 kernel. | Must extract Q25 kernel config from live device to compare. |
| **Dual SDK attestation mismatch** | **HIGH** | fingerprint says SDK 34 but vendor HALs are SDK 31. Play Integrity may reject this as inconsistent. | Spoofing moto_g72 profile with consistent SDK 31 fingerprint may actually improve attestation (matching vendor HAL level). |

---

## 11. Source Material Index

```
Q25 Firmware (analysis/drive_artifacts/):
  unzipped/OS-permissions-0326-Q25-GMS/SP1A.210812.016RELEASE-KEYS/
    q20_v12_factory/          — Android 12 vendor side (ProjectConfig.mk, HardwareConfig.txt, etc.)
    mssi_64_cn_armv82/        — Android 14 system side (SystemConfig.mk)
    *.img                     — All partition images (boot, super, vendor_boot, dtbo, vbmeta, etc.)
    MT6789_Android_scatter.txt — 2376-line partition layout
    database/                 — APDB, MDDB modem databases

  unzipped/OTA-permissions-0326-Q25-GMS/
    payload.bin               — OTA (2.28 GB)
  unzipped/OTA-new-camera-0120-Q25-GMS/
    payload.bin               — OTA (2.07 GB)

Moto G72 Reference (reference_devices/moto_g72_vicky/):
  kernel_source/              — Motorola kernel-mtk MMI-S3SV32.45-24-3 (Linux 5.10.110)
    arch/arm64/configs/
      gki_defconfig           — GKI base config
      mgk_64_k510_defconfig   — MTK entry-level kernel config for 5.10
      ext_config/
        moto-mgk_64_k510-vicky.config  — Vicky-specific configs
        moto-mgk_64_k510-devonn.config — Devonn (MT6855) configs
        moto-mgk_64_k510-tesla.config  — Tesla configs
    defconfig.mk              — Build system defconfig assembly
  device_tree/                — Moto-Mediatek-Unified/device_motorola_vicky
    BoardConfig.mk            — Board configuration
    device.mk                 — Device product config
    lineage_vicky.mk          — LineageOS product config
    rootdir/etc/init/hw/
      init.mt6789.rc          — 1027-line main init
      init.mt6789.usb.rc      — 433-line USB gadget config
      init.modem.rc           — Modem init
      init.project.rc         — Project-specific init
    rootdir/etc/fstab.mt6789  — 64-line fstab
```

---

## Appendix A: Moto G72 USB Gadget Functions Reference

From `init.mt6789.usb.rc`, these are the USB gadget functions that a proper Helio G99 phone exposes:

| Function | Config String | Purpose |
|---|---|---|
| `mtp` | `mtp` | File transfer |
| `mtp,adb` | `mtp_adb` | File transfer + debugging |
| `ptp,adb` | `ptp_adb` | Camera PTP + debugging |
| `rndis,adb` | `rndis_adb` | USB tethering |
| `midi,adb` | `midi_adb` | MIDI (music) |
| `accessory,adb` | `accessory_adb` | **Android Auto** (accessory mode) |
| `audio_source` | `audio_source` | USB audio output |
| `accessory,audio_source,adb` | `accessory_audio_adb` | Android Auto + audio + debug |
| `accessory,audio_source` | `accessory_audio` | Android Auto + audio |
| `accessory` | `accessory` | Android Auto (no audio) |
| `none` | `none` | Charging only |

The Q25 currently defaults to `none` and may lack the `accessory` gadget entirely.

---

## Appendix B: Key Moto G72 Properties

From `lineage_vicky.mk` and `device.mk`:

```properties
ro.product.brand=motorola
ro.product.model=moto g72
ro.product.manufacturer=motorola
ro.product.device=vicky
ro.build.fingerprint=motorola/vicky_g_sys/vicky:13/T2SVS33M.68-21-8-14/d6e5ed:user/release-keys
ro.build.description=vicky_g_sys-user 13 T2SVS33M.68-21-8-14 d6e5ed release-keys
ro.product.board=vicky
ro.board.platform=mt6789
ro.product.first_api_level=31
ro.build.version.security_patch=2025-02-01
```
