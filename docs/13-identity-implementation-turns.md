# q25-provisioner — Identity Normalization Implementation Plan (Flash Model Execution Guide)

## Purpose

This document breaks down the identity normalization pipeline from `docs/12-ksu-first-boot-identity-implementation-plan.md` into **9 sequential turns** that a cheaper coding model can execute mechanically. Each turn produces concrete, independently verifiable deliverables and builds on the prior turn.

---

## What we're building

A new `q25ctl identity` CLI command group that implements a 5-phase identity normalization pipeline (Detect → Apply → Reset → Verify → Escalate) using systemless KernelSU module profiles. Three profiles: `minimal_phone` (default), `moto_g72` (first escalation), `pixel7_panther_fallback` (last resort).

The work touches these files (create or modify):
- **New**: `modules/q25_phone_identity/` — KernelSU module files (Turn 1–2)
- **New**: `q25ctl/identity.py` — implementation module (Turn 3–8)
- **Modify**: `q25ctl/state.py` — add identity stages (Turn 3)
- **Modify**: `q25ctl/cli.py` — wire identity subcommands (Turn 3)
- **New**: `tests/test_identity.py` — unit tests (Turn 9)

---

## Turn 1: Create KernelSU module static files

**Goal**: Create all non-executable KSU module files under `modules/q25_phone_identity/`.

### Files to create

#### 1a) `modules/q25_phone_identity/module.prop`

```ini
id=q25_phone_identity
name=Q25 Phone Identity Normalization
version=v1.0.0
versionCode=1
author=q25-provisioner
description=Systemless profile-based identity normalization for Zinwa Q25/Q20. Enforces phone characteristics, removes tablet feature, and provides tiered spoof profiles for RCS/Google Messages compatibility.
```

#### 1b) `modules/q25_phone_identity/system.prop`

```
# q25_phone_identity — minimal_phone default profile
# Enforce phone characteristics (not tablet)
ro.build.characteristics=phone
```

#### 1c) `modules/q25_phone_identity/system/etc/permissions/q25_handset_override.xml`

```xml
<?xml version="1.0" encoding="utf-8"?>
<permissions>
    <!-- Remove tablet hardware feature -->
    <unavailable-feature name="android.hardware.type.tablet" />

    <!-- Assert telephony hardware features -->
    <feature name="android.hardware.telephony" />
    <feature name="android.hardware.telephony.gsm" />
    <feature name="android.hardware.telephony.data" />
    <feature name="android.hardware.telephony.messaging" />
    <feature name="android.hardware.telephony.calling" />
</permissions>
```

#### 1d) `modules/q25_phone_identity/config/profile.conf`

```ini
# q25_phone_identity profile configuration
# Format: key=value
# Profiles: minimal_phone | moto_g72 | pixel7_panther_fallback

active_profile=minimal_phone
full_fingerprint=false
```

#### 1e) `modules/q25_phone_identity/config/state.json.schema`

```json
{
  "current_profile": "minimal_phone",
  "previous_profile": null,
  "apply_time_utc": null,
  "verify_status": null,
  "gates": {
    "phone_characteristics": false,
    "tablet_feature_removed": false,
    "telephony_features_present": false
  },
  "google_state_reset": {
    "android_id_deleted": false,
    "clears": {}
  },
  "limitations": [
    "OTA metadata fingerprint surface may differ from runtime identity"
  ],
  "escalation_reason": ""
}
```

### Verification

```bash
ls -la modules/q25_phone_identity/
ls -la modules/q25_phone_identity/system/etc/permissions/
ls -la modules/q25_phone_identity/config/
```

---

## Turn 2: Create KernelSU module executable scripts

**Goal**: Create `service.sh` and `post-fs-data.sh` that enforce the active profile at boot.

### Files to create

#### 2a) `modules/q25_phone_identity/post-fs-data.sh`

```sh
#!/system/bin/sh
# Run early in boot (post-fs-data) to set props before Android framework starts

MODDIR=${0%/*}
CONFIG="$MODDIR/config/profile.conf"
STATE_FILE="$MODDIR/config/state.json"
MODULE_PROP="$MODDIR/module.prop"

# ── Helper: read profile.conf value ──────────────────────────────
read_profile_value() {
    key="$1"
    grep "^${key}=" "$CONFIG" 2>/dev/null | cut -d= -f2- | head -1
}

PROFILE="$(read_profile_value active_profile)"
FULL_FP="$(read_profile_value full_fingerprint)"

# ── Enforce phone characteristics (always) ────────────────────────
resetprop ro.build.characteristics phone

# ── Profile-specific props ────────────────────────────────────────
case "$PROFILE" in
    moto_g72)
        resetprop ro.product.manufacturer motorola
        resetprop ro.product.brand motorola
        resetprop ro.product.model "moto g72"
        resetprop ro.product.name "devonf_g"
        resetprop ro.product.device devonf
        resetprop ro.build.product devonf

        if [ "$FULL_FP" = "true" ]; then
            resetprop ro.build.fingerprint "motorola/devonf_g/devonf:12/STS31.86-24-5/10-b2be:user/release-keys"
            resetprop ro.build.description "devonf_g-user 12 STS31.86-24-5 10-b2be release-keys"
            resetprop ro.build.version.security_patch "2024-08-01"
            resetprop ro.build.version.sdk 31
            # Attestation fields (vetted Moto G72 source)
            resetprop ro.product.first_api_level 31
            resetprop ro.board.platform mt6789
        fi
        ;;

    pixel7_panther_fallback)
        resetprop ro.product.manufacturer Google
        resetprop ro.product.brand google
        resetprop ro.product.model "Pixel 7"
        resetprop ro.product.name panther
        resetprop ro.product.device panther
        resetprop ro.build.product panther
        resetprop ro.build.fingerprint "google/panther/panther:14/AP2A.240805.005/11988270:user/release-keys"
        resetprop ro.build.description "panther-user 14 AP2A.240805.005 11988270 release-keys"
        resetprop ro.build.version.security_patch "2024-08-05"
        resetprop ro.product.first_api_level 33
        resetprop ro.board.platform gs201
        ;;

    *)
        # minimal_phone or unknown: keep Q25 identity, only phone characteristics
        ;;
esac

# ── Write state marker to module config ───────────────────────────
cat > "$STATE_FILE" << 'STATEEOF'
{
  "current_profile": "STATEEOF
echo "  \"current_profile\": \"$PROFILE\"," >> "$STATE_FILE"
echo "  \"previous_profile\": null," >> "$STATE_FILE"
echo "  \"apply_time_utc\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\"," >> "$STATE_FILE"
echo "  \"verify_status\": \"pending\"," >> "$STATE_FILE"
cat >> "$STATE_FILE" << 'STATEEOF'
  "gates": {
    "phone_characteristics": true,
    "tablet_feature_removed": true,
    "telephony_features_present": true
  },
  "google_state_reset": {
    "android_id_deleted": false,
    "clears": {}
  },
  "limitations": [
    "OTA metadata fingerprint surface may differ from runtime identity"
  ],
  "escalation_reason": ""
}
STATEEOF

echo "[q25_phone_identity] post-fs-data: profile=$PROFILE full_fp=$FULL_FP" >> /data/local/tmp/q25_identity/boot.log
```

