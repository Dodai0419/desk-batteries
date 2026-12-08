"""desk-batteries: the battery level of every wireless mouse, keyboard, headset and earbud on your PC,
on a full-screen page for an old phone on your desk.

  python desk_batteries.py --demo           print sample devices (any OS)
  python desk_batteries.py                  print this PC's devices (Windows)
  python desk_batteries.py --serve          serve the panel; open the printed URL on your phone

Standard library only. Reads what Windows itself knows (the Bluetooth battery level shown in Settings)
with one batched query, and caches it, so any number of phones can refresh without slowing the PC.
"""
import argparse, http.server, json, os, socket, subprocess, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BATTERY_KEY = "{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2"  # DEVPKEY_Bluetooth_Battery, what Settings > Bluetooth shows
# One PowerShell run: list the Bluetooth device nodes, then ask for both properties of all of them in a single call.
# The batched call returns one row per (device, property), but some rows can come back as copies of another
# device's row, so a device silently drops out. Any (device, property) pair missing from the batch is asked again,
# one device at a time.
PROBE = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$keys = '__KEY__','DEVPKEY_Device_FriendlyName'
$ids = @(Get-CimInstance Win32_PnPEntity -Filter "PNPDeviceID LIKE 'BTH%DEV[_]%' AND NOT PNPDeviceID LIKE 'BTHLEDEVICE%'" | ForEach-Object PNPDeviceID)
if ($ids.Count) {
  $rows = @(Get-PnpDeviceProperty -InstanceId $ids -KeyName $keys -ErrorAction SilentlyContinue)
  $seen = @{}; foreach ($r in $rows) { $seen["$($r.InstanceId)|$($r.KeyName)"] = 1 }
  foreach ($id in $ids) { foreach ($k in $keys) { if (-not $seen.ContainsKey("$id|$k")) {
    $rows += @(Get-PnpDeviceProperty -InstanceId $id -KeyName $k -ErrorAction SilentlyContinue) } } }
  $rows | Where-Object { $_.Data -ne $null } | ForEach-Object { [pscustomobject]@{id=$_.InstanceId; k=$_.KeyName; v=$_.Data} } | ConvertTo-Json -Compress
}
""".replace("__KEY__", BATTERY_KEY)
KINDS = (("buds", "earbuds"), ("airpods", "earbuds"), ("headset", "headset"), ("headphone", "headset"), ("wh-", "headset"),
         ("keys", "keyboard"), ("keyboard", "keyboard"), ("mouse", "mouse"), ("mx ", "mouse"), ("controller", "controller"),
         ("gamepad", "controller"), ("xbox", "controller"), ("dualsense", "controller"), ("pen", "pen"), ("watch", "watch"))


def kind_of(name):
    low = name.lower() + " "
    return next((k for word, k in KINDS if word in low), "device")


def parse(rows):
    """[{id,k,v}] from the probe -> devices with a battery level, lowest first. Duplicate rows are merged."""
    by_id = {}
    for r in rows if isinstance(rows, list) else [rows]:
        by_id.setdefault(r["id"], {})[r["k"]] = r["v"]
    devices = {}
    for props in by_id.values():
        level, name = props.get(BATTERY_KEY), props.get("DEVPKEY_Device_FriendlyName")
        if level is None or not name:
            continue
        devices[name] = {"name": name, "level": int(level), "kind": kind_of(name)}
    return sorted(devices.values(), key=lambda d: (d["level"], d["name"].lower()))


def read_windows():
    out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PROBE],
                         capture_output=True, text=True, encoding="utf-8", timeout=120).stdout.strip()
    return parse(json.loads(out)) if out else []


def read_demo():
    return parse(json.loads((HERE / "examples" / "demo-probe.json").read_text(encoding="utf-8")))


class Cache:
    """Readings are reused for `ttl` seconds; only one probe runs at a time, however many phones ask."""
    def __init__(self, reader, ttl):
        self.reader, self.ttl, self.lock, self.at, self.value = reader, ttl, threading.Lock(), 0.0, []

    def get(self):
        with self.lock:
            if time.monotonic() - self.at > self.ttl:
                self.value, self.at = self.reader(), time.monotonic()
            return {"devices": self.value, "read_at": time.strftime("%H:%M:%S"), "ttl": self.ttl}


def table(devices, warn):
    if not devices:
        return "No wireless device with a battery level. Pair one in Settings > Bluetooth, or try --demo."
    lines = []
    for d in devices:
        bar = "#" * (d["level"] // 10) + "." * (10 - d["level"] // 10)
        flag = "  LOW" if d["level"] <= warn else ""
        lines.append(f"{d['level']:3d}% [{bar}] {d['name']:<28} {d['kind']:<10}{flag}")
    return "\n".join(lines)


def lan_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))  # no packet is sent; this only picks the outgoing interface
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def make_server(cache, host, port, warn):
    page = (HERE / "panel.html").read_text(encoding="utf-8").replace("__WARN__", str(warn))

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/api/batteries"):
                body, ctype = json.dumps(cache.get()).encode(), "application/json"
            elif self.path in ("/", "/index.html"):
                body, ctype = page.encode(), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return http.server.ThreadingHTTPServer((host, port), Handler)


def serve(cache, host, port, warn):
    httpd = make_server(cache, host, port, warn)
    print(f"desk-batteries: open http://{lan_ip() if host == '0.0.0.0' else host}:{port}/ on your phone (same Wi-Fi). Ctrl+C stops.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(description="Wireless device batteries, on your desk phone.")
    ap.add_argument("--demo", action="store_true", help="sample devices instead of this PC")
    ap.add_argument("--json", action="store_true", help="print JSON instead of a table")
    ap.add_argument("--serve", action="store_true", help="serve the phone panel")
    ap.add_argument("--host", default="0.0.0.0", help="0.0.0.0 = reachable from your Wi-Fi (default); 127.0.0.1 = this PC only")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--ttl", type=int, default=60, help="seconds a reading is reused (default 60)")
    ap.add_argument("--warn", type=int, default=20, help="level at or under which a device is shown as low (default 20)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")
    if not a.demo and os.name != "nt":
        sys.exit("Reading this PC needs Windows. Use --demo to see the panel anywhere.")
    reader = read_demo if a.demo else read_windows
    if a.serve:
        serve(Cache(reader, a.ttl), a.host, a.port, a.warn)
        return 0
    devices = reader()
    print(json.dumps(devices, indent=1) if a.json else table(devices, a.warn))
    return 0


if __name__ == "__main__":
    sys.exit(main())
