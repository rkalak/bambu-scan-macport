"""Run with python3 -B tests/test_s1_health.py."""

from datetime import datetime
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import s1_health as health


class USBTests(unittest.TestCase):
    def test_secondary_id_and_absent_device(self):
        device = {"idVendor": 0x807C, "idProduct": 0x706D, "IORegistryEntryID": 321}
        with patch.object(health.subprocess, "check_output",
                          side_effect=[plistlib.dumps([device]), plistlib.dumps([]), OSError()]):
            self.assertEqual(health.usb_snapshot(), {321: {}})
            self.assertEqual(health.usb_snapshot(), {})
            self.assertIsNone(health.usb_snapshot())

    def test_filter_and_track_each_wine_handle(self):
        def client(name, key, count):
            return {"IOObjectClass": "AppleUSBHostInterfaceUserClient",
                    "IORegistryEntryID": key, "IORegistryEntryName": name,
                    "UsbUserClientBufferStatistics": {"IOMemoryDescriptor": count}}

        device = {"idVendor": 0x39ED, "idProduct": 4, "IORegistryEntryID": 123,
                  "USB Serial Number": "private", "IORegistryEntryChildren": [
                      {"bInterfaceNumber": 2, "IORegistryEntryChildren": [
                          client("winedevice.exe", 9, 30), client("other", 8, 900)]},
                      {"bInterfaceNumber": 1, "IORegistryEntryChildren": [
                          client("winedevice.exe", 5, 15)]}]}
        with patch.object(health.subprocess, "check_output",
                          return_value=plistlib.dumps([device, dict(device, idProduct=1)])):
            devices = health.usb_snapshot()
        self.assertEqual(devices, {123: {(2, 9): 30, (1, 5): 15}})
        usb = health.USB()
        self.assertEqual(usb.report(devices, 0, 10), "usb=waiting if1=15(?) if2=30(?)")
        # Progress on one interface despite a counter reset on the other.
        changed = {123: {(2, 9): 31, (1, 5): 0}}
        self.assertEqual(usb.report(changed, 3, 10), "usb=active if1=0(?) if2=31(+1)")
        self.assertIn("stalled", usb.report(changed, 13, 10))
        self.assertIn("waiting", usb.report({123: {(2, 10): 80}}, 14, 10))

    def test_no_false_progress_on_reconnect(self):
        usb = health.USB()
        self.assertEqual(usb.report(None, 0, 1), "usb=unavailable")
        self.assertEqual(usb.report({1: {}}, 1, 1), "usb=no-wine-handles")
        self.assertIn("no-counters", usb.report({1: {(0, 5): None}}, 2, 1))
        self.assertEqual(usb.report({}, 3, 1), "usb=disconnected")
        self.assertIn("waiting", usb.report({2: {(0, 5): 20}}, 4, 1))


class LogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "wine.log"
        self.log = health.WineLog()

    def report(self, second):
        result = self.log.report(self.path, datetime(2026, 1, 1, 9, 0, second), 10)
        self.assertNotIn("private", result)
        return result

    def test_warning_independent_of_background_traffic(self):
        self.path.write_bytes(b"[2026-01-01 09:00:00.100] [UiWatchDog] UI unresponsive, private\n"
                              b"[2026-01-01 09:00:01.000] [info] JsonRpc receive: private\n")
        self.assertIn("rpc=active", self.report(2))
        self.assertIn("ui=freeze-warning", self.report(2))
        with self.path.open("ab") as stream:
            stream.write(b"[2026-01-01 09:00:10.000] [UiWatchDog] UI recovered\n")
        self.assertIn("rpc=stale", self.report(11))
        self.assertIn("ui=recovered", self.report(11))

    def test_scan_updates_are_separate_from_incoming_commands(self):
        self.path.write_bytes(
            b'[2026-01-01 09:00:00.001] JsonRpc push: {"method":"SetScanStatus","params":'
            b'{"distance":204,"frame_total":7,"framerate":18,"pointCloudCount":410,'
            b'"markerPointCount":3,"serial":"private","project":"private"}}\n'
            b'[2026-01-01 09:00:00.002] JsonRpc push: {"method":"SetScanStatus",broken}\n')
        self.assertIn("rpc=unseen ui=unknown fps=18 frames=7 points=410 markers=3 mm=204", self.report(1))
        self.assertNotIn("points=", self.report(12))

    def test_log_lifecycle_and_partial_lines(self):
        self.assertIn("rpc=unavailable", self.report(1))
        self.path.write_bytes(b"[2026-01-01 09:00:00.000] JsonRpc receive: private")
        self.assertIn("rpc=unseen", self.report(1))
        with self.path.open("ab") as stream:
            stream.write(b"\n[2026-99-99 00:00:00.000] JsonRpc receive: private\n")
        self.assertIn("last=2026-01-01T09:00:00.000", self.report(1))
        self.path.write_bytes(b"private" * 100 + b"\n")
        self.assertEqual(self.report(2), "rpc=unseen ui=unknown")
        self.path.write_bytes(b"[2026-01-01 09:00:03.000] JsonRpc receive: private\n")
        self.assertIn("rpc=active", self.report(4))
        self.path.rename(self.path.with_suffix(".bak"))
        self.path.touch()
        self.assertEqual(self.report(5), "rpc=unseen ui=unknown")


if __name__ == "__main__":
    unittest.main()