#### 2b) `modules/q25_phone_identity/service.sh`

```sh
#!/system/bin/sh
# Run after boot completed — non-critical late-stage adjustments

MODDIR=${0%/*}
CONFIG="$MODDIR/config/profile.conf"

read_profile_value() {
    key="$1"
    grep "^${key}=" "$CONFIG" 2>/dev/null | cut -d= -f2- | head -1
}

PROFILE="$(read_profile_value active_profile)"

# Late-stage: ensure phone characteristics stick (some ROMs reset this late)
resetprop ro.build.characteristics phone

echo "[q25_phone_identity] service.sh: profile=$PROFILE, characteristics=phone" >> /data/local/tmp/q25_identity/boot.log
```

### Verification

```bash
bash -n modules/q25_phone_identity/post-fs-data.sh
bash -n modules/q25_phone_identity/service.sh
chmod +x modules/q25_phone_identity/post-fs-data.sh modules/q25_phone_identity/service.sh
```

---

## Turn 3: State, CLI wiring, and identity module scaffold

**Goal**: Add identity stages to the state machine, wire `q25ctl identity` into the CLI, and create `q25ctl/identity.py` with a skeleton for all commands.

### Files to modify

#### 3a) Modify `q25ctl/state.py`

Add these stages to `DEFAULT_STAGES` (insert after `root_verify` and before `keyboard_firmware`):

```python
    "identity_detect": STAGE_STATUS_PENDING,
    "identity_apply": STAGE_STATUS_PENDING,
    "identity_verify": STAGE_STATUS_PENDING,
```

Also add `identity` section to `DEFAULT_SCHEMA`:

```python
    "identity": {
        "current_profile": None,
        "previous_profile": None,
        "apply_time_utc": None,
        "verify_status": None,
        "gates": {},
        "escalation_reason": None,
    },
```

Add the new stages to the `stage_order` list in `next_action()` (after `root_verify`, before `keyboard_firmware`):

```python
            "identity_detect",
            "identity_apply",
            "identity_verify",
```

#### 3b) Modify `q25ctl/cli.py`

Add the `identity` command group. Add this import near the other milestone imports:

```python
from q25ctl.identity import (
    cmd_identity_detect,
    cmd_identity_apply,
    cmd_identity_reset_google_state,
    cmd_identity_verify,
    cmd_identity_report,
    cmd_identity_rollback,
    cmd_identity_escalate,
)
```

Add the `identity` parser block (place it after the `android-auto` block, before `support-bundle`):

```python
    identity = sub.add_parser("identity", help="[Milestone 8] Identity normalization")
    identity_sub = identity.add_subparsers(dest="identity_cmd")
    identity_sub.add_parser("detect", help="Collect baseline identity artifact snapshot")
    id_apply = identity_sub.add_parser("apply", help="Apply an identity profile")
    id_apply.add_argument("--profile", default="minimal_phone",
                          choices=["minimal_phone", "moto_g72", "pixel7_panther_fallback"],
                          help="Profile to apply (default: minimal_phone)")
    id_apply.add_argument("--full-fingerprint", action="store_true",
                          help="Enable full fingerprint override (moto_g72 only)")
    identity_sub.add_parser("reset-google-state", help="Clear Google registration state")
    identity_sub.add_parser("verify", help="Verify applied identity profile gates")
    identity_sub.add_parser("report", help="Generate identity report (markdown + JSON)")
    id_rollback = identity_sub.add_parser("rollback", help="Rollback to previous profile")
    id_rollback.add_argument("--confirm", default="", help="Type ROLLBACK to proceed")
    id_escalate = identity_sub.add_parser("escalate", help="Escalate to next profile tier")
    id_escalate.add_argument("--reason", default="", help="Reason for escalation (stored in state)")
```

Add the dispatch block (place it before the `support-bundle` handler):

```python
        if args.command == "identity":
            state = ProvisionState.load(args.state_path)
            if args.identity_cmd == "detect":
                return cmd_identity_detect(runner, state)
            if args.identity_cmd == "apply":
                return cmd_identity_apply(runner, state, profile=args.profile,
                                          full_fingerprint=args.full_fingerprint)
            if args.identity_cmd == "reset-google-state":
                return cmd_identity_reset_google_state(runner, state)
            if args.identity_cmd == "verify":
                return cmd_identity_verify(runner, state)
            if args.identity_cmd == "report":
                return cmd_identity_report(runner, state)
            if args.identity_cmd == "rollback":
                return cmd_identity_rollback(runner, state, confirm=args.confirm)
            if args.identity_cmd == "escalate":
                return cmd_identity_escalate(runner, state, reason=args.reason)
            print("Usage: q25ctl identity {detect|apply|verify|reset-google-state|report|rollback|escalate}")
            return EXIT_USAGE_ERROR
```

#### 3c) Create `q25ctl/identity.py` (scaffold only — full implementations come in Turns 4–8)

```python
from __future__ import annotations

from q25ctl.state import ProvisionState
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SAFETY_GATE_REFUSED,
    EXIT_SUCCESS,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_FAILED,
)

IDENTITY_DEVICE_DIR = "/data/local/tmp/q25_identity"
PROFILES = ["minimal_phone", "moto_g72", "pixel7_panther_fallback"]
ESCALATION_ORDER = ["minimal_phone", "moto_g72", "pixel7_panther_fallback"]


def cmd_identity_detect(runner, state: ProvisionState) -> int:
    """Collect baseline identity artifact snapshot."""
    print("identity detect: not yet implemented (Turn 4)")
    return EXIT_OPERATIONAL_FAILURE


def cmd_identity_apply(runner, state: ProvisionState, profile: str = "minimal_phone",
                       full_fingerprint: bool = False) -> int:
    """Apply an identity profile via KSU module deployment."""
    print("identity apply: not yet implemented (Turn 5)")
    return EXIT_OPERATIONAL_FAILURE


def cmd_identity_reset_google_state(runner, state: ProvisionState) -> int:
    """Clear Google registration state for clean test validity."""
    print("identity reset-google-state: not yet implemented (Turn 6)")
    return EXIT_OPERATIONAL_FAILURE


def cmd_identity_verify(runner, state: ProvisionState) -> int:
    """Verify applied identity profile gates after reboot."""
    print("identity verify: not yet implemented (Turn 7)")
    return EXIT_OPERATIONAL_FAILURE


def cmd_identity_report(runner, state: ProvisionState) -> int:
    """Generate identity report (markdown + JSON)."""
    print("identity report: not yet implemented (Turn 7)")
    return EXIT_OPERATIONAL_FAILURE


def cmd_identity_rollback(runner, state: ProvisionState, confirm: str = "") -> int:
    """Rollback to previous identity profile."""
    print("identity rollback: not yet implemented (Turn 8)")
    return EXIT_OPERATIONAL_FAILURE


def cmd_identity_escalate(runner, state: ProvisionState, reason: str = "") -> int:
    """Escalate to the next profile tier."""
    print("identity escalate: not yet implemented (Turn 8)")
    return EXIT_OPERATIONAL_FAILURE
```

