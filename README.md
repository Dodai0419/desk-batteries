<div align="center">

# desk-batteries

**See the battery of every wireless mouse, keyboard, headset and earbud on your PC, on an old phone on your desk.**

[BatteryHub](https://github.com/krisgfx9/Wireless-Device-Battery-Monitor) puts battery levels on the Windows taskbar. [PhoneBox](https://github.com/ersinkoc/phonebox) turns an old phone into a desk panel. This does the first job on the second screen: one Python file, no install, no app on the phone.

Works with **Claude Code** and **Codex**.

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg) ![Status: prototype](https://img.shields.io/badge/status-prototype-orange.svg) ![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg) ![Dependencies: none](https://img.shields.io/badge/dependencies-none-green.svg) [![CI](https://github.com/Dodai0419/desk-batteries/actions/workflows/ci.yml/badge.svg)](https://github.com/Dodai0419/desk-batteries/actions/workflows/ci.yml)

![The panel in a phone browser, demo data](docs/panel-demo.png)

</div>

## Quick start
```bash
git clone https://github.com/Dodai0419/desk-batteries && cd desk-batteries
python desk_batteries.py --serve
```
```
desk-batteries: open http://192.168.1.23:8766/ on your phone (same Wi-Fi). Ctrl+C stops.
```
Open that address in the phone's browser and add it to the home screen. No app to install.

Just the numbers, in the terminal:
```bash
python desk_batteries.py          # this PC (Windows)
python desk_batteries.py --demo   # sample devices, any OS
```
```
 15% [#.........] MX Anywhere 3S Mouse         mouse       LOW
 40% [####......] WH-1000XM5                   headset
 60% [######....] Galaxy Buds2 Pro             earbuds
 85% [########..] Xbox Wireless Controller     controller
100% [##########] Wave Keys                    keyboard
```

## Install in Claude Code
```bash
/plugin marketplace add Dodai0419/desk-batteries
/plugin install desk-batteries@desk-batteries
```
Then ask: *"How much battery do my earbuds and mouse have left?"*

Codex: `git clone https://github.com/Dodai0419/desk-batteries && cp -r desk-batteries/skills/* ~/.codex/skills/` (or copy `AGENTS.md` into your project).


## Use with Codex
```bash
codex plugin marketplace add Dodai0419/desk-batteries
```
Or copy the skill: `git clone https://github.com/Dodai0419/desk-batteries && cp -r desk-batteries/skills/* ~/.codex/skills/`, or copy `AGENTS.md` into your project root.

## The problem
- Windows hides Bluetooth battery levels three clicks deep in Settings, one device at a time.
- The mouse dies in the middle of a call or a match, because nothing warned you at 15%.
- A spare phone sits in a drawer. Desk-panel apps exist, but they need an agent install, an Android app and pairing.

## The solution
| Idea | Fixes |
|------|-------|
| **One batched query** | All Bluetooth devices and their battery in a single `Get-PnpDeviceProperty` call, re-asking only rows the batch dropped: 11-22 s instead of 65-67 s for one call per device on the same PC |
| **A plain web page** | Any phone or tablet browser on your Wi-Fi is the panel. Nothing to install on the phone |
| **Cache in front of the probe** | Readings are reused for 60 s, so five phones refreshing cost one query, and repeat requests take under 0.02 ms |
| **Lowest first, red at 20%** | The device about to die is the first tile, and the tab title says how many are low |
| **One file, standard library** | 154 lines of Python and a 54-line page. Read-only, no admin |

## What you see

The panel (screenshot at the top) shows one tile per device: big percentage, name, kind (mouse, keyboard, earbuds, headset, controller, pen, watch), and a fill that turns yellow at 50% and red at the `--warn` level. It refreshes itself every `--ttl` seconds and says so at the bottom. If the PC goes away, it shows "PC not reachable, retrying..." and comes back on its own.

A real run on a Windows 11 laptop with a Logitech Lift mouse and Wave Keys keyboard paired over Bluetooth:

![Live run on Windows 11](docs/live.svg)

The JSON API, for your own widgets or Home Assistant:
```bash
curl http://192.168.1.23:8766/api/batteries
```
```json
{"devices": [{"name": "MX Anywhere 3S Mouse", "level": 15, "kind": "mouse"},
             {"name": "WH-1000XM5", "level": 40, "kind": "headset"}],
 "read_at": "09:42:54", "ttl": 60}
```

## Options
| Flag | Default | What it does |
|---|---|---|
| `--serve` | off | Serve the phone panel instead of printing |
| `--host` | `0.0.0.0` | `0.0.0.0` = reachable from your Wi-Fi; `127.0.0.1` = this PC only |
| `--port` | `8766` | Port of the panel |
| `--ttl` | `60` | Seconds a reading is reused before Windows is asked again |
| `--warn` | `20` | Level at or under which a device is shown as low |
| `--json` | off | Print JSON instead of the table |
| `--demo` | off | Sample devices, works on any OS |

## How it reads the batteries
Windows stores the level it gets from a Bluetooth device in the device property `{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2` (`DEVPKEY_Bluetooth_Battery`), the number Settings shows. desk-batteries lists the Bluetooth device nodes (`BTHENUM\DEV_*` and `BTHLE\DEV_*`) through CIM, then asks for that property and the friendly name of all of them in one `Get-PnpDeviceProperty` call. That batched call sometimes returns a copy of one device's row in place of another device's row, so a device can silently drop out; every (device, property) pair missing from the batch is therefore asked again, one device at a time. Duplicate rows are merged; devices without a level (car audio, speakers on mains power) are left out.

## Why this instead of BatteryHub or PhoneBox
| | BatteryHub | PhoneBox | desk-batteries |
|---|---|---|---|
| Where the levels show | Windows taskbar | Phone app (155 widgets) | Any browser on your Wi-Fi |
| Devices covered | Bluetooth devices Windows knows a level for, plus vendor protocols (Logitech, Razer, SteelSeries, Corsair, HyperX dongles and more) | PC stats, AI sessions, media (battery not checked) | Bluetooth devices Windows knows a level for |
| Install | Installer or portable zip (C++) | Desktop agent (.NET) + Android app | `python desk_batteries.py --serve` |
| Size | ~350 KB app | .NET agent + Android app | 154 + 54 lines |

If your mouse or headset talks to the PC through its own USB dongle, Windows usually does not know its level: use BatteryHub for those.

## Benchmarks
Same PC (Windows 11 laptop, Python 3.11, six Bluetooth device nodes, two with a level), same device nodes, each probe in a fresh PowerShell. min-median of 5 runs (per device) and 10 runs (batched; the A/A check runs it twice). Reproduce: `python bench/bench.py 5`; it prints the devices found in every run.

| | one query per device | desk-batteries |
|---|---|---|
| Read all levels (min-median) | 65.0-67.4 s | 11.1-21.8 s (5.9x faster min/min, 3.1x median/median) |
| Devices found | LIFT 100%, Wave Keys 100% in 5/5 runs | LIFT 100%, Wave Keys 100% in 10/10 runs |
| Panel request, first | not applicable | 11.3 s (runs the probe) |
| Panel request, next 100 | not applicable | under 0.02 ms each (cache) |

"One query per device" is the same device list with one `Get-PnpDeviceProperty` call per device and property, the usual way scripts read this. BatteryHub and PhoneBox were not run: BatteryHub is a compiled C++ app and PhoneBox needs its .NET agent and Android app; both are compared above by what their READMEs describe, not by timing. Batched runs are either about 11 s (the batch came back complete) or 21-35 s (rows were missing and re-asked one by one); before that re-ask was added, one bench run missed the LIFT mouse.

## Known limits
- Windows only for live readings (`--demo` runs anywhere).
- Only devices that report a battery to Windows over Bluetooth. Vendor dongles are BatteryHub's job.
- No charging or asleep state: Windows does not expose them in this property.
- The panel has no password. It shows device names and levels only, but use `--host 127.0.0.1` on networks you do not trust.

## Inspired by
- [krisgfx9/Wireless-Device-Battery-Monitor](https://github.com/krisgfx9/Wireless-Device-Battery-Monitor) (BatteryHub) — every wireless device's battery in one glance, red at 20% (GPL-3.0; README only, no code).
- [ersinkoc/phonebox](https://github.com/ersinkoc/phonebox) — an old phone as a desk panel for the computer (MIT; idea only, no code).

## Roadmap
- [ ] Linux readings through `upower`.
- [ ] Optional push to a phone notification when a device drops under `--warn`.
- [ ] Home Assistant sensor example using `/api/batteries`.

## License
MIT
