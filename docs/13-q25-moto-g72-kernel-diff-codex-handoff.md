# Q25 vs Moto G72 Kernel/Firmware Diff Handoff for Codex/OpenCode

## Purpose

Build a structured analysis workflow that compares the Zinwa Q25 firmware/kernel artifacts against the Motorola Moto G72 (`vicky`) Helio G99 reference ecosystem.

The goal is **not** to flash Moto G72 firmware onto the Q25.

The goal is to use Moto G72 as a same-SoC, real-phone reference to identify:

- Q25 firmware mistakes inherited from the Xelex 10 Ultra tablet base
- bad or missing phone/telephony declarations
- wrong build props
- wrong feature XML/sysconfig
- suspicious vendor/init/fstab differences
- kernel config gaps around USB, input, power, thermal, Android Auto, and telephony support
- places where Zinwa’s factory image can be normalized into a more functional Android phone image

This should become an analysis module inside the broader `q25ctl` project.

---

## Background

The Q25 appears to ship with firmware that exposes a tablet/base identity:

```properties
ro.product.build.fingerprint=Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys
```

That identity is likely responsible for Google/Android treating the Q25 as a tablet instead of a telephony-capable phone.

Observed or expected fallout:

- Google Messages behaves as if the Q25 is a tablet
- RCS fails or requires manual hacks
- Play Store app compatibility is wrong
- Android Auto may behave oddly
- Play Services / Android ID registration may happen under the wrong device class
- Play Integrity/certification may be weaker than it needs to be
- default Android behavior is closer to a tablet build than a phone build

Moto G72 is a useful comparison target because:

- Moto G72 codename: `vicky`
- SoC: MediaTek Helio G99 / MT6789
- CPU architecture: ARM64 / aarch64
- Real telephony-first Android phone
- Motorola publishes MTK kernel source
- community Android device-tree work exists for `vicky`

The Q25 should not become a Moto G72. The Q25 should become a normalized Q25 phone build. Moto G72 is the reference, not the donor OS.

---

## Primary References

Codex/OpenCode should fetch these if possible.

If any source cannot be fetched, **do not guess**. Ask the user to provide an exported ZIP, MHT, HTML, Markdown, firmware folder, or pasted content.

### Q25 references

```text
Root Notion:
https://duc1607.notion.site/Root-2b4709b7d17c80f1bdf2d5f2ac292924

Q25 Tutorials Notion:
https://duc1607.notion.site/Q25-Tutorials-2a5709b7d17c8086a351c999e13f5551

Q25 community wiki:
https://wiki.kruwusty.dev/Home

Known RCS / Google Messages fix thread:
https://www.reddit.com/r/Zinwa/comments/1sh25at/updated_zinwa_q25_unlocking_google_messages/
```

### Motorola / Moto G72 references

```text
Motorola MTK kernel source repo:
https://github.com/MotorolaMobilityLLC/kernel-mtk

Example Moto G72 / vicky kernel tag:
https://github.com/MotorolaMobilityLLC/kernel-mtk/releases/tag/MMI-S3SV32.45-24-3

Moto G72 community device tree:
https://github.com/Moto-Mediatek-Unified/device_motorola_vicky

Moto G72 device support notes:
https://community.e.foundation/t/motorola-moto-g72-vicky-device-support-request/78994
```

### Reference facts to preserve

- `MotorolaMobilityLLC/kernel-mtk` is Motorola's MTK kernel source repository.
- Tag `MMI-S3SV32.45-24-3` is labeled as a `vicky` Android 12 kernel-source push.
- `Moto-Mediatek-Unified/device_motorola_vicky` is a community Android device tree for Moto G72 on a `lineage-22.1` branch.
- Moto G72 codename is `vicky`.
- Moto G72 SoC is MediaTek Helio G99 / MT6789.
- Moto G72 appears not to have a mature official LineageOS/e/OS build scene; use it as a reference, not as a drop-in ROM base.

---

## Hard Boundaries

### Do not do this

Do **not** flash Moto G72 firmware or kernel artifacts to the Q25.

Specifically do not flash Moto G72:

```text
preloader
lk
boot.img
vendor_boot.img
dtbo.img
vbmeta.img
modem
md1img
super.img
system.img
vendor.img
product.img
odm.img
vendor_dlkm.img
odm_dlkm.img
```

Same SoC is not enough.

The Q25 has different:

- display panel
- touchscreen
- physical keyboard
- trackpad or input subsystem
- cameras
- sensors
- battery/charger
- USB-C configuration
- modem/RF configuration
- board layout
- partition layout
- boot chain
- key material / AVB state