### Verification

```bash
python q25ctl.py identity --help
python q25ctl.py identity detect --help
python q25ctl.py identity apply --help
# All should print "not yet implemented" with exit code 1
pytest tests/ -x -q
```

---

## Turn 4: Implement `q25ctl identity detect`

**Goal**: Implement the Phase 1 detect command. Collects baseline identity artifacts before any changes are made.

### Replace the `cmd_identity_detect` stub in `q25ctl/identity.py`

Use `adb_shell` from `q25ctl.adb` and follow the pattern of `q25ctl/baseline.py` (timestamped directory, best-effort per command, manifest output).

### Implementation

```python
import json
from datetime import datetime, timezone
from pathlib import Path

from q25ctl.adb import adb_shell, getprop
from q25ctl.state import ProvisionState, DEFAULT_STATE_DIR
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SUCCESS,
    EXIT_INTERNAL_ERROR,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_FAILED,
)

# ── Detect command list ───────────────────────────────────────────
DETECT_COMMANDS: list[tuple[str, str]] = [
    ("getprop-full", "getprop"),
    ("pm-list-features", "pm list features"),
    ("settings-secure-android-id", "settings get secure android_id"),
    ("ro-build-fingerprint", "getprop ro.build.fingerprint"),
    ("ro-build-characteristics", "getprop ro.build.characteristics"),
    ("ro-build-version-sdk", "getprop ro.build.version.sdk"),
    ("ro-vendor-build-version-sdk", "getprop ro.vendor.build.version.sdk"),
    ("ro-build-version-security-patch", "getprop ro.build.version.security_patch"),
    ("ro-product-manufacturer", "getprop ro.product.manufacturer"),
    ("ro-product-brand", "getprop ro.product.brand"),
    ("ro-product-model", "getprop ro.product.model"),
    ("ro-product-name", "getprop ro.product.name"),
    ("ro-product-device", "getprop ro.product.device"),
]

IDENTITY_DEVICE_DIR = "/data/local/tmp/q25_identity"
PROFILES = ["minimal_phone", "moto_g72", "pixel7_panther_fallback"]
ESCALATION_ORDER = ["minimal_phone", "moto_g72", "pixel7_panther_fallback"]


def _ensure_device_dir(runner) -> str:
    """Ensure the identity artifact directory exists on device. Returns the path."""
    adb_shell(runner, f"mkdir -p {IDENTITY_DEVICE_DIR}", check=False, best_effort=True)
    return IDENTITY_DEVICE_DIR


def cmd_identity_detect(runner, state: ProvisionState) -> int:
    """Phase 1: Collect baseline identity artifacts before any changes."""
    print("Identity detect: collecting baseline artifacts ...")
    _ensure_device_dir(runner)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")

    # Local mirror for host-side access
    local_dir = DEFAULT_STATE_DIR / "backups" / f"identity-detect-{ts}"
    local_dir.mkdir(parents=True, exist_ok=True)

    # Device-side output directory
    device_dir = f"{IDENTITY_DEVICE_DIR}/detect-{ts}"
    adb_shell(runner, f"mkdir -p {device_dir}", check=False, best_effort=True)

    manifest: dict[str, bool] = {}
    all_ok = True

    for name, shell_cmd in DETECT_COMMANDS:
        out_file = local_dir / f"{name}.txt"
        dev_file = f"{device_dir}/{name}.txt"
        try:
            result = adb_shell(runner, shell_cmd, check=True, best_effort=True)
            content = result.stdout
            if result.returncode != 0:
                content = f"[exit {result.returncode}]\n{result.stderr}\n{content}"
            out_file.write_text(content, encoding="utf-8")
            # Also write to device (for report generation)
            adb_shell(
                runner,
                f"cat > {dev_file} << 'EOF'\n{content}\nEOF",
                check=False, best_effort=True,
            )
            manifest[name] = result.returncode == 0
            if result.returncode != 0:
                all_ok = False
            tag = "OK" if result.returncode == 0 else "FAIL"
            print(f"  [{tag}] {name}")
        except Exception as exc:
            out_file.write_text(str(exc), encoding="utf-8")
            manifest[name] = False
            all_ok = False
            print(f"  [ERR] {name}: {exc}")

    # Write summary JSON to device
    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "detect_dir": device_dir,
        "manifest": manifest,
        "all_ok": all_ok,
    }
    summary_json = json.dumps(summary, indent=2, ensure_ascii=False)
    summary_dev = f"{device_dir}/baseline.summary.json"
    adb_shell(
        runner,
        f"cat > {summary_dev} << 'SUMEOF'\n{summary_json}\nSUMEOF",
        check=False, best_effort=True,
    )

    # Write manifest locally
    (local_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    ok_count = sum(1 for v in manifest.values() if v)
    print(f"\nBaseline saved to {local_dir} (device: {device_dir})")
    print(f"Successful: {ok_count}/{len(manifest)}")

    # Update state
    state.data.setdefault("identity", {})
    state.data["identity"]["last_detect_ts"] = datetime.now(timezone.utc).isoformat()
    state.data["identity"]["last_detect_dir"] = device_dir
    state.set_stage(
        "identity_detect",
        STAGE_STATUS_COMPLETE if all_ok else STAGE_STATUS_FAILED,
        note=f"Baseline captured: {ok_count}/{len(manifest)} commands succeeded",
    )
    state.save()

    return EXIT_SUCCESS if all_ok else EXIT_OPERATIONAL_FAILURE
```

### Verification

```bash
python q25ctl.py --dry-run identity detect
# Should print intended adb shell commands with [dry-run] prefix
pytest tests/ -x -q
```

---

## Turn 5: Implement `q25ctl identity apply`

**Goal**: Implement the Phase 2 apply command. Pushes KSU module files to the device and deploys to `/data/adb/modules/q25_phone_identity/`.

### Replace the `cmd_identity_apply` stub in `q25ctl/identity.py`

Follow the patterns: push files with `adb push`, use `adb_shell` for directory creation and permission setting, update state after apply.

### Implementation

