# Identity & Integrity — Revised Implementation Plan v2

**Goal**: Merge the kernel-analysis-based identity normalization with the ben-fix attestation pipeline to produce a fully automated Q25 provisioning flow that passes Play Integrity (BASIC + DEVICE) and enables RCS/Wallet/Play Store.

---

## Overview: Two Branches

```
                    ┌─────────────────────────┐
                    │   KernelSU root state    │
                    └───────────┬─────────────┘
                                │
              ┌─────────────────┴─────────────────┐
              ▼                                    ▼
   ┌─────────────────────┐              ┌─────────────────────┐
   │  BRANCH A: Baseline │              │  BRANCH B: Full     │
   │  Moto G72 identity  │              │  ben-fix automation │
   │  + finishing touches│              │                     │
   └─────────┬───────────┘              └─────────┬───────────┘
             │                                    │
             │  q25_phone_identity module         │  ZygiskNext
             │  + moto_g72 profile                │  + PIF
             │  + USB/feature fixes               │  + Tricky Store + keybox
             │  + Tricky Store (keybox)           │  + COPG (Pixel XL)
             │  + COPG (Pixel XL)                 │  + PlaycurlNEXT
             │  + PIF (fingerprint)               │  + KSU uninstall + unmount
             │                                    │
             ▼                                    ▼
   ┌─────────────────────┐              ┌─────────────────────┐
   │  Strong identity    │              │  Full attestation   │
   │  foundation +       │              │  pipeline           │
   │  optional integrity │              │  (less identity     │
   │  enhancements       │              │   normalization)    │
   └─────────────────────┘              └─────────────────────┘
```

---

## BRANCH A: Moto G72 Kernel Baseline + Ben-fix Finishing Touches

**Philosophy**: Start with the hardware-plausible Moto G72 identity (same MT6789 SoC), fix the Q25's tablet-heritage mistakes, then add only the attestation pieces needed.

### Why Moto G72 as baseline

- Same SoC: MediaTek Helio G99 / MT6789
- Same kernel lineage: Linux 5.10.x, MTK ALPS build system
- Same `ro.board.first_api_level=31`
- Moto G72 is a real telephony-first phone with proper feature declarations
- Our kernel diff analysis (docs/13-q25-moto-g72-kernel-diff-codex-handoff.md + analysis-pro.md) maps the exact gaps
- Hardware-plausible identity has better long-term attestation prospects than arbitrary spoofing

### Phase A1: Identity Foundation (already built)

```
q25_phone_identity KSU module:
├── module.prop
├── system.prop                    → ro.build.characteristics=phone
├── post-fs-data.sh                → resetprop chain (profile-aware)
├── service.sh                     → Late-stage USB fix
├── system/etc/permissions/
│   └── q25_handset_override.xml   → Feature declarations
└── config/
    ├── profile.conf                → active_profile=moto_g72
    └── state.json                  → Runtime state
```

**What's already done:**
- `ro.build.characteristics=phone` enforcement
- Tablet feature removal
- Telephony features (gsm, data, messaging, calling, ims) declared
- USB accessory/host features declared
- Device attestation features declared
- Signal-cheating props disabled
- USB charge-only default fixed
- Moto G72 profile: manufacturer/brand/model/device overrides
- Full fingerprint option for moto_g72

**What to add:**
(See Phase A2 below)

### Phase A2: Moto G72 Profile Hardening

Add these to the `moto_g72` profile in `post-fs-data.sh`:

```sh
# Security patch (match Moto G72 A12 release)
resetprop ro.build.version.security_patch "2024-08-01"
resetprop ro.vendor.build.security_patch "2024-08-01"

# Single-SDK fingerprint consistency (SDK 31 to match vendor HALs)
# Already in full_fingerprint mode, but make default for moto_g72:
resetprop ro.build.version.sdk 31

# Board platform (consistency fix)
resetprop ro.board.platform mt6789
resetprop ro.product.board vicky

# First API level (consistency)
resetprop ro.product.first_api_level 31
```

### Phase A3: Ben-fix Attestation Layer

Add a new KSU module: `modules/q25_attestation/`

```
modules/q25_attestation/
├── module.prop
├── post-fs-data.sh
├── service.sh                       # Post-boot attestation setup
├── system/etc/security/
│   └── yk50.xml                     # Hardware keybox (from ben-fix)
└── config/
    └── attestation.conf             # Attestation configuration
```

**CLI command**: `q25ctl attestation deploy` — pushes the attestation module and keybox

```python
def cmd_attestation_deploy(runner, state):
    """Deploy attestation layer (Tricky Store + keybox)."""
    # 1. Push TrickyStore module ZIP, extract to /data/adb/modules/
    # 2. Push yk50.xml keybox to Tricky Store's keybox directory
    # 3. Write Tricky Store config (security_patch, selected apps)
    # 4. Configure COPG to set Play packages as Pixel XL
    # 5. Verify key attestation via KeyAttestation app check
```

### Phase A4: Automated PIF Fingerprint Refresh

