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

# Set USB default to MTP+ADB (phone behavior, not charge-only tablet)
resetprop persist.sys.usb.config mtp,adb

echo "[q25_phone_identity] service.sh: profile=$PROFILE, characteristics=phone, usb=mtp,adb" >> /data/local/tmp/q25_identity/boot.log