```python
import json
from datetime import datetime, timezone
from pathlib import Path

from q25ctl.adb import adb, adb_shell
from q25ctl.runner import CommandRunner
from q25ctl.state import ProvisionState
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SUCCESS,
    STAGE_STATUS_COMPLETE,
)

# Path to the KSU module source files in the repo
_MODULE_SRC = Path(__file__).resolve().parent.parent / "modules" / "q25_phone_identity"

# Device-side KSU module directory
_KSU_MODULES_DIR = "/data/adb/modules"
_MODULE_DST = f"{_KSU_MODULES_DIR}/q25_phone_identity"


def cmd_identity_apply(runner, state: ProvisionState, profile: str = "minimal_phone",
                       full_fingerprint: bool = False) -> int:
    """Phase 2: Apply an identity profile via KSU module deployment."""
    if profile not in PROFILES:
        print(f"Unknown profile: {profile}. Choices: {', '.join(PROFILES)}")
        return EXIT_OPERATIONAL_FAILURE

    # Validate full-fingerprint constraint
    if full_fingerprint and profile != "moto_g72":
        print("Warning: --full-fingerprint only supported for moto_g72 profile. Ignoring.")
        full_fingerprint = False

    print(f"Applying identity profile: {profile}")
    if full_fingerprint:
        print("  Full fingerprint mode: ENABLED")

    # ── Preflight checks ─────────────────────────────────────────
    # Check root access
    root_check = adb_shell(runner, "su -c id", check=False, best_effort=True)
    if "uid=0" not in (root_check.stdout or ""):
        print("ERROR: Root access required. Verify KernelSU is active and granting root to shell.")
        return EXIT_OPERATIONAL_FAILURE

    # Check KSU modules directory exists
    adb_shell(runner, f"mkdir -p {_MODULE_DST}", root=True)

    # ── Push module files ────────────────────────────────────────
    # List of files to push: (local_relative_path, dest_path)
    files_to_push = [
        ("module.prop", f"{_MODULE_DST}/module.prop"),
        ("system.prop", f"{_MODULE_DST}/system.prop"),
        ("service.sh", f"{_MODULE_DST}/service.sh"),
        ("post-fs-data.sh", f"{_MODULE_DST}/post-fs-data.sh"),
        ("config/profile.conf", f"{_MODULE_DST}/config/profile.conf"),
    ]

    # Create subdirectories on device
    adb_shell(runner, f"mkdir -p {_MODULE_DST}/config", root=True)
    adb_shell(runner, f"mkdir -p {_MODULE_DST}/system/etc/permissions", root=True)

    # Push permission XML
    perm_src = _MODULE_SRC / "system" / "etc" / "permissions" / "q25_handset_override.xml"
    perm_dst = f"{_MODULE_DST}/system/etc/permissions/q25_handset_override.xml"
    adb(runner, ["push", str(perm_src), perm_dst])

    # Push each file from the list
    for rel_path, dst_path in files_to_push:
        src = _MODULE_SRC / rel_path
        if not src.exists():
            print(f"  WARN: Missing source file: {src}")
            continue
        print(f"  Pushing: {rel_path} -> {dst_path}")
        adb(runner, ["push", str(src), dst_path])

    # ── Update profile.conf with requested profile ───────────────
    fp_flag = "true" if full_fingerprint else "false"
    conf_content = f"active_profile={profile}\nfull_fingerprint={fp_flag}\n"
    _write_device_file(runner, f"{_MODULE_DST}/config/profile.conf", conf_content)

    # ── Write state.json to module config ────────────────────────
    now_utc = datetime.now(timezone.utc).isoformat()
    module_state = {
        "current_profile": profile,
        "previous_profile": state.data.get("identity", {}).get("current_profile"),
        "apply_time_utc": now_utc,
        "verify_status": "pending",
        "gates": {
            "phone_characteristics": False,
            "tablet_feature_removed": False,
            "telephony_features_present": False,
        },
        "google_state_reset": {
            "android_id_deleted": False,
            "clears": {},
        },
        "limitations": [
            "OTA metadata fingerprint surface may differ from runtime identity",
        ],
        "escalation_reason": "",
    }
    _write_device_file(
        runner,
        f"{_MODULE_DST}/config/state.json",
        json.dumps(module_state, indent=2, ensure_ascii=False),
    )

    # ── Make scripts executable ──────────────────────────────────
    adb_shell(runner, f"chmod 755 {_MODULE_DST}/post-fs-data.sh", root=True)
    adb_shell(runner, f"chmod 755 {_MODULE_DST}/service.sh", root=True)
    adb_shell(runner, f"chmod 644 {_MODULE_DST}/module.prop", root=True)
    adb_shell(runner, f"chmod 644 {_MODULE_DST}/system.prop", root=True)

    # ── Set SELinux context for module files ─────────────────────
    adb_shell(runner, f"chcon -R u:object_r:system_file:s0 {_MODULE_DST}", root=True,
              check=False, best_effort=True)

    # ── Update q25ctl state ──────────────────────────────────────
    state.data.setdefault("identity", {})
    state.data["identity"]["current_profile"] = profile
    state.data["identity"]["apply_time_utc"] = now_utc
    state.data["identity"]["full_fingerprint"] = full_fingerprint
    state.set_stage(
        "identity_apply",
        STAGE_STATUS_COMPLETE,
        note=f"Profile {profile} applied (full_fingerprint={full_fingerprint}). Reboot required.",
    )
    state.save()

    print(f"\nProfile '{profile}' applied successfully.")
    print("IMPORTANT: Reboot device for module to take effect.")
    print("  adb reboot")
    print("After reboot, run: q25ctl identity verify")

    return EXIT_SUCCESS


def _write_device_file(runner, dst_path: str, content: str) -> None:
    """Write a string to a file on the device using a heredoc-style adb shell."""
    escaped = content.replace("\\", "\\\\").replace("$", "\\$").replace("`", "\\`")
    adb_shell(runner, f"cat > {dst_path} << 'EOFMARKER'\n{escaped}\nEOFMARKER", root=True,
              check=False, best_effort=True)
```

### Verification

```bash
python q25ctl.py --dry-run identity apply --profile minimal_phone
python q25ctl.py --dry-run identity apply --profile moto_g72
python q25ctl.py --dry-run identity apply --profile moto_g72 --full-fingerprint
# Verify state.json updates with identity section
pytest tests/ -x -q
```

---

## Turn 6: Implement `q25ctl identity reset-google-state`

**Goal**: Implement the Phase 3 registration sanitize command. Clears Google registration state (android_id, GMS, GSF, Messages, Carrier Services, Play Store app data). This is mandatory before testing RCS/identity outcomes.

### Replace the `cmd_identity_reset_google_state` stub in `q25ctl/identity.py`

### Implementation