### Do this instead

Use Moto G72 to identify what a proper Helio G99 phone build looks like.

Then patch or normalize the Q25 factory image using Q25-owned artifacts.

---

## Desired Deliverable

Add a `q25ctl compare` / `q25ctl reference` subsystem that can:

1. Import Q25 factory flash package artifacts.
2. Import live Q25 device dumps.
3. Import Moto G72 kernel source and optional Moto G72 stock firmware.
4. Extract comparable data from both sides.
5. Diff and classify differences.
6. Generate Markdown reports with actionable findings.
7. Produce a prioritized list of Q25 image/prop/sysconfig fixes.
8. Feed those findings into the image patcher / normalization layer.

---

## Proposed Repository Additions

If this is part of the existing `q25-provisioner` repo:

```text
q25-provisioner/
├── q25ctl.py
├── q25ctl/
│   ├── compare/
│   │   ├── __init__.py
│   │   ├── artifact_index.py
│   │   ├── extract_boot.py
│   │   ├── extract_super.py
│   │   ├── extract_dtbo.py
│   │   ├── extract_props.py
│   │   ├── extract_features.py
│   │   ├── extract_kernel_config.py
│   │   ├── diff_kernel_config.py
│   │   ├── diff_device_tree.py
│   │   ├── diff_vendor_ramdisk.py
│   │   ├── diff_props.py
│   │   ├── diff_features.py
│   │   ├── classifier.py
│   │   └── report.py
│   ├── reference/
│   │   ├── __init__.py
│   │   ├── moto_g72.py
│   │   └── manifest.py
│   └── ...
├── reference_devices/
│   ├── README.md
│   └── moto_g72_vicky/
│       ├── README.md
│       ├── source_manifest.yaml
│       ├── stock_firmware/
│       │   └── .gitkeep
│       ├── kernel_source/
│       │   └── .gitkeep
│       ├── extracted/
│       │   └── .gitkeep
│       └── reports/
│           └── .gitkeep
├── analysis/
│   ├── q25/
│   ├── moto_g72/
│   └── reports/
└── docs/
    ├── q25-vs-moto-g72-analysis.md
    ├── q25-image-normalization-plan.md
    └── q25-kernel-diff-safety.md
```

Large firmware and extracted images should not be committed.

Add or preserve `.gitignore` entries:

```gitignore
firmware/
apks/
reference_devices/**/stock_firmware/
reference_devices/**/kernel_source/
reference_devices/**/extracted/
analysis/
*.img
*.bin
*.zip
*.7z
*.rar
*.payload.bin
*.new.dat
*.br
*.sparse
*.raw
*.dtb
*.dtbo
*.cpio
*.lz4
*.gz
*.xz
*.lzma
.q25ctl/
```

Commit only:

- code
- docs
- manifests
- hashes
- redacted reports
- small text extractions if safe

Do not commit:

- firmware blobs
- full boot images
- full super images
- modem images
- personal device dumps
- IMEI, Android ID, serial number, phone number, IMSI, ICCID, account data

---

## Host Tooling

The analysis tool should be Python-first and cross-platform where practical.

### Required tools

At minimum:

```text
python3
adb
fastboot
git
file
strings
sha256sum or shasum
```

### Strongly recommended Android image tools

Codex should detect these tools and print actionable install guidance if missing:

```text
unpack_bootimg
mkbootimg
avbtool
lpunpack
lpmake
simg2img
img2simg
brotli
dtc
dumpimage
binwalk
lz4
7z
```

Do not assume every host has AOSP build tools installed.

Build the tool so it can perform partial analysis if some optional tools are missing.

Example:

```text
PASS: adb found
PASS: fastboot found
WARN: lpunpack missing; cannot unpack dynamic super.img
WARN: dtc missing; cannot decompile DTB/DTBO
PASS: strings found; basic prop scan available
```

---

## New CLI Commands

Add these commands.

### Reference import

```bash
q25ctl reference import-moto-g72 \
  --kernel-repo https://github.com/MotorolaMobilityLLC/kernel-mtk \
  --tag MMI-S3SV32.45-24-3 \
  --device-tree-repo https://github.com/Moto-Mediatek-Unified/device_motorola_vicky
```

Expected behavior:

- clone or fetch Motorola kernel source into ignored local path
- checkout requested tag
- clone or fetch community device tree into ignored local path
- record commit/tag metadata
- write `reference_devices/moto_g72_vicky/source_manifest.yaml`
- do not commit source by default

### Q25 factory import

```bash
q25ctl firmware index --dir ./firmware/q25-factory
```