```python
def cmd_attestation_refresh(runner, state):
    """Fetch and apply fresh working device fingerprint."""
    # 1. Fetch latest PIF print from upstream source
    # 2. Write to PIF config
    # 3. Optionally: validate against Play Integrity API
```

### Phase A5: CLI Integration

```bash
# Deploy baseline identity
q25ctl identity apply --profile moto_g72 --full-fingerprint

# Deploy attestation layer
q25ctl attestation deploy --keybox yk50

# Refresh fingerprint
q25ctl attestation refresh

# Verify full chain
q25ctl attestation verify
```

**Expected outcome for Branch A**:
- ✅ Device is recognized as a phone (not tablet)
- ✅ RCS in Google Messages works
- ✅ Play Store listings are phone-compatible
- ✅ BASIC + DEVICE integrity passes (with PIF)
- ⚡ STRONG integrity sometimes passes (depends on keybox status)
- ⚡ Android Auto may work (USB accessory feature declared)

---

## BRANCH B: Full Ben-fix Automation

**Philosophy**: Automate the exact manual procedure from `Play Integrity Instructions.txt` as faithfully as possible. This leverages the community-proven toolchain without trying to replace its components.

### Phase B1: Module Catalog

Create `q25ctl/attestation/` with a module catalog:

```python
BENFIX_MODULES = {
    "zygisk_next": {
        "source": "analysis/ben-fix/Play Integrity 12080221/Zygisk Next-v1.3.2.zip",
        "dest": "/data/adb/modules/zygisk_next",
        "required": True,
    },
    "play_integrity_fork": {
        "source": "analysis/ben-fix/Play Integrity 12080221/Play Integrity Fork-v16-1.zip",
        "dest": "/data/adb/modules/playintegrityfix",
        "required": True,
    },
    "tricky_store": {
        "source": "analysis/ben-fix/Play Integrity 12080221/Tricky Store-v1.4.1-1.zip",
        "dest": "/data/adb/modules/tricky_store",
        "required": True,
    },
    "tricky_addon": {
        "source": "analysis/ben-fix/Play Integrity 12080221/TrickyAddonModule-v4.3.zip",
        "dest": "/data/adb/modules/tricky_addon",
        "required": True,
    },
    "playcurl_next": {
        "source": "analysis/ben-fix/Play Integrity 12080221/playcurlNEXT-patched-a1.zip",
        "dest": "/data/adb/modules/playcurl_next",
        "required": False,
        "note": "Install LAST, after verifying integrity passes without it",
    },
}

KEYBOX_PATH = "analysis/ben-fix/yk50.xml"
KEYBOX_DEST = "/data/adb/tricky_store/keybox.xml"

TRICKY_STORE_TARGETS = [
    "com.google.android.gms",          # Play Services
    "com.google.android.gsf",          # Services Framework
    "com.android.vending",             # Play Store
    "com.google.android.apps.walletnfcrel",  # Wallet
    "com.google.android.apps.messaging",     # Messages (RCS)
]

KSU_APPS_TO_UNMOUNT = [
    "com.google.android.gms",          # Unmount Play Services
    "com.topjohnwu.magisk",            # If Magisk detected
]

COPG_PIXEL_XL_PACKAGES = [
    ("com.android.vending", "Pixel XL"),
    ("com.google.android.gms", "Pixel XL"),
    ("com.google.android.gsf", "Pixel XL"),
    ("com.google.android.apps.walletnfcrel", "Pixel XL"),
]

APPS_TO_VERIFY = [
    "analysis/ben-fix/Play Integrity 12080221/KeyAttestation-v1.8.4-Vision.apk",
    "analysis/ben-fix/Play Integrity 12080221/native-root-detector-v7.6.1.apk",
]
```

### Phase B2: Command Implementation

```bash
# One-shot ben-fix deploy
q25ctl benfix deploy
```

This one command should:
1. Push and install all 5 module ZIPs
2. Deploy the yk50.xml keybox to Tricky Store
3. Write Tricky Store target list config
4. Configure COPG device spoofing
5. Set KSU unmount rules for Play Services
6. Install verification APKs
7. Reboot

```bash
# Post-reboot verification
q25ctl benfix verify
```

This should:
1. Check key attestation is valid
2. Verify native root detector shows normal environment
3. Verify Play Store shows device as certified
4. Trigger Play Integrity check via debug menu
5. Report BASIC/DEVICE/STRONG status

```bash
# Automatic fingerprint refresh
q25ctl benfix refresh
```

### Phase B3: KSU Uninstall Automation

The ben-fix procedure requires uninstalling the KSU Manager app after setup. The CLI should:

```python
def cmd_benfix_post_reboot(runner, state):
    """Post-reboot steps: uninstall KSU manager, verify integrity."""
    # Wait for boot
    wait_for_boot(runner)

    # Verify key attestation
    key_ok = check_key_attestation(runner)
    if not key_ok:
        print("WARN: Key attestation may not be valid")

    # Uninstall KSU Manager
    adb_shell(runner, "pm uninstall me.weishu.kernelsu", root=True)

    # Wait and verify root detection
    root_ok = check_native_root_detector(runner)

    # Verify Play Integrity
    integrity = check_play_integrity(runner)
    print(f"Play Integrity: BASIC={integrity['basic']}, DEVICE={integrity['device']}, STRONG={integrity['strong']}")

    return EXIT_SUCCESS
```