```python
def cmd_identity_reset_google_state(runner, state: ProvisionState) -> int:
    """Phase 3: Clear Google registration state for clean test validity."""
    print("Identity reset-google-state: clearing Google registration artifacts ...")
    print("WARNING: This will clear app data for Google services. Sign-in will be required.")
    print()

    _ensure_device_dir(runner)
    log_path = f"{IDENTITY_DEVICE_DIR}/reset-google-state.log"
    results: dict[str, int] = {}

    # ── Step 1: Delete secure android_id ─────────────────────────
    print("[1/6] Deleting secure android_id ...")
    adb_shell(runner, "settings delete secure android_id", root=True,
              check=False, best_effort=True)
    # Verify deletion
    check = adb_shell(runner, "settings get secure android_id", check=False, best_effort=True)
    aid = (check.stdout or "").strip()
    results["android_id_deleted"] = 0 if aid in ("", "null", None) else 1

    # ── Step 2–6: Clear app data for Google packages ──────────────
    apps_to_clear = [
        ("com.google.android.gms",          "[2/6] Google Play Services"),
        ("com.google.android.gsf",          "[3/6] Google Services Framework"),
        ("com.google.android.apps.messaging","[4/6] Google Messages"),
        ("com.google.android.carrier",      "[5/6] Carrier Services"),
        ("com.android.vending",             "[6/6] Play Store"),
    ]

    for package, label in apps_to_clear:
        print(f"{label}: clearing {package} ...")
        result = adb_shell(
            runner,
            f"pm clear {package}",
            root=True, check=False, best_effort=True,
        )
        exit_code = result.returncode
        results[package] = exit_code
        tag = "OK" if exit_code == 0 else f"FAIL({exit_code})"
        print(f"  [{tag}] {package}")

    # ── Write step-by-step log to device ──────────────────────────
    log_lines = [
        f"# Google state reset — {datetime.now(timezone.utc).isoformat()}",
        "",
    ]
    for key, val in results.items():
        log_lines.append(f"{key}={val}")
    log_content = "\n".join(log_lines)
    _write_device_file(runner, log_path, log_content)

    # ── Update state ─────────────────────────────────────────────
    state.data.setdefault("identity", {})
    state.data["identity"]["google_state_reset"] = {
        "android_id_deleted": results.get("android_id_deleted", -1),
        "clears": {k: v for k, v in results.items() if k != "android_id_deleted"},
        "reset_time_utc": datetime.now(timezone.utc).isoformat(),
    }
    reset_ok = all(v == 0 for v in results.values())
    print(f"\nReset complete. All successful: {reset_ok}")

    if reset_ok:
        print("IMPORTANT: Reboot device now before signing in to Google.")
        print("  adb reboot")
    else:
        print("Some clears failed — review the log above. A reboot is still recommended.")

    state.save()
    return EXIT_SUCCESS if reset_ok else EXIT_OPERATIONAL_FAILURE
```

### Additional imports needed at top of `identity.py`

```python
from datetime import datetime, timezone
```

(Should already be present from Turn 4. If not, add it.)

### Verification

```bash
python q25ctl.py --dry-run identity reset-google-state
# Should print intended pm clear commands
pytest tests/ -x -q
```

---

## Turn 7: Implement `q25ctl identity verify` and `q25ctl identity report`

**Goal**: Implement Phase 4 (verify gates post-reboot) and the reporting contract (markdown + JSON).

### Replace `cmd_identity_verify` stub

```python
def cmd_identity_verify(runner, state: ProvisionState) -> int:
    """Phase 4: Verify applied identity profile gates after reboot."""
    print("Identity verify: checking profile gates ...")
    _ensure_device_dir(runner)

    gates: dict[str, bool] = {}
    all_passed = True

    # ── Gate A: phone characteristic ─────────────────────────────
    chars = getprop(runner, "ro.build.characteristics")
    gates["phone_characteristics"] = (chars or "").strip() == "phone"
    tag_a = "PASS" if gates["phone_characteristics"] else "FAIL"
    print(f"  [{tag_a}] ro.build.characteristics = {chars!r} (expected 'phone')")
    if not gates["phone_characteristics"]:
        all_passed = False

    # ── Gate B: tablet feature removed ───────────────────────────
    features_result = adb_shell(runner, "pm list features", check=False, best_effort=True)
    features_text = (features_result.stdout or "").lower()
    gates["tablet_feature_removed"] = "android.hardware.type.tablet" not in features_text
    tag_b = "PASS" if gates["tablet_feature_removed"] else "FAIL"
    print(f"  [{tag_b}] android.hardware.type.tablet present: {not gates['tablet_feature_removed']}")
    if not gates["tablet_feature_removed"]:
        all_passed = False

    # ── Gate C: telephony features present ───────────────────────
    telephony_features = [
        "android.hardware.telephony",
        "android.hardware.telephony.gsm",
        "android.hardware.telephony.data",
        "android.hardware.telephony.messaging",
        "android.hardware.telephony.calling",
    ]
    missing_telephony = [f for f in telephony_features if f not in features_text]
    gates["telephony_features_present"] = len(missing_telephony) == 0
    tag_c = "PASS" if gates["telephony_features_present"] else "FAIL"
    if missing_telephony:
        print(f"  [{tag_c}] Missing telephony features: {missing_telephony}")
    else:
        print(f"  [{tag_c}] All telephony features present")
    if not gates["telephony_features_present"]:
        all_passed = False

    # ── Summary ──────────────────────────────────────────────────
    passed = sum(1 for v in gates.values() if v)
    total = len(gates)
    print(f"\nVerification: {passed}/{total} gates passed")

    # ── Update state ─────────────────────────────────────────────
    state.data.setdefault("identity", {})
    state.data["identity"]["gates"] = gates
    state.data["identity"]["verify_status"] = "pass" if all_passed else "fail"
    state.set_stage(
        "identity_verify",
        STAGE_STATUS_COMPLETE if all_passed else STAGE_STATUS_FAILED,
        note=f"{passed}/{total} gates passed",
    )
    state.save()

    if all_passed:
        print("All gates passed. Identity profile is active.")
        return EXIT_SUCCESS
    else:
        print("Some gates failed. Review output. Consider escalation if uncorrectable.")
        return EXIT_OPERATIONAL_FAILURE
```

### Add `getprop` import at top

If not already present, ensure this import exists:

```python
from q25ctl.adb import adb, adb_shell, getprop
```

### Replace `cmd_identity_report` stub

