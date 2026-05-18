# Q25 Phone-Identity Issue and Moto G72 Spoofing Plan

## Summary

The stock Zinwa Q25 firmware appears to expose a tablet/base-device identity:

```properties
ro.product.build.fingerprint=Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys
```

This likely causes Google Play Services, Google Messages, and other Google components to classify the Q25 as a tablet instead of a telephony-capable phone. That can cascade into problems with:

- Google Messages
- RCS provisioning
- Google Messages pairing
- Play Store compatibility
- Android Auto behavior
- Play Integrity / certification behavior
- General phone-vs-tablet app layout decisions

The project should stop fighting individual symptoms one by one and instead implement a **phone identity normalization layer**.

The preferred spoof target is **Moto G72**, because it is a real Android phone using the same MediaTek Helio G99 / MT6789 platform family as the Q25. This is more hardware-plausible than spoofing a Pixel 7, which uses a totally different SoC class.

---

## Problem Found

The Q25 stock firmware appears to leak this identity:

```properties
ro.product.build.fingerprint=Xelex/Xelex10_Ultra/Xelex10_Ultra:14/20240427/UP1v:user/release-keys
```

Interpretation:

```text
Q25 is shipping with, or derived from, a Xelex10_Ultra tablet/base firmware identity.
```

Likely consequence:

```text
Google and Android app components see the Q25 as a tablet, not as a phone.
```

This explains why Google Messages / RCS fixes require multiple workarounds around device classification, tablet feature flags, Android ID reset, and Google app registration state.

---

## Strategy

Implement a **systemless KernelSU phone-identity module** that:

1. Prevents the Q25 from advertising itself as a tablet.
2. Forces Android to expose phone characteristics.
3. Removes tablet feature declarations.
4. Confirms telephony/SMS/calling features.
5. Optionally spoofs a real same-SoC Android phone identity.
6. Resets stale Google registration state after the identity change.

Do **not** directly edit `/system/build.prop`.

Use KernelSU/systemless overrides so the fix is reversible and can be reapplied after OTA updates.

---

## Identity Profile Order

Implement these profiles in this order:

```text
minimal_phone
moto_g72
pixel7_panther_fallback
```

### Default

Use this first:

```text
minimal_phone
```

### First escalation

If Google Messages / RCS still fails, escalate to:

```text
moto_g72
```

### Last-resort fallback

Only use this if Moto G72 still fails and there is evidence that Pixel spoofing is required for Google backend eligibility:

```text
pixel7_panther_fallback
```

Pixel 7 may be known to work for some Google backend checks, but it is not hardware-plausible for the Q25 because Pixel 7 uses a Google Tensor platform, not MediaTek Helio G99.

---

## `minimal_phone` Profile

The `minimal_phone` profile should make the smallest possible change while preserving Q25 identity.

### Build property override

```properties
ro.build.characteristics=phone
```

### Feature override

Create a systemless XML file such as:

```text
system/etc/permissions/q25_handset_override.xml
```

Contents:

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

### Purpose

This profile answers:

```text
Can we fix the tablet classification problem without spoofing another manufacturer/device?
```

Test this first.

---

## `moto_g72` Profile

Use Moto G72 as the first spoof profile because it is a real Helio G99 / MT6789 Android phone.

### Rationale

Moto G72 is preferable to Pixel 7 because:

- It is a real phone.
- It uses the same MediaTek Helio G99 / MT6789 SoC family as the Q25.
- Motorola Android is generally closer to stock Android than Samsung/MIUI/Realme skins.
- It is more plausible to Google/app compatibility checks than pretending the Q25 is a Tensor-based Pixel.

### Conservative first-stage props

Start with only phone-facing product props:

```properties
ro.product.manufacturer=motorola
ro.product.brand=motorola
ro.product.model=moto g72
```

Do **not** immediately spoof every fingerprint namespace unless testing proves it is required.

### Second-stage full fingerprint option

If the conservative Moto G72 profile does not fix Google/RCS behavior, add a separate explicit option:

```bash
q25ctl identity apply --profile moto_g72 --full-fingerprint
```

This should apply fuller product/device/name/fingerprint values for Moto G72.

Keep this behind an explicit flag because full fingerprint spoofing can affect:

- Play Store compatibility
- OTA behavior
- Play Integrity behavior
- app compatibility assumptions
- debugging clarity

---

## `pixel7_panther_fallback` Profile

Keep Pixel 7 as a last resort.

Example props used in earlier community fixes:

```properties
ro.product.model=Pixel 7
ro.product.name=panther
ro.product.device=panther
ro.product.manufacturer=Google
ro.product.brand=google
ro.product.model.for.attestation=Pixel 7
```

Use this only if:

1. `minimal_phone` fails.
2. `moto_g72` fails.
3. Google Messages/RCS behavior improves only under the Pixel profile.

---

## Required Google Registration Reset

After changing identity props or feature flags, stale Google registration state must be reset before testing.

Run this before adding the Google account or testing RCS:

```bash
adb shell su -c "settings delete secure android_id"
adb shell pm clear com.google.android.gms
adb shell pm clear com.google.android.apps.messaging
adb shell pm clear com.google.android.carrier
adb reboot
```

Then:

1. Wait for reboot.
2. Add Google account.
3. Install/update Google Messages.
4. Install/update Carrier Services.
5. Test RCS from a fresh state.

Reason:

```text
If Google already registered the Q25 as a tablet under the old Android ID, changing props afterward may not be enough. The device should enter Google registration fresh after the phone identity fix is active.
```

---

## KernelSU Module Target

Implement as a KernelSU/systemless module.

Expected module structure:

```text
modules/q25_phone_identity/
├── module.prop
├── service.sh
├── system.prop
└── system/
    └── etc/
        └── permissions/
            └── q25_handset_override.xml
```

### `module.prop`

```properties
id=q25_phone_identity
name=Q25 Phone Identity Fix
version=0.1.0
versionCode=1
author=Q25 community
description=Systemless phone identity normalization for Zinwa Q25. Fixes tablet classification and supports optional Moto G72 identity profile.
```

### `service.sh` profile logic

The module should be generated/configured by `q25ctl` depending on the selected profile.

Pseudo-logic:

```sh
#!/system/bin/sh

PROFILE="${Q25_IDENTITY_PROFILE:-minimal_phone}"

# Always force phone classification.
resetprop ro.build.characteristics phone

case "$PROFILE" in
  minimal_phone)
    # No manufacturer/device spoof beyond phone classification.
    ;;

  moto_g72)
    resetprop ro.product.manufacturer motorola
    resetprop ro.product.brand motorola
    resetprop ro.product.model "moto g72"
    ;;

  pixel7_panther_fallback)
    resetprop ro.product.manufacturer Google
    resetprop ro.product.brand google
    resetprop ro.product.model "Pixel 7"
    resetprop ro.product.name panther
    resetprop ro.product.device panther
    resetprop ro.product.model.for.attestation "Pixel 7"
    ;;

  *)
    # Unknown profile: fail safe by only forcing phone classification.
    ;;
esac
```

Implementation detail: environment variable handling may not be ideal inside KernelSU module boot context. It may be simpler for `q25ctl` to write a concrete `service.sh` for the selected profile at install time.

---

## CLI Commands to Add

Add identity commands to `q25ctl`:

```bash
q25ctl identity audit
q25ctl identity apply --profile minimal_phone
q25ctl identity apply --profile moto_g72
q25ctl identity apply --profile moto_g72 --full-fingerprint
q25ctl identity apply --profile pixel7_panther_fallback
q25ctl google reset-registration
q25ctl rcs verify
```

### `q25ctl identity audit`

Should print current relevant props:

```bash
adb shell getprop ro.build.characteristics
adb shell getprop ro.product.build.fingerprint
adb shell getprop ro.product.manufacturer
adb shell getprop ro.product.brand
adb shell getprop ro.product.model
adb shell getprop ro.product.name
adb shell getprop ro.product.device
adb shell pm list features | grep -i tablet
adb shell pm list features | grep -i telephony
```

It should flag known bad identity:

```text
BAD: ro.product.build.fingerprint starts with Xelex/Xelex10_Ultra/Xelex10_Ultra
BAD: device may be classified as tablet
ACTION: apply minimal_phone or moto_g72 identity profile, then reset Google registration
```

---

## Test Matrix

Test in this order:

### Test 1 — Stock identity audit

Before applying fixes:

```bash
q25ctl identity audit
```

Expected bad finding:

```text
Xelex/Xelex10_Ultra/Xelex10_Ultra tablet/base fingerprint detected.
```

### Test 2 — Minimal phone profile

```bash
q25ctl identity apply --profile minimal_phone
q25ctl google reset-registration
q25ctl rcs verify
```

Expected:

- `ro.build.characteristics=phone`
- no tablet hardware feature
- telephony features present
- Google Messages no longer behaves like tablet, if minimal fix is sufficient

### Test 3 — Moto G72 profile

If minimal fails:

```bash
q25ctl identity apply --profile moto_g72
q25ctl google reset-registration
q25ctl rcs verify
```

Expected:

- Q25 presents as phone
- manufacturer/brand/model look like Moto G72
- Google Messages/RCS behavior improves versus stock

### Test 4 — Full Moto G72 fingerprint

Only if conservative Moto G72 profile fails:

```bash
q25ctl identity apply --profile moto_g72 --full-fingerprint
q25ctl google reset-registration
q25ctl rcs verify
```

### Test 5 — Pixel fallback

Only if Moto G72 fails and there is reason to believe Pixel works:

```bash
q25ctl identity apply --profile pixel7_panther_fallback
q25ctl google reset-registration
q25ctl rcs verify
```

---

## Acceptance Criteria

This work is successful when:

```text
- Stock Xelex10_Ultra tablet identity is detected by q25ctl identity audit.
- q25ctl can apply minimal_phone identity as a systemless KernelSU module.
- q25ctl can apply moto_g72 identity as a systemless KernelSU module.
- Tablet hardware feature is unavailable after reboot.
- Telephony features are present after reboot.
- Google registration state can be reset after identity change.
- RCS provisioning can be tested from a clean state.
- Pixel fallback remains available but is not the default.
```

---

## Important Notes

- Do not edit `/system/build.prop` directly.
- Do not hardcode Pixel spoofing as the default.
- Do not immediately spoof every fingerprint namespace.
- Use `minimal_phone` first.
- Use `moto_g72` as the preferred same-SoC phone identity.
- Use `pixel7_panther_fallback` only as a last resort.
- Always reset Android ID and Google app state after identity changes.
- Identity changes should happen before Google account login during first-boot provisioning.

---

## Final Reasoning

The Q25 should not advertise itself as:

```text
Xelex/Xelex10_Ultra/Xelex10_Ultra
```

That appears to be a tablet/base firmware identity and is likely the root cause of Google Messages / RCS / Play Store / Android Auto classification issues.

The correct fix is a phone identity normalization layer. Moto G72 is the preferred spoof target because it is a real Helio G99 phone and therefore more plausible than Pixel 7. The implementation should be systemless, profile-based, reversible, and tested in stages.
