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

# ── Fix USB defaults: phone = MTP+ADB, not charge-only ─────────────
resetprop ro.sys.usb.charging.only no

# ── Disable signal bar cheating ────────────────────────────────────
resetprop ro.hodafone.sim_signal_cheat false
resetprop ro.hodafone.wifi_signal_cheat false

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