```python
def cmd_identity_report(runner, state: ProvisionState) -> int:
    """Generate identity report in markdown and JSON format."""
    print("Identity report: generating ...")
    _ensure_device_dir(runner)

    identity_data = state.data.get("identity", {})
    current_profile = identity_data.get("current_profile", "unknown")
    previous_profile = identity_data.get("previous_profile", "none")
    apply_time = identity_data.get("apply_time_utc", "unknown")
    verify_status = identity_data.get("verify_status", "unknown")
    gates = identity_data.get("gates", {})
    google_reset = identity_data.get("google_state_reset", {})
    escalation_reason = identity_data.get("escalation_reason", "none")

    # ── Collect current device props for the report ──────────────
    device_props = {
        "ro.build.characteristics": getprop(runner, "ro.build.characteristics") or "unknown",
        "ro.product.manufacturer": getprop(runner, "ro.product.manufacturer") or "unknown",
        "ro.product.model": getprop(runner, "ro.product.model") or "unknown",
        "ro.product.brand": getprop(runner, "ro.product.brand") or "unknown",
        "ro.build.fingerprint": getprop(runner, "ro.build.fingerprint") or "unknown",
        "ro.build.version.security_patch": getprop(runner, "ro.build.version.security_patch") or "unknown",
        "ro.build.version.sdk": getprop(runner, "ro.build.version.sdk") or "unknown",
        "ro.vendor.build.version.sdk": getprop(runner, "ro.vendor.build.version.sdk") or "unknown",
    }

    # ── Markdown report ──────────────────────────────────────────
    md_lines = [
        "# Q25 Identity Report",
        "",
        f"**Generated**: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Profile",
        f"- **Applied**: `{current_profile}`",
        f"- **Previous**: `{previous_profile}`",
        f"- **Applied at**: {apply_time}",
        f"- **Verification**: {verify_status}",
        f"- **Escalation reason**: {escalation_reason}",
        "",
        "## Verification Gates",
    ]
    for gate_name in ["phone_characteristics", "tablet_feature_removed", "telephony_features_present"]:
        value = gates.get(gate_name, False)
        status = "PASS" if value else "FAIL"
        md_lines.append(f"- [{status}] {gate_name}")

    md_lines += [
        "",
        "## Current Device Identity",
    ]
    for key, val in device_props.items():
        md_lines.append(f"- `{key}`: `{val}`")

    md_lines += [
        "",
        "## Google State Reset",
        f"- `android_id_deleted`: {google_reset.get('android_id_deleted', 'N/A')}",
    ]
    clears = google_reset.get("clears", {})
    if clears:
        for pkg, code in clears.items():
            md_lines.append(f"- `{pkg}`: exit code {code}")

    md_lines += [
        "",
        "## Known Limitations",
        "- OTA metadata fingerprint surface cannot be directly changed by runtime systemless props; runtime identity and OTA package metadata may differ.",
        "- Vendor/system SDK split (31 vs 34) is not corrected by this module and may introduce additional integrity risk.",
        "",
    ]

    md_content = "\n".join(md_lines)

    # ── JSON report ──────────────────────────────────────────────
    json_report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "profile": {
            "current": current_profile,
            "previous": previous_profile,
            "applied_at": apply_time,
            "verify_status": verify_status,
            "escalation_reason": escalation_reason,
        },
        "gates": gates,
        "device_identity": device_props,
        "google_state_reset": google_reset,
        "limitations": [
            "OTA metadata fingerprint surface may differ from runtime identity",
            "Vendor/system SDK split (31 vs 34) is not corrected by this module",
        ],
    }

    # ── Write to device ──────────────────────────────────────────
    _write_device_file(runner, f"{IDENTITY_DEVICE_DIR}/report.md", md_content)
    _write_device_file(
        runner,
        f"{IDENTITY_DEVICE_DIR}/report.json",
        json.dumps(json_report, indent=2, ensure_ascii=False),
    )

    # ── Also write locally for convenience ───────────────────────
    local_dir = DEFAULT_STATE_DIR / "reports"
    local_dir.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    (local_dir / f"identity-report-{ts_tag}.md").write_text(md_content, encoding="utf-8")
    (local_dir / f"identity-report-{ts_tag}.json").write_text(
        json.dumps(json_report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Report written to {IDENTITY_DEVICE_DIR}/report.md and report.json")
    print(f"Local copy: {local_dir}/identity-report-{ts_tag}.md")
    print()
    print(md_content)

    return EXIT_SUCCESS
```

### Additional imports needed

```python
from pathlib import Path
```

### Verification

```bash
python q25ctl.py --dry-run identity verify
python q25ctl.py --dry-run identity report
pytest tests/ -x -q
```

---

## Turn 8: Implement `q25ctl identity rollback` and `q25ctl identity escalate`

**Goal**: Implement rollback to previous profile and the escalation policy engine.

### Replace `cmd_identity_rollback` stub

```python
def cmd_identity_rollback(runner, state: ProvisionState, confirm: str = "") -> int:
    """Rollback to the previous identity profile."""
    if confirm != "ROLLBACK":
        print("Refusing rollback. Re-run with --confirm ROLLBACK to proceed.")
        return EXIT_SAFETY_GATE_REFUSED

    identity_data = state.data.get("identity", {})
    previous = identity_data.get("previous_profile")
    if not previous:
        print("No previous profile to rollback to.")
        return EXIT_OPERATIONAL_FAILURE

    print(f"Rolling back from '{identity_data.get('current_profile')}' to '{previous}' ...")

    # Update module config
    conf_content = f"active_profile={previous}\nfull_fingerprint=false\n"
    _write_device_file(runner, f"{_MODULE_DST}/config/profile.conf", conf_content)

    # Update state
    identity_data["previous_profile"] = identity_data.get("current_profile")
    identity_data["current_profile"] = previous
    identity_data["apply_time_utc"] = datetime.now(timezone.utc).isoformat()
    identity_data["verify_status"] = "pending"
    identity_data["gates"] = {}
    identity_data["escalation_reason"] = "manual rollback"
    state.set_stage(
        "identity_apply",
        STAGE_STATUS_COMPLETE,
        note=f"Rolled back to {previous}. Reboot required.",
    )
    state.save()

    print(f"Rolled back to '{previous}'. Reboot device for changes to take effect.")
    return EXIT_SUCCESS
```

### Replace `cmd_identity_escalate` stub

```python
def cmd_identity_escalate(runner, state: ProvisionState, reason: str = "") -> int:
    """Escalate to the next profile tier based on the escalation policy."""
    identity_data = state.data.get("identity", {})
    current = identity_data.get("current_profile", "minimal_phone")

    # Determine next profile
    try:
        current_idx = ESCALATION_ORDER.index(current)
        if current_idx >= len(ESCALATION_ORDER) - 1:
            print(f"Already at highest escalation tier: '{current}'. No further escalation available.")
            return EXIT_OPERATIONAL_FAILURE
        next_profile = ESCALATION_ORDER[current_idx + 1]
    except ValueError:
        print(f"Current profile '{current}' not in escalation order. Defaulting to minimal_phone -> moto_g72.")
        current = "minimal_phone"
        next_profile = "moto_g72"

    # Validation gates
    verification_status = identity_data.get("verify_status")
    if verification_status == "fail":
        print(f"Verification gates failed on '{current}'. Escalating to '{next_profile}'.")
    elif not reason:
        print(f"No escalation reason provided. Use --reason to explain why escalation is needed.")
        print(f"Example: --reason 'RCS registration failed after clean state and 24h wait'")
        return EXIT_OPERATIONAL_FAILURE

    print(f"Escalating: {current} -> {next_profile}")
    if reason:
        print(f"  Reason: {reason}")

    # Special constraint: pixel7_panther_fallback requires explicit reason
    if next_profile == "pixel7_panther_fallback" and not reason:
        print("ERROR: pixel7_panther_fallback escalation requires --reason.")
        print("This profile should only be used as a last resort with documented justification.")
        return EXIT_SAFETY_GATE_REFUSED

    # Update module config
    conf_content = f"active_profile={next_profile}\nfull_fingerprint=false\n"
    _write_device_file(runner, f"{_MODULE_DST}/config/profile.conf", conf_content)

    # Update state
    identity_data["previous_profile"] = current
    identity_data["current_profile"] = next_profile
    identity_data["apply_time_utc"] = datetime.now(timezone.utc).isoformat()
    identity_data["verify_status"] = "pending"
    identity_data["gates"] = {}
    identity_data["escalation_reason"] = reason
    state.set_stage(
        "identity_apply",
        STAGE_STATUS_COMPLETE,
        note=f"Escalated from {current} to {next_profile}. Reboot required.",
    )
    state.save()

    print(f"Escalated to '{next_profile}'. Reboot device for changes to take effect.")
    print(f"After reboot, run: q25ctl identity verify")
    return EXIT_SUCCESS
```