Expected behavior:

- find all image files
- detect Android dynamic partition artifacts
- detect boot/vendor_boot/dtbo/vbmeta/super images
- compute SHA256 hashes
- detect file sizes
- create local manifest

Output:

```text
.q25ctl/manifests/q25-factory-manifest.yaml
```

### Live Q25 dump

```bash
q25ctl compare live-dump --out ./analysis/q25/live
```

Expected behavior:

Collect:

```bash
adb shell getprop
adb shell pm list packages
adb shell pm list features
adb shell settings list global
adb shell settings list secure
adb shell settings list system
adb shell wm size
adb shell wm density
adb shell dumpsys display
adb shell dumpsys usb
adb shell dumpsys battery
adb shell dumpsys telephony.registry
adb shell dumpsys carrier_config
adb shell dumpsys ims
adb shell dumpsys bluetooth_manager
adb shell dumpsys location
adb shell cat /proc/cmdline
adb shell uname -a
adb shell cat /proc/version
adb shell zcat /proc/config.gz
adb shell lsmod
adb shell dmesg
```

Handle permission failures gracefully.

Redact sensitive fields by default.

### Extract Q25 artifacts

```bash
q25ctl compare extract-q25 \
  --firmware-dir ./firmware/q25-factory \
  --out ./analysis/q25/extracted
```

Expected behavior:

- unpack `boot.img`
- unpack `vendor_boot.img` if present
- unpack `dtbo.img` if possible
- unpack `super.img` if possible
- extract `system`, `vendor`, `product`, `odm`, `system_ext` props
- extract feature XML and sysconfig XML
- extract init scripts and fstab files
- extract kernel config if available
- index all extracted files

### Extract Moto G72 reference

```bash
q25ctl compare extract-moto-g72 \
  --reference-dir ./reference_devices/moto_g72_vicky \
  --out ./analysis/moto_g72/extracted
```

Expected behavior:

- parse kernel source config candidates
- parse device tree files
- parse BoardConfig/device.mk/proprietary-files.txt
- if a Moto G72 stock firmware package is supplied locally, extract props/features/ramdisk similarly
- do not require stock firmware to run source-level comparison

### Run complete diff

```bash
q25ctl compare run \
  --q25 ./analysis/q25/extracted \
  --moto ./analysis/moto_g72/extracted \
  --out ./analysis/reports/q25-vs-moto-g72.md
```

Generate one main report plus subreports:

```text
analysis/reports/
├── q25-vs-moto-g72-summary.md
├── q25-vs-moto-g72-props.md
├── q25-vs-moto-g72-features.md
├── q25-vs-moto-g72-kernel-config.md
├── q25-vs-moto-g72-dtbo.md
├── q25-vs-moto-g72-vendor-ramdisk.md
├── q25-vs-moto-g72-init-fstab.md
├── q25-normalization-candidates.md
└── q25-risk-register.md
```

---

## Analysis Buckets

Every diff finding should be classified into one of these buckets.

```text
A. Likely Q25 bug / tablet-base mistake
B. Likely generic Helio G99 phone difference
C. Q25 board-specific and should not be changed
D. Moto G72 board-specific and should not be copied
E. Potential normalization candidate
F. Risky / requires manual review
G. Not actionable
```

The classifier should start rule-based and conservative.

Do not automatically patch anything based only on a diff.

---

## Highest-Value Comparison Targets

### 1. Build props

Find Q25 prop sources in:

```text
system/build.prop
product/build.prop
vendor/build.prop
odm/build.prop
system_ext/build.prop
vendor/default.prop
ramdisk/default.prop
vendor_boot ramdisk prop files
```

Search for:

```text
Xelex
Xelex10_Ultra
tablet
ro.build.characteristics
ro.product.*
ro.product.build.*
ro.vendor.*
ro.odm.*
ro.system.*
ro.system_ext.*
ro.bootimage.*
ro.build.fingerprint
ro.build.description
ro.build.tags
ro.build.type
ro.build.version.security_patch
ro.vendor.build.security_patch
```

Flag the known-bad identity:

```properties
ro.product.build.fingerprint=Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys
```

Expected report section:

```markdown
## Q25 bad identity findings

- Found `Xelex10_Ultra` in product build fingerprint.
- Found `ro.build.characteristics=tablet` or equivalent if present.
- Found tablet-oriented model/name/device props if present.
- Recommend replacing with Q25 phone identity or selected spoof profile.
```

### 2. Feature XML and sysconfig

Search Q25 and Moto for XML files under:

```text
system/etc/permissions/
product/etc/permissions/
vendor/etc/permissions/
odm/etc/permissions/
system_ext/etc/permissions/

system/etc/sysconfig/
product/etc/sysconfig/
vendor/etc/sysconfig/
odm/etc/sysconfig/
system_ext/etc/sysconfig/
```

Diff for:

```text
android.hardware.type.tablet
android.hardware.type.television
android.hardware.type.automotive
android.hardware.telephony
android.hardware.telephony.gsm
android.hardware.telephony.data
android.hardware.telephony.messaging
android.hardware.telephony.calling
android.software.telecom
android.software.connectionservice
android.software.midi
android.software.device_admin
android.software.managed_users
android.hardware.usb.accessory
android.hardware.usb.host
android.hardware.bluetooth
android.hardware.bluetooth_le
android.hardware.location.gps
android.hardware.nfc
```

Q25 normalization candidates:

```xml
<unavailable-feature name="android.hardware.type.tablet" />
<feature name="android.hardware.telephony" />
<feature name="android.hardware.telephony.gsm" />
<feature name="android.hardware.telephony.data" />
<feature name="android.hardware.telephony.messaging" />
<feature name="android.hardware.telephony.calling" />
```

Do not blindly add NFC/fingerprint/camera features unless hardware exists and stock reports support.

### 3. Kernel config

Extract Q25 kernel config from live device if possible:

```bash
adb shell zcat /proc/config.gz
```

If unavailable, attempt extraction from boot image or use strings.

From Motorola source, find likely configs:

```text
arch/arm64/configs/
kernel/configs/
vendor configs
defconfig fragments
```

Compare for high-value areas:

```text
CONFIG_ANDROID_BINDER_IPC
CONFIG_ANDROID_BINDERFS
CONFIG_ANDROID_VENDOR_HOOKS
CONFIG_USB_CONFIGFS
CONFIG_USB_CONFIGFS_F_ACC
CONFIG_USB_CONFIGFS_F_MTP
CONFIG_USB_CONFIGFS_F_AUDIO_SRC
CONFIG_USB_CONFIGFS_F_MIDI
CONFIG_USB_CONFIGFS_F_FS
CONFIG_TYPEC
CONFIG_USB_PD
CONFIG_INPUT
CONFIG_INPUT_EVDEV
CONFIG_KEYBOARD_GPIO
CONFIG_KEYBOARD_MATRIX
CONFIG_INPUT_TOUCHSCREEN
CONFIG_TOUCHSCREEN_*
CONFIG_INPUT_MISC
CONFIG_PM_WAKELOCKS
CONFIG_PM_AUTOSLEEP
CONFIG_PM_DEBUG
CONFIG_PM_SLEEP
CONFIG_THERMAL
CONFIG_CPU_THERMAL
CONFIG_MTK_THERMAL
CONFIG_NETFILTER
CONFIG_INET
CONFIG_IPV6
CONFIG_BT
CONFIG_BT_HCIUART
CONFIG_CFG80211
CONFIG_NFC
CONFIG_DM_VERITY
CONFIG_DM_INIT
CONFIG_SECURITY_SELINUX
CONFIG_AUDIT
CONFIG_FUSE_FS
CONFIG_OVERLAY_FS
```

Important: kernel config differences are not direct patch instructions. They are clues.

Report format:

```markdown
## Kernel config differences

### USB / Android Auto relevant
- Q25: CONFIG_USB_CONFIGFS_F_ACC=n
- Moto: CONFIG_USB_CONFIGFS_F_ACC=y
- Interpretation: possible Android Auto / accessory-mode relevance. Requires manual validation before kernel work.

### Input relevant
...

### Power / suspend relevant
...
```

### 4. DTB / DTBO / device tree

Extract or decompile Q25 DTBO if possible:

```bash
dtc -I dtb -O dts -o q25.dts q25.dtb
```

For Q25, identify:

```text
model
compatible
chosen
reserved-memory
memory
aliases
panel
dsi
lcm
touchscreen
keyboard
gpio-keys
input
battery
charger
typec
usb
thermal-zones
modem
nfc
sensors
camera
```

For Moto G72 source, search DTS/DTSI files for:

```text
vicky
mt6789
g99
lcm
panel
touchscreen
charger
usb
typec
thermal
```

Report which nodes are generic MT6789 and which are board-specific.

Do not copy Moto DTS to Q25. Use it for reference only.

### 5. Vendor boot ramdisk / init / fstab

Unpack Q25 `vendor_boot.img` and `boot.img` ramdisks.

Compare against Moto source/firmware if available.

Focus on:

```text
fstab.*
init*.rc
ueventd*.rc
default.prop
prop.default
init.environ.rc
init.hardware.rc
init.mt*.rc
init.connectivity.rc
init.modem.rc
init.usb.rc
init.project.rc
```

Search for:

```text
avb
verity
forceencrypt
metadata
logical
first_stage_mount
latemount
vendor_dlkm
odm_dlkm
persist
nvdata
nvram
modem
ims
radio
ril
usb
mtp
adb
accessory
```

Potential high-value report findings:

- Q25 disables or misconfigures Android USB accessory mode.
- Q25 has tablet-oriented USB defaults.
- Q25 fstab/AVB flags complicate custom image patching.
- Q25 init scripts expose Xelex tablet project names.
- Q25 lacks phone-specific init services that Moto has.

Do not automatically patch init/fstab without a specific tested reason.

### 6. Telephony / IMS / CarrierConfig

Extract and compare:

```text
product/etc/CarrierConfig/
vendor/etc/CarrierConfig/
system_ext/etc/CarrierConfig/
vendor/etc/permissions/
product/etc/permissions/
system_ext/priv-app/
vendor/app/
```

Search packages:

```text
ims
ImsService
CarrierConfig
CarrierServices
TeleService
Telecom
MmsService
CellBroadcast
```

Live Q25 dumps:

```bash
adb shell dumpsys carrier_config
adb shell dumpsys ims
adb shell dumpsys telephony.registry
adb shell getprop | grep -iE 'ril|ims|volte|vowifi|wfc|carrier'
adb shell pm list packages | grep -iE 'ims|carrier|tele|mms|cellbroadcast'
```

Expected report:

```markdown
## Telephony/IMS findings

- Does Q25 expose telephony features?
- Does Q25 have IMS packages?
- Does Q25 have CarrierConfig?
- Does Q25 store phone number/MSISDN in unusual location?
- Which fixes are post-boot provisioning vs image-level fixes?
```

### 7. USB / Android Auto

Android Auto needs sane Google stack plus USB accessory/data behavior.

Compare:

```text
USB config props
init.usb.rc
sys.usb.config
persist.sys.usb.config
USB gadget functions
accessory support
MTP/PTP/RNDIS defaults
```

Live checks:

```bash
adb shell dumpsys usb
adb shell getprop sys.usb.config
adb shell getprop persist.sys.usb.config
adb shell pm list packages | grep -i gearhead
```

Report likely Android Auto blockers:

- Google app disabled
- Android Auto missing
- Maps missing
- USB accessory mode unavailable
- battery restrictions killing Google stack
- phone identity not normalized

### 8. Input / keyboard / trackpad

Q25 has a physical keyboard; Moto G72 does not. Therefore Moto is not a direct input reference.

Use kernel diff only for generic input stack sanity:

```text
CONFIG_INPUT
CONFIG_INPUT_EVDEV
CONFIG_KEYBOARD_MATRIX
CONFIG_KEYBOARD_GPIO
CONFIG_INPUT_MISC
```

For Q25, extract:

```text
vendor/usr/keylayout/
vendor/usr/keychars/
system/usr/keylayout/
product/usr/keylayout/
odm/usr/keylayout/
```

Live:

```bash
adb shell ls -R /vendor/usr/keylayout /system/usr/keylayout /product/usr/keylayout /odm/usr/keylayout
adb shell getevent -lp
adb shell dumpsys input
```

Report:

- keyboard device names
- keylayout files used
- missing/odd key mappings
- Alt/Sym/Shift handling candidates
- trackpad input device classification

This should feed a separate `keyboard profile` task.

---

## Patch Candidate Categories

The reports should classify fixes into these patch layers.

### Image-level safe-ish patches

These are plausible to bake into a normalized Q25 image:

```text
build props
feature XML
sysconfig XML
default app config where safe
permissions XML
non-user-specific display defaults
keylayout/keychars if tested
vendor/product overlays if tested
```

### First-boot ADB provisioning

These should remain post-boot, not baked into images:

```text
Android ID reset
Google Play Services clear
Google Messages clear
Carrier Services clear
rcs_phone_number setting
bugle_rcs_enabled setting
Messages aspect-ratio compat flags
default app role selection if user-specific
battery whitelisting
notification permissions
```

### Never bake

Do not bake:

```text
IMEI
phone number
Android ID
Google account
OAuth tokens
carrier account details
user APKs unless explicitly supplied
personal device identifiers
```

### Risky / manual review

Manual review required before changing:

```text
kernel config
DTBO
fstab
AVB/vbmeta
vendor_boot ramdisk
init scripts
modem/radio configuration
IMS APKs/blobs
Camera HAL/blobs
thermal policy
battery/charger configs
```

