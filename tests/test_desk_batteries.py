import json, sys, threading, unittest, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import desk_batteries as b  # noqa: E402


class Parse(unittest.TestCase):
    def test_demo_devices_lowest_first_and_merged(self):
        devices = b.read_demo()
        self.assertEqual([d["level"] for d in devices], [15, 40, 60, 85, 100])
        self.assertEqual(sum(d["name"] == "Wave Keys" for d in devices), 1)  # repeated probe rows merge

    def test_device_without_battery_is_left_out(self):
        self.assertNotIn("Car Audio", [d["name"] for d in b.read_demo()])

    def test_single_row_object_is_accepted(self):
        # ConvertTo-Json prints an object, not a list, when there is one row
        self.assertEqual(b.parse({"id": "x", "k": b.BATTERY_KEY, "v": 5}), [])

    def test_kinds(self):
        self.assertEqual(b.kind_of("Galaxy Buds2 Pro"), "earbuds")
        self.assertEqual(b.kind_of("Wave Keys"), "keyboard")
        self.assertEqual(b.kind_of("WH-1000XM5"), "headset")
        self.assertEqual(b.kind_of("Something"), "device")

    def test_table_flags_low(self):
        out = b.table(b.read_demo(), 20)
        self.assertIn("LOW", out.splitlines()[0])
        self.assertNotIn("LOW", out.splitlines()[1])
        self.assertIn("No wireless device", b.table([], 20))


class CacheTest(unittest.TestCase):
    def test_reader_runs_once_within_ttl(self):
        calls = []
        c = b.Cache(lambda: calls.append(1) or [], ttl=60)
        for _ in range(5):
            c.get()
        self.assertEqual(len(calls), 1)


class Server(unittest.TestCase):
    def test_panel_and_api(self):
        httpd = b.make_server(b.Cache(b.read_demo, 60), "127.0.0.1", 0, 20)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{httpd.server_address[1]}"
            self.assertIn("const WARN = 20;", urllib.request.urlopen(url + "/").read().decode())
            api = json.loads(urllib.request.urlopen(url + "/api/batteries").read())
            self.assertEqual(len(api["devices"]), 5)
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