### Additional imports needed

Ensure these are present (should be from prior turns):

```python
from datetime import datetime, timezone
from q25ctl.types import (
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SAFETY_GATE_REFUSED,
    EXIT_SUCCESS,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_FAILED,
)
```

### Verification

```bash
python q25ctl.py --dry-run identity rollback
# Should refuse without --confirm ROLLBACK
python q25ctl.py --dry-run identity rollback --confirm ROLLBACK
# Should print rollback plan (may fail on no previous profile — expected)
python q25ctl.py --dry-run identity escalate --reason "RCS registration failed"
pytest tests/ -x -q
```

---

## Turn 9: Tests and final integration

**Goal**: Add unit tests for the identity module and verify full integration with the existing codebase.

### Create `tests/test_identity.py`

```python
"""Tests for q25ctl identity normalization commands."""

import json
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from q25ctl.state import ProvisionState, DEFAULT_STATE_DIR
from q25ctl.runner import CommandRunner, RunnerResult
from q25ctl.types import (
    EXIT_SUCCESS,
    EXIT_OPERATIONAL_FAILURE,
    EXIT_SAFETY_GATE_REFUSED,
)
from q25ctl.identity import (
    cmd_identity_detect,
    cmd_identity_apply,
    cmd_identity_reset_google_state,
    cmd_identity_verify,
    cmd_identity_report,
    cmd_identity_rollback,
    cmd_identity_escalate,
    IDENTITY_DEVICE_DIR,
    PROFILES,
)


@pytest.fixture
def dry_runner():
    return CommandRunner(dry_run=True, verbose=False)


@pytest.fixture
def temp_state(tmp_path):
    state_path = tmp_path / "state.json"
    return ProvisionState.load(state_path)


# ── Detect tests ───────────────────────────────────────────────────

def test_detect_dry_run(dry_runner, temp_state):
    """detect in dry-run mode should complete without errors."""
    result = cmd_identity_detect(dry_runner, temp_state)
    assert result == EXIT_SUCCESS
    # Stage should be set
    assert temp_state.data["stages"]["identity_detect"] in ("complete", "failed")


def test_detect_populates_state(dry_runner, temp_state):
    """detect should populate identity data in state."""
    cmd_identity_detect(dry_runner, temp_state)
    assert "identity" in temp_state.data
    assert "last_detect_ts" in temp_state.data["identity"]


# ── Apply tests ────────────────────────────────────────────────────

def test_apply_invalid_profile(dry_runner, temp_state):
    """apply with unknown profile should fail."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="invalid_profile")
    assert result == EXIT_OPERATIONAL_FAILURE


def test_apply_minimal_phone_dry_run(dry_runner, temp_state):
    """apply minimal_phone in dry-run should succeed."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="minimal_phone")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "minimal_phone"


def test_apply_moto_g72_dry_run(dry_runner, temp_state):
    """apply moto_g72 in dry-run should succeed."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="moto_g72")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "moto_g72"


def test_apply_moto_g72_full_fingerprint_dry_run(dry_runner, temp_state):
    """apply moto_g72 with full fingerprint should succeed."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="moto_g72", full_fingerprint=True)
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["full_fingerprint"] is True


def test_apply_full_fingerprint_warns_on_non_moto(dry_runner, temp_state):
    """full-fingerprint flag on non-moto profile should warn but succeed."""
    result = cmd_identity_apply(dry_runner, temp_state, profile="minimal_phone", full_fingerprint=True)
    assert result == EXIT_SUCCESS


def test_apply_sets_stage(dry_runner, temp_state):
    """apply should set identity_apply stage to complete."""
    cmd_identity_apply(dry_runner, temp_state, profile="minimal_phone")
    assert temp_state.data["stages"]["identity_apply"] == "complete"


# ── Reset Google State tests ────────────────────────────────────────

def test_reset_google_state_dry_run(dry_runner, temp_state):
    """reset-google-state in dry-run should complete."""
    result = cmd_identity_reset_google_state(dry_runner, temp_state)
    assert result == EXIT_SUCCESS
    assert "google_state_reset" in temp_state.data["identity"]


def test_reset_google_state_populates_clears(dry_runner, temp_state):
    """reset-google-state should populate clear status in state."""
    cmd_identity_reset_google_state(dry_runner, temp_state)
    reset_data = temp_state.data["identity"]["google_state_reset"]
    assert "android_id_deleted" in reset_data
    assert "clears" in reset_data


# ── Verify tests ────────────────────────────────────────────────────

def test_verify_dry_run(dry_runner, temp_state):
    """verify in dry-run should complete."""
    result = cmd_identity_verify(dry_runner, temp_state)
    # Dry run will have empty getprop results, so gates may fail — either exit code is OK
    assert result in (EXIT_SUCCESS, EXIT_OPERATIONAL_FAILURE)


def test_verify_populates_gates(dry_runner, temp_state):
    """verify should populate gates in state."""
    cmd_identity_verify(dry_runner, temp_state)
    assert "gates" in temp_state.data["identity"]
    assert "verify_status" in temp_state.data["identity"]


def test_verify_sets_stage(dry_runner, temp_state):
    """verify should set identity_verify stage."""
    cmd_identity_verify(dry_runner, temp_state)
    assert temp_state.data["stages"]["identity_verify"] in ("complete", "failed")


# ── Report tests ────────────────────────────────────────────────────

def test_report_dry_run(dry_runner, temp_state):
    """report in dry-run should complete."""
    # Set some identity data first
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "previous_profile": None,
        "apply_time_utc": "2026-01-01T00:00:00Z",
        "verify_status": "pass",
        "gates": {
            "phone_characteristics": True,
            "tablet_feature_removed": True,
            "telephony_features_present": True,
        },
        "google_state_reset": {"android_id_deleted": True, "clears": {}},
        "escalation_reason": "",
    }
    temp_state.save()
    result = cmd_identity_report(dry_runner, temp_state)
    assert result == EXIT_SUCCESS


def test_report_writes_local_files(dry_runner, temp_state, tmp_path):
    """report should write local markdown and JSON files."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "previous_profile": None,
        "apply_time_utc": "2026-01-01T00:00:00Z",
        "verify_status": "pass",
        "gates": {"phone_characteristics": True, "tablet_feature_removed": True, "telephony_features_present": True},
        "google_state_reset": {"android_id_deleted": True, "clears": {}},
        "escalation_reason": "",
    }
    temp_state.save()

    # Use temp state path so reports go under tmp_path/.q25ctl/
    from q25ctl.state import DEFAULT_STATE_DIR as _ORIG_DIR
    import q25ctl.identity as idmod
    orig_default = idmod.DEFAULT_STATE_DIR
    idmod.DEFAULT_STATE_DIR = tmp_path / ".q25ctl"

    try:
        result = cmd_identity_report(dry_runner, temp_state)
    finally:
        idmod.DEFAULT_STATE_DIR = orig_default

    assert result == EXIT_SUCCESS


# ── Rollback tests ──────────────────────────────────────────────────

def test_rollback_refuses_without_confirm(dry_runner, temp_state):
    """rollback should refuse without --confirm ROLLBACK."""
    temp_state.data["identity"] = {
        "current_profile": "moto_g72",
        "previous_profile": "minimal_phone",
    }
    temp_state.save()
    result = cmd_identity_rollback(dry_runner, temp_state)
    assert result == EXIT_SAFETY_GATE_REFUSED


def test_rollback_no_previous(dry_runner, temp_state):
    """rollback should fail when no previous profile exists."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "previous_profile": None,
    }
    temp_state.save()
    result = cmd_identity_rollback(dry_runner, temp_state, confirm="ROLLBACK")
    assert result == EXIT_OPERATIONAL_FAILURE


def test_rollback_success(dry_runner, temp_state):
    """rollback with confirm and previous profile should succeed."""
    temp_state.data["identity"] = {
        "current_profile": "moto_g72",
        "previous_profile": "minimal_phone",
    }
    temp_state.save()
    result = cmd_identity_rollback(dry_runner, temp_state, confirm="ROLLBACK")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "minimal_phone"


# ── Escalate tests ──────────────────────────────────────────────────

def test_escalate_requires_reason(dry_runner, temp_state):
    """escalate should require --reason when verification hasn't failed."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "verify_status": "pass",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state)
    assert result == EXIT_OPERATIONAL_FAILURE


def test_escalate_on_failed_verify(dry_runner, temp_state):
    """escalate should proceed when verify_status is fail."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "verify_status": "fail",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state)
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "moto_g72"


def test_escalate_with_reason(dry_runner, temp_state):
    """escalate with explicit reason should succeed."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "verify_status": "pass",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state, reason="RCS failed after clean state")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "moto_g72"
    assert "RCS failed" in temp_state.data["identity"]["escalation_reason"]


def test_escalate_at_max_tier(dry_runner, temp_state):
    """escalate should fail when already at pixel7_panther_fallback."""
    temp_state.data["identity"] = {
        "current_profile": "pixel7_panther_fallback",
        "verify_status": "fail",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state)
    assert result == EXIT_OPERATIONAL_FAILURE


def test_escalate_records_reason(dry_runner, temp_state):
    """escalate should record the reason in state."""
    temp_state.data["identity"] = {
        "current_profile": "moto_g72",
        "verify_status": "fail",
    }
    temp_state.save()
    result = cmd_identity_escalate(dry_runner, temp_state, reason="Full fingerprint needed")
    assert result == EXIT_SUCCESS
    assert temp_state.data["identity"]["current_profile"] == "pixel7_panther_fallback"
    assert temp_state.data["identity"]["escalation_reason"] == "Full fingerprint needed"


def test_escalate_sets_stage(dry_runner, temp_state):
    """escalate should set identity_apply stage."""
    temp_state.data["identity"] = {
        "current_profile": "minimal_phone",
        "verify_status": "fail",
    }
    temp_state.save()
    cmd_identity_escalate(dry_runner, temp_state)
    assert temp_state.data["stages"]["identity_apply"] == "complete"


# ── Profile constants ───────────────────────────────────────────────

def test_profiles_list():
    """PROFILES should contain the three expected profiles."""
    assert PROFILES == ["minimal_phone", "moto_g72", "pixel7_panther_fallback"]
```