---

## Normalization Output Target

The diff should produce a machine-readable list of candidate changes.

Example:

```yaml
normalization_candidates:
  - id: q25_bad_tablet_fingerprint
    severity: high
    category: props
    current: "Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys"
    recommendation: "Replace/override with phone profile; start with minimal_phone, then moto_g72_light if needed."
    patch_layer: "image_or_systemless"
    risk: "medium"
    requires_test: true

  - id: q25_tablet_feature
    severity: high
    category: feature_xml
    current: "android.hardware.type.tablet present"
    recommendation: "Mark tablet feature unavailable and assert telephony features."
    patch_layer: "image_or_systemless"
    risk: "low_medium"
    requires_test: true

  - id: q25_usb_accessory_config
    severity: medium
    category: kernel_or_init
    current: "TBD"
    recommendation: "Compare with Moto G72 and test Android Auto wired."
    patch_layer: "manual_review"
    risk: "high"
    requires_test: true
```

---

## Reports to Generate

### `q25-vs-moto-g72-summary.md`

Must include:

- executive summary
- what files were available
- what tools were missing
- Q25 firmware version/build detected
- Moto G72 source/tag/commit detected
- top 10 actionable findings
- top 10 risks
- next actions

### `q25-vs-moto-g72-props.md`

Must include:

- all Q25 prop files found
- all Moto prop files found, if stock firmware supplied
- `Xelex` / `Xelex10_Ultra` occurrences
- `tablet` occurrences
- identity recommendation
- minimal patch proposal
- Moto G72 light profile proposal

### `q25-vs-moto-g72-features.md`

Must include:

- all feature XML files found
- tablet feature status
- telephony feature status
- USB, Bluetooth, GPS, NFC status
- compare against Moto and Android phone expectations
- patch proposal

### `q25-vs-moto-g72-kernel-config.md`

Must include:

- Q25 config source used
- Moto config source used
- diff summary
- grouped deltas for USB/input/power/thermal/security/network
- warnings that kernel config is not direct patch instruction

### `q25-vs-moto-g72-dtbo.md`

Must include:

- Q25 DTBO extraction status
- major Q25 board nodes
- Moto DTS reference files if found
- board-specific differences
- do-not-copy warning

### `q25-vs-moto-g72-vendor-ramdisk.md`

Must include:

- boot/vendor_boot unpack status
- init files found
- fstab files found
- AVB/dm-verity flags found
- USB/init findings
- modem/IMS/init findings
- high-risk change warnings

### `q25-normalization-candidates.md`

Must include:

- exact candidate fixes
- patch layer
- risk level
- test plan
- rollback plan

### `q25-risk-register.md`

Must include:

- bricking risks
- bootloop risks
- modem/NVRAM risks
- AVB/vbmeta risks
- Play Integrity expectations
- user-data/privacy risks
- rollback requirements

---

## Identity Profile Recommendations

Build identity analysis should support profiles.

### Profile 1: `minimal_phone`

Purpose: fix only phone/tablet classification.

```properties
ro.build.characteristics=phone
```

Feature XML:

```xml
<unavailable-feature name="android.hardware.type.tablet" />
<feature name="android.hardware.telephony" />
<feature name="android.hardware.telephony.gsm" />
<feature name="android.hardware.telephony.data" />
<feature name="android.hardware.telephony.messaging" />
<feature name="android.hardware.telephony.calling" />
```

### Profile 2: `moto_g72_light`

Purpose: use a same-SoC real-phone identity without full fingerprint spoofing.

Start conservative:

```properties
ro.product.manufacturer=motorola
ro.product.brand=motorola
ro.product.model=moto g72
```

Possibly after testing:

```properties
ro.product.device=vicky
ro.product.name=vicky
```

Do not spoof full fingerprint until the minimal/light profile has been tested.

### Profile 3: `moto_g72_full_experimental`

Purpose: full Moto G72 fingerprint spoofing if light profile fails.

This is experimental and higher risk because it may create mismatch between:

```text
Moto identity
Q25/Xelex vendor blobs
Q25 kernel
Q25 board
Q25 actual Android build level
AVB state
```

Codex should implement this behind explicit flags only:

```bash
q25ctl identity apply --profile moto_g72_full_experimental --confirm-risk
```

### Profile 4: `pixel7_panther_fallback`

Purpose: last-resort Google compatibility fallback.

Do not default to this. It is less hardware-plausible.

---

## Integration With Image Patcher

This kernel/reference analysis should feed the factory image patcher.

