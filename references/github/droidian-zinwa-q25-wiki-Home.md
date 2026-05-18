Source: https://github.com/JamiKettunen/droidian-zinwa-q25/wiki
Fetched: 2026-05-17

# droidian-zinwa-q25 wiki

## Known functionality issues
1. Cellular modem — pulseaudio crashes on answering call
2. MMS — not working yet
3. Battery life — needs work
4. Display backlight control — unknown
5. Non-QWERTY layouts — untested
6. Keyboard — sym+e/r/z/x/m/0 hold combos eaten by kernel driver
7. Headphones — need replug if booted with them in
8. Microphone — always routed from 3.5mm
9. Hotspot — doesn't work
10. USB MTP — use SSH/SFTP instead
11. Camera — may not launch
12. Boot speed — slow

## Flashing
- Enter bootloader: Power+VolUp, adb reboot bootloader, or `reboot -f bootloader`
- Single-boot: fastboot flash boot + userdata
- Dual-boot: requires repartitioning userdata

## Post-install
- Change password from 1234
- Enable cellular data with APN setup
- Display scaling in /etc/phosh/phoc.ini
- Waydroid for Android apps

Full content too long for this summary — see wiki directly for complete multi-section document including keyboard layout, SSH, VNC, zram, podman, kernel building, etc.