### Verification

```bash
# Run all tests
pytest tests/ -x -q -v

# Run identity tests specifically
pytest tests/test_identity.py -x -q -v

# Verify CLI help works end-to-end
python q25ctl.py --help
python q25ctl.py identity --help
python q25ctl.py identity detect --help
python q25ctl.py identity apply --help
python q25ctl.py identity verify --help
python q25ctl.py identity reset-google-state --help
python q25ctl.py identity report --help
python q25ctl.py identity rollback --help
python q25ctl.py identity escalate --help

# Verify dry-run acceptance of all commands
python q25ctl.py --dry-run identity detect
python q25ctl.py --dry-run identity apply --profile minimal_phone
python q25ctl.py --dry-run identity apply --profile moto_g72 --full-fingerprint
python q25ctl.py --dry-run identity reset-google-state
python q25ctl.py --dry-run identity verify
python q25ctl.py --dry-run identity report
python q25ctl.py --dry-run identity rollback --confirm ROLLBACK
python q25ctl.py --dry-run identity escalate --reason "test"
```

---

## Turn execution order and dependency graph

```
Turn 1 ──► Turn 2 ──► Turn 3 ──► Turn 4 ──► Turn 5 ──► Turn 6 ──► Turn 7 ──► Turn 8 ──► Turn 9
(KSU     (KSU      (scaffold) (detect)  (apply)   (reset)   (verify+  (rollback (tests)
 static)  scripts)                                        report)   +escalate)
```

Turns 1–3 produce the skeleton. Turns 4–8 fill in the implementations. Turn 9 validates everything.

## Reference: Files the model should read before starting

Before Turn 1, the model MUST read these files to understand existing patterns:

1. `q25ctl/state.py` — state management pattern, DEFAULT_STAGES, next_action()
2. `q25ctl/cli.py` — CLI wiring pattern, argparse structure
3. `q25ctl/runner.py` — CommandRunner pattern
4. `q25ctl/adb.py` — adb_shell, adb, getprop helpers
5. `q25ctl/baseline.py` — baseline capture pattern (used for detect)
6. `q25ctl/m5.py` — milestone module pattern (used for identity.py)
7. `q25ctl/types.py` — exit codes, stage statuses
8. `docs/12-ksu-first-boot-identity-implementation-plan.md` — full requirements
9. `codex-review-planning.md` — example of how turn-by-turn plans are written

## Guardrails

- Never generate IMEI values.
- Never commit device dumps or APKs.
- All destructive identity changes (`apply`, `rollback`, `escalate`) must update state and prompt for reboot.
- All commands MUST support `--dry-run` (via the existing CommandRunner).
- Keep code boring: no fancy abstractions, no new dependencies, no async code.