---

## Comparison: Branch A vs Branch B

| Aspect | Branch A (Moto G72 Baseline) | Branch B (Full ben-fix) |
|---|---|---|
| **Identity normalization** | ✅ Deep — kernel analysis, Moto G72 ref, proper phone features | ❌ Shallow — relies on COPG/Pixel XL spoofing |
| **USB/Android Auto** | ✅ USB defaults fixed, accessory declared | ❌ Not addressed |
| **Play Integrity BASIC** | ✅ (with PIF) | ✅ |
| **Play Integrity DEVICE** | ✅ (with PIF + moto_g72 fingerprint) | ✅ |
| **Play Integrity STRONG** | ⚡ Depends on keybox | ⚡ Depends on keybox |
| **RCS in Messages** | ✅ (phone identity + telephony) | ⚡ May work (Pixel XL identity) |
| **Play Store cert** | ✅ (with COPG Pixel XL) | ✅ |
| **App compatibility** | ✅ (with COPG Pixel XL) | ✅ |
| **Root hiding** | ⚠️ Not built-in (need unmount config) | ✅ (unmount + uninstall KSU) |
| **Hardware plausibility** | ✅ Moto G72 = same SoC, same SDK | ❌ Pixel 7 = Tensor, different SoC |
| **Sustainability** | ✅ Static profile, no refresh needed | ⚡ Needs periodic PIF fingerprint refresh |
| **Keybox dependency** | ⚡ Optional (needed for STRONG only) | ⚡ Required for DEVICE and STRONG |

---

## Implementation Plan — Execution Order

### Week 1: Branch A Foundation

```
Turn A1: Create q25_attestation/ KSU module stub
         - module.prop, attestation.conf
         - Directory structure for keybox, config

Turn A2: Implement q25ctl attestation deploy
         - Push attestation module to /data/adb/modules/
         - Deploy yk50.xml keybox
         - Write Tricky Store target app config

Turn A3: Enhance moto_g72 profile in q25_phone_identity
         - Add security patch consistency
         - Add board platform/board assignments
         - Add first_api_level consistency

Turn A4: Implement q25ctl attestation verify
         - Key attestation check (KeyAttestation APK)
         - Native root detection check
         - Play Integrity API check
         - Report pass/fail for BASIC/DEVICE/STRONG

Turn A5: Integration tests
         - Full flow: identity apply → attestation deploy → reboot → verify
         - Verify RCS works in Google Messages
         - Verify Play Store is certified
```

### Week 2: Branch B Automation

```
Turn B1: Implement q25ctl benfix deploy (one-shot)
         - Parse ben-fix module catalog
         - Push and extract all module ZIPs
         - Deploy keybox
         - Write Tricky Store config
         - Configure COPG Pixel XL
         - Set KSU unmount rules

Turn B2: Implement q25ctl benfix verify
         - Post-reboot verification steps
         - Key attestation validation
         - Play Integrity API check
         - Auto-remediation recommendations

Turn B3: Implement q25ctl benfix refresh
         - PIF fingerprint fetch and apply
         - PlaycurlNEXT integration

Turn B4: Implement KSU uninstall automation
         - Safe KSU Manager uninstall
         - Verification that root hide is working
         - Play Store certification check

Turn B5: End-to-end tests
         - Both branches tested independently
         - Combined flow: baseline identity + ben-fix attestation
         - Regression: existing identity commands still work
```

---

## Safety Constraints

1. **Never commit the yk50.xml keybox to version control** — it contains real hardware attestation private keys. It's already in `analysis/ben-fix/` which is gitignored.

2. **Keybox distribution**: The CLI should load the keybox from a local path (`--keybox <path>`) or expect it in a standard location. Never embed key material in code.

3. **IMEI/NVRAM safety**: None of these steps touch modem, nvram, or IMEI partitions.

4. **Rollback path**: Every deployment command should record the pre-deployment state so `q25ctl identity rollback` can reverse changes.

5. **Uninstall safety**: The KSU Manager uninstall step must be confirmable (`--confirm UNINSTALL-KSU`).

6. **Module conflicts**: Before deploying attestation modules, check for existing conflicting modules and warn.

---

## State Machine Updates

Add to `DEFAULT_STAGES`:

```python
"attestation_deploy": STAGE_STATUS_PENDING,
"attestation_verify": STAGE_STATUS_PENDING,
"benfix_deploy": STAGE_STATUS_PENDING,
"benfix_verify": STAGE_STATUS_PENDING,
```

Add to `DEFAULT_SCHEMA`:

```python
"attestation": {
    "keybox_source": None,
    "keybox_deployed": False,
    "tricky_store_configured": False,
    "pif_fingerprint": None,
    "pif_last_refresh": None,
    "integrity_basic": None,
    "integrity_device": None,
    "integrity_strong": None,
},
```
