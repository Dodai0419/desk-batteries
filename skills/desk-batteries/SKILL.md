---
name: desk-batteries
description: Use when the user asks how much battery their wireless mouse, keyboard, headset, earbuds or controller has left on a Windows PC, wants a low-battery check, or wants those levels on a spare phone or tablet as a desk panel.
---

# desk-batteries

Reads the battery level Windows knows for each paired Bluetooth device (the number in Settings > Bluetooth) with one batched PowerShell query, prints it, or serves a full-screen panel for a phone on the same Wi-Fi.

## Steps
1. Quick answer: `python desk_batteries.py` (Windows). Lowest battery is listed first; `LOW` marks 20% or less (`--warn N` changes it). `--json` gives machine-readable output.
2. Desk panel: `python desk_batteries.py --serve`, then tell the user to open the printed `http://<pc-ip>:8766/` on the phone (same Wi-Fi). `--host 127.0.0.1` keeps it on this PC only. Readings are cached for `--ttl` seconds (default 60).
3. No Windows or no devices: `python desk_batteries.py --demo` shows sample devices.

## Notes
- Only devices that report their battery to Windows appear (most Bluetooth mice, keyboards, earbuds, headsets, controllers). Devices on a vendor USB dongle (Logitech Unifying/Bolt, Razer HyperSpeed...) usually do not; point the user to BatteryHub (krisgfx9/Wireless-Device-Battery-Monitor) for those.
- Read-only, no admin needed.
