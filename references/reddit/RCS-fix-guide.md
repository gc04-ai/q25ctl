Source: https://old.reddit.com/r/Zinwa/comments/1sh25at/updated_zinwa_q25_unlocking_google_messages/
Fetched: 2026-05-17
Author: u/Ready-Pitch1741
Title: [UPDATED] Zinwa Q25: Unlocking Google Messages Account Pairing and QR Device Pairing

---

# Overview

The Zinwa Q25 is a phone. However, in Google's device database, Google Messages incorrectly classifies it as a tablet and locks out phone-only features like account pairing and QR device pairing.

This guide corrects that misclassification so Messages can recognize the Q25 as the phone it actually is, unlocking RCS provisioning and both pairing methods.

**Requirements:**
- Zinwa Q25 running Android 14
- KernelSU installed with root access granted to Shell
- ADB set up on a Windows PC
- Active SIM with a phone number

# Part 1 — KernelSU Module: Correct Device Identity

This creates a persistent systemless module that corrects the device's reported characteristics at boot.

## Step 1: Enter Root Shell
```
adb shell
su
```

## Step 2: Create the Module Directory
```
mkdir -p /data/adb/modules/q25_phone_fix/system/etc/permissions
```

## Step 3: Create module.prop
```
echo "id=q25_phone_fix" > /data/adb/modules/q25_phone_fix/module.prop
echo "name=Q25 Messages Pairing Fix" >> /data/adb/modules/q25_phone_fix/module.prop
echo "version=1.0" >> /data/adb/modules/q25_phone_fix/module.prop
echo "versionCode=1" >> /data/adb/modules/q25_phone_fix/module.prop
echo "author=You" >> /data/adb/modules/q25_phone_fix/module.prop
echo "description=Corrects device identity to unlock Google Messages phone features." >> /data/adb/modules/q25_phone_fix/module.prop
```

## Step 4: Create Permissions XML Override
```
cat << 'EOF' > /data/adb/modules/q25_phone_fix/system/etc/permissions/q25_handset_override.xml
<?xml version="1.0" encoding="utf-8"?>
<permissions>
    <unavailable-feature name="android.hardware.type.tablet" />
    <feature name="android.hardware.telephony" />
</permissions>
EOF
```

## Step 5: Create service.sh — Boot-Time Property Correction
```
cat > /data/adb/modules/q25_phone_fix/service.sh << 'EOF'
#!/system/bin/sh
resetprop ro.build.characteristics phone
resetprop ro.product.model "Pixel 7"
resetprop ro.product.name panther
resetprop ro.product.device panther
resetprop ro.product.manufacturer Google
resetprop ro.product.brand google
resetprop ro.product.model.for.attestation "Pixel 7"
EOF
```

## Step 6: Set Permissions
```
chmod -R 755 /data/adb/modules/q25_phone_fix
chmod 644 .../q25_handset_override.xml
chmod 755 .../service.sh
```

## Step 7: Reboot
```
reboot
```

## Step 8: Verify
Check: ro.build.characteristics → phone, ro.product.model → Pixel 7, tablet feature absent, telephony features present.

# Part 2 — Android Compat Flags
```
adb shell am compat enable OVERRIDE_MIN_ASPECT_RATIO_LARGE com.google.android.apps.messaging
adb shell am compat enable OVERRIDE_MIN_ASPECT_RATIO com.google.android.apps.messaging
adb shell am compat enable OVERRIDE_MIN_ASPECT_RATIO_MEDIUM com.google.android.apps.messaging
adb shell am force-stop com.google.android.apps.messaging
```

# Part 3 — Install Carrier Services
Install from Play Store, grant all permissions.

# Part 4 — Fix Phone Number Detection
```
adb shell
su
settings put global rcs_phone_number +1XXXXXXXXXX
settings put secure rcs_phone_number +1XXXXXXXXXX
settings put global bugle_rcs_enabled 1
```

# Part 5 — Reset Android ID
```
adb shell
su
settings delete secure android_id
```
Reboot. Wait 15-30 min for re-registration.

# Part 6 — Re-authenticate Google Account
Remove and re-add Google account in Settings.

# Part 7 — Trigger RCS Provisioning
Open Messages → Settings → Chat features → toggle off/on.

# Part 8 — Verify Everything
Check characteristics, model, tablet feature, telephony, rcs_phone_number, bugle_rcs_enabled.

---

**Summary of What Each Step Addresses:**
- KSU module XML override — Incorrect tablet hardware feature flag
- service.sh — Runtime device identity misclassification
- Compat flags — Jetpack WindowManager secondary form factor check
- Carrier Services install — Missing RCS provisioning handler
- Phone number injection — Non-standard MSISDN slot
- Android ID reset — Stale tablet classification in Google's database
- Google account re-auth — Invalidated auth token
