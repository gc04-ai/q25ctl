# Troubleshooting

**Status:** Draft

- Run `q25ctl doctor` first to check host and device state.
- If ADB does not see the device, check USB cable, drivers, and developer options.
- Under WSL, USB re-enumeration during bootloader transitions may require `usbipd-win` reattach.
