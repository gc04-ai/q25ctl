# Host Setup

**Status:** Draft

## Prerequisites

- Python 3.11+
- ADB (platform-tools)
- Fastboot (platform-tools)
- USB cable (data-capable)

## Installation

```bash
pip install .
```

## Platform notes

| Platform | Notes |
|----------|-------|
| Linux | Install `android-platform-tools` via package manager |
| macOS | Install via `brew install android-platform-tools` |
| Windows | Download platform-tools from Google and add to PATH |
| WSL | USB passthrough requires `usbipd-win`; USB mode transitions may be flaky |
