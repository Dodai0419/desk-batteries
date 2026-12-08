"""Times reading the Bluetooth battery levels two ways on this PC, each in a fresh PowerShell. Windows only.

  per device: one Get-PnpDeviceProperty call per device node (how most scripts and snippets do it)
  desk-batteries: the same device nodes, every property in one batched call (desk_batteries.PROBE)
Then the panel's API: the first request (runs the probe) and the next 100 (served from the cache).

Each row: min-median of `runs` (default 5). An A/A check (the batched probe timed twice) runs first;
over 15% spread it prints NOISY MACHINE and exits 3. Every run prints the devices it found.

Usage: python bench/bench.py [runs]
"""
import json, os, statistics, subprocess, sys, threading, time, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import desk_batteries as b  # noqa: E402

PER_DEVICE = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ids = @(Get-CimInstance Win32_PnPEntity -Filter "PNPDeviceID LIKE 'BTH%DEV[_]%' AND NOT PNPDeviceID LIKE 'BTHLEDEVICE%'" | ForEach-Object PNPDeviceID)
$rows = foreach ($id in $ids) { foreach ($k in '__KEY__','DEVPKEY_Device_FriendlyName') {
  $p = Get-PnpDeviceProperty -InstanceId $id -KeyName $k -ErrorAction SilentlyContinue
  if ($p.Data -ne $null) { [pscustomobject]@{id=$id; k=$k; v=$p.Data} } } }
$rows | ConvertTo-Json -Compress
""".replace("__KEY__", b.BATTERY_KEY)


def run(script):
    t = time.perf_counter()
    out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True, text=True, encoding="utf-8").stdout.strip()
    return time.perf_counter() - t, b.parse(json.loads(out)) if out else []


if os.name != "nt":
    sys.exit("Windows only")
runs = int(sys.argv[1]) if len(sys.argv) > 1 else 5
subprocess.run(["powershell", "-NoProfile", "-Command", "'warm'"], capture_output=True)  # PowerShell's own first start is not counted
names = lambda devs: sorted(d["name"] + " " + str(d["level"]) + "%" for d in devs)
a1 = [run(b.PROBE) for _ in range(runs)]
a2 = [run(b.PROBE) for _ in range(runs)]
spread = abs(min(r[0] for r in a1) - min(r[0] for r in a2)) / min(r[0] for r in a1 + a2)
print(f"A/A spread (batched vs itself): {spread * 100:.0f}%")
if spread > 0.15:
    print("NOISY MACHINE: re-run later")
    sys.exit(3)
per = [run(PER_DEVICE) for _ in range(runs)]
for label, results in (("per device", per), ("desk-batteries (batched)", a1 + a2)):
    ts = [r[0] for r in results]
    print(f"{label}: {min(ts):.1f}-{statistics.median(ts):.1f} s (min-median of {len(ts)})")
    for k, r in enumerate(results, 1):
        print(f"  run {k}: {r[0]:.1f} s, devices found: {names(r[1])}")
sets = {tuple(names(r[1])) for r in per + a1 + a2}
print("same devices found in every run of both ways" if len(sets) == 1 else f"DEVICE LISTS DIFFER between runs: {sorted(sets)}")

cache = b.Cache(b.read_windows, 60)
first = time.perf_counter(); cache.get(); first = time.perf_counter() - first
t = time.perf_counter()
for _ in range(100):
    cache.get()
print(f"panel API: first request {first:.1f} s (runs the probe), next 100 requests {(time.perf_counter() - t) / 100 * 1000:.3f} ms each (cache, total / 100)")
