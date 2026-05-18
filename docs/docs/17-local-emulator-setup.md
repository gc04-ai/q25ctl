# Local Emulator Setup (Tier 1 Test Environment)

## AVD Configuration

| Field | Value |
|---|---|
| Name | `Q25_Google_API_34` |
| Image | `system-images;android-34;google_apis;arm64-v8a` |
| Resolution | 720×720 |
| Density | 300 dpi |
| RAM | 2048 MB |
| Android | 14 (API 34) |
| Build | `sdk_gphone64_arm64-userdebug 14 UE1A.230829.050` |
| Host | macOS (darwin) |

## Host Tool Versions

| Tool | Version | Path |
|---|---|---|
| adb | 1.0.41 (37.0.0) | `~/Library/Android/sdk/platform-tools/adb` |
| fastboot | 37.0.0-14910828 | `~/Library/Android/sdk/platform-tools/fastboot` |
| Emulator | 36.5.11 | `~/Library/Android/sdk/emulator/emulator` |
| JDK | 17.0.9 | `~/jdk17/jdk-17.0.9+9/Contents/Home` |

## q25ctl Version

`q25-day0` commit `f144973` on `work` branch.

## Emulator vs Q25 Device Differences

| Aspect | Emulator | Q25 Target |
|---|---|---|
| Characteristics | `emulator` | `phone` |
| Manufacturer | Google | Zinwa/Motorola (spoofed) |
| Model | `sdk_gphone64_arm64` | Q25 / moto g72 (spoofed) |
| Board platform | `goldfish_arm64` | `mt6789` |
| Root access | None (no `su`) | KernelSU Next |
| KSU modules | Absent | busybox-ndk, zygisknext, pif, tricky_store, tricky_addon |
| Telephony features | Partial (missing `telephony.messaging`) | Full |
| First API level | 34 | 31 |

## Smoke Test Results (2026-05-18)

All commands from Tier 1 emulator smoke plan (`docs/16-emulator-vs-device-test-plan.md`) executed successfully without crashes:

| # | Command | Result | Notes |
|---|---|---|---|
| 1 | `q25ctl doctor` | PASS | All checks green |
| 2 | `q25ctl wait-for-adb` | PASS | Device detected immediately |
| 3 | `q25ctl baseline capture` | PASS | 18/19 captured; `proc-partitions` expected fail |
| 4 | `q25ctl identity detect` | PASS | 13/13 artifacts collected |
| 5 | `q25ctl identity verify` | PASS (1/3 gates) | Expected failures (emulator ≠ phone) |
| 6 | `q25ctl attestation verify --mode baseline` | PASS (1/6 checks) | Expected failures (non-Q25 props) |
| 7 | `q25ctl attestation verify --mode ben-fix` | PASS (graceful FAIL) | No KSU modules; clear remediation |
| 8 | `q25ctl attestation assist --mode ben-fix --yes` | PASS | 8/8 steps confirmed non-interactively |

All log, state, and backup artifacts saved to `.q25ctl/`.