Expected future commands:

```bash
q25ctl image unpack --firmware-dir ./firmware/q25-factory
q25ctl image patch --profile minimal_phone
q25ctl image patch --profile moto_g72_light
q25ctl image repack
q25ctl image flash --method fastbootd
q25ctl image flash --method spflashtool
```

The diff module should produce candidate patch instructions, not directly mutate images unless an explicit `image patch` command consumes the reviewed candidates.

Flow:

```text
compare/diff
→ report
→ user/developer review
→ patch candidate approval
→ image patch
→ flash on test device
→ first-boot provisioning
→ validation
```

---

## Safety Rules for Q25 Image Patching

Before any image patch command:

1. Verify source firmware hash.
2. Verify current device build.
3. Confirm patched image corresponds to current firmware.
4. Create restore package or point to stock factory flash kit.
5. Never touch NVRAM/NVDATA/IMEI partitions.
6. Never patch modem/radio images without explicit expert review.
7. Never patch preloader/lk unless recovering with known-good factory tools.
8. Do not relock bootloader after modified images unless the AVB chain is understood and tested.
9. Keep a full stock restore path.
10. Generate a report of every changed file.

---

## Expected First Implementation Milestones

### Milestone 1: skeleton and manifests

Implement:

```bash
q25ctl reference import-moto-g72
q25ctl firmware index
q25ctl compare live-dump
```

Acceptance:

- can clone/fetch Moto kernel/device-tree references
- can index Q25 factory folder
- can dump live Q25 state
- produces manifests and logs

### Milestone 2: prop and feature extraction

Implement:

```bash
q25ctl compare extract-props
q25ctl compare extract-features
q25ctl compare diff-props
q25ctl compare diff-features
```

Acceptance:

- detects `Xelex10_Ultra`
- detects tablet/phone characteristics
- detects tablet feature XML
- detects telephony feature XML
- writes `q25-vs-moto-g72-props.md`
- writes `q25-vs-moto-g72-features.md`

This is the highest priority because it directly affects RCS/Google/Android Auto.

### Milestone 3: boot/vendor_boot/super extraction

Implement:

```bash
q25ctl compare extract-q25 --firmware-dir ...
```

Acceptance:

- unpacks boot image if tools exist
- unpacks vendor_boot if tools exist
- unpacks super/dynamic partitions if tools exist
- degrades gracefully if tools missing
- records missing tool guidance

### Milestone 4: kernel config diff

Implement:

```bash
q25ctl compare diff-kernel-config
```

Acceptance:

- obtains Q25 config from `/proc/config.gz` if available
- finds Moto config candidates
- outputs grouped diff
- marks findings as reference-only

### Milestone 5: DTBO/DTS and vendor ramdisk reports

Implement:

```bash
q25ctl compare diff-dtbo
q25ctl compare diff-vendor-ramdisk
```

Acceptance:

- identifies DTBO extraction status
- extracts init/fstab files
- reports AVB/fstab/USB/init/modem-relevant differences
- does not create automatic patches

### Milestone 6: normalization candidate generation

Implement:

```bash
q25ctl compare candidates
```

Acceptance:

- emits YAML/JSON candidate list
- classifies risk and patch layer
- includes test plan and rollback notes
- supports later `q25ctl image patch`

### Milestone 7: report bundle

Implement:

```bash
q25ctl compare report --bundle
```

Acceptance:

- creates a redacted report bundle
- includes summary, props, features, kernel config, DTBO, vendor ramdisk, normalization candidates, risk register
- safe to paste into ChatGPT/Codex/GitHub issue after redaction

---

## Suggested Internal Data Models

### Firmware artifact

```python
@dataclass
class FirmwareArtifact:
    path: Path
    relative_path: str
    filename: str
    size_bytes: int
    sha256: str
    artifact_type: str  # boot, vendor_boot, dtbo, vbmeta, super, system, vendor, product, odm, unknown
    sparse: bool | None = None
    notes: list[str] = field(default_factory=list)
```

### Prop finding

```python
@dataclass
class PropFinding:
    key: str
    value: str
    source_file: str
    side: str  # q25, moto_g72
    severity: str
    category: str
    recommendation: str | None = None
```

### Feature finding

```python
@dataclass
class FeatureFinding:
    feature_name: str
    source_file: str
    status: str  # present, unavailable, missing, unknown
    side: str
    category: str
    recommendation: str | None = None
```

### Normalization candidate

```python
@dataclass
class NormalizationCandidate:
    id: str
    severity: str
    category: str
    current: str
    recommendation: str
    patch_layer: str
    risk: str
    requires_test: bool
    rollback: str
```

---

## Redaction Requirements

All live dumps and support bundles must redact:

```text
IMEI
IMSI
ICCID
phone number
Android ID
serial number
Wi-Fi SSIDs
MAC addresses
Bluetooth addresses
email addresses
Google account names
OAuth/account tokens
SIM identifiers
```

Default behavior must be redacted.

Require explicit flag for sensitive raw dumps:

```bash
q25ctl compare live-dump --include-sensitive
```

---

## Test Plan

### Unit tests

Implement tests for:

- artifact classification
- SHA256 generation
- prop parsing
- XML feature parsing
- redaction
- kernel config diff grouping
- normalization candidate classification
- report generation

### Fixture tests

Create small text fixtures:

```text
tests/fixtures/q25_props_bad_xelex.txt
tests/fixtures/moto_g72_props.txt
tests/fixtures/q25_features_tablet.xml
tests/fixtures/moto_features_phone.xml
tests/fixtures/q25_kernel_config.txt
tests/fixtures/moto_kernel_config.txt
```

Expected assertions:

- `Xelex10_Ultra` is detected
- tablet feature is detected
- missing telephony feature is flagged
- Moto G72 profile recommendation is generated
- sensitive values are redacted

### Dry-run support

Every command should support:

```bash
--dry-run
--verbose
--json
```

---

## First Prompt to Give Codex/OpenCode

Use this as the starting implementation prompt:

```text
You are working in the q25-provisioner repo. Add a new comparison/reference-analysis subsystem for Zinwa Q25 vs Motorola Moto G72 (vicky).

Goal:
Use Moto G72 as a same-SoC Helio G99 real-phone reference to identify Q25 firmware mistakes, especially the Xelex10_Ultra tablet identity, bad phone/tablet feature declarations, and kernel/vendor/init differences relevant to RCS, Play Store compatibility, Android Auto, USB, input, power, and telephony.

Do not flash or suggest flashing Moto G72 firmware onto Q25. The Moto G72 is only a reference.

Implement the initial skeleton and first two milestones:
1. `q25ctl reference import-moto-g72`
2. `q25ctl firmware index`
3. `q25ctl compare live-dump`
4. prop extraction/diff
5. feature XML extraction/diff
6. Markdown reports for props/features and a summary report

References:
- Motorola kernel MTK repo: https://github.com/MotorolaMobilityLLC/kernel-mtk
- Moto G72 example kernel tag: https://github.com/MotorolaMobilityLLC/kernel-mtk/releases/tag/MMI-S3SV32.45-24-3
- Moto G72 community device tree: https://github.com/Moto-Mediatek-Unified/device_motorola_vicky
- Q25 wiki: https://wiki.kruwusty.dev/Home
- Q25 Root Notion: https://duc1607.notion.site/Root-2b4709b7d17c80f1bdf2d5f2ac292924
- Q25 Tutorials Notion: https://duc1607.notion.site/Q25-Tutorials-2a5709b7d17c8086a351c999e13f5551

If any Notion or firmware reference cannot be fetched, do not guess. Add a clear TODO and ask the user for MHT/HTML/Markdown export or local firmware path.

Important known Q25 issue:
The stock Q25 firmware appears to expose this tablet/base identity:
ro.product.build.fingerprint=Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys

The reports should detect this and recommend a phone identity normalization path:
- minimal_phone first
- moto_g72_light second
- moto_g72_full_experimental only behind explicit risk confirmation
- pixel7 fallback only as last resort

Build with safety:
- do not commit firmware blobs
- do not commit extracted images
- redact live device identifiers by default
- do not touch IMEI/NVRAM/NVDATA/modem/preloader
- generate reports, not automatic patches, in this phase
```

---

## Final Expected Outcome

After this work, the project should be able to answer:

1. Exactly where does Q25 expose `Xelex10_Ultra`?
2. Which Q25 files make it look like a tablet?
3. Which phone/telephony features are missing or wrong?
4. How does a real Helio G99 phone declare phone identity and telephony capability?
5. Are there Q25 kernel config gaps relevant to USB/Android Auto/input/power?
6. Are there suspicious Q25 vendor ramdisk/fstab/init differences?
7. What fixes are safe to bake into a normalized Q25 image?
8. What fixes should remain first-boot provisioning?
9. What is risky and should not be touched?
10. What should be tested before moving from KernelSU runtime fix to patched factory image?

The key deliverable is not a new kernel yet.

The key deliverable is a **structured evidence report** that turns “Zinwa shipped a shoddy tablet-derived OTA” into a concrete, testable normalization plan.
