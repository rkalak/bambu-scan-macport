#!/usr/bin/env python3
"""Read-only S1 diagnostics. USB activity and RPCs do not prove preview frames or UI health."""

import argparse
from datetime import datetime
import json
import math
import os
from pathlib import Path
import plistlib
import re
import subprocess
import time


LOG = Path.home() / "Library/Application Support/BambuScan/Logs/wine.log"
S1_IDS = {(0x39ED, 0x0004), (0x807C, 0x706D)}
TIMESTAMP = re.compile(rb"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3})\]")
WATCHDOG = re.compile(rb"\[UiWatchDog\] UI (unresponsive|responsive|recovered|resumed)\b", re.I)


def wine_handles(device):
    """Key by the registry entry, not just the interface, to detect reconnects."""
    handles = {}
    for interface in device.get("IORegistryEntryChildren", []):
        number = interface.get("bInterfaceNumber")
        if not isinstance(number, int):
            continue
        for client in interface.get("IORegistryEntryChildren", []):
            if (client.get("IOObjectClass") == "AppleUSBHostInterfaceUserClient"
                    and client.get("IORegistryEntryName") == "winedevice.exe"):
                key = (number, client["IORegistryEntryID"])
                count = client.get("UsbUserClientBufferStatistics", {}).get("IOMemoryDescriptor")
                handles[key] = count if isinstance(count, int) else None
    return handles


def usb_snapshot():
    try:
        data = subprocess.check_output(
            ["/usr/sbin/ioreg", "-a", "-r", "-n", "Bambu Lab S1", "-l", "-w0"],
            stderr=subprocess.DEVNULL, timeout=3)
        return {dev["IORegistryEntryID"]: wine_handles(dev)
                for dev in plistlib.loads(data)
                if (dev.get("idVendor"), dev.get("idProduct")) in S1_IDS}
    except (OSError, subprocess.SubprocessError, plistlib.InvalidFileException, KeyError):
        return None


class USB:
    def __init__(self):
        self.previous = {}
        self.last_change = {}

    def report(self, devices, now, timeout):
        if devices is None:
            return "usb=unavailable"
        reports = []
        for device, handles in devices.items():
            old = self.previous.get(device, {})
            details = []
            moved = False
            for key, count in sorted(handles.items()):
                before = old.get(key)
                delta = "?"
                if count is not None and before is not None and count >= before:
                    delta = f"+{count - before}"
                    moved |= count > before
                details.append(f"if{key[0]}={count if count is not None else '?'}({delta})")
            if moved or handles.keys() != old.keys() or device not in self.previous:
                self.last_change[device] = now
            if not handles:
                state = "no-wine-handles"
            elif all(n is None for n in handles.values()):
                state = "no-counters"
            elif moved:
                state = "active"
            elif now - self.last_change[device] >= timeout:
                state = "stalled"
            else:
                state = "waiting"
            reports.append(f"usb={state} " + " ".join(details))
        self.previous = devices
        self.last_change = {k: self.last_change[k] for k in devices}
        return " ".join(reports).strip() or "usb=disconnected"


class WineLog:
    """Consume completed lines once. The launcher truncates wine.log on restart."""
    def __init__(self):
        self.identity = None
        self.offset = 0
        self.tail_hash = None
        self.rpc = self.watchdog = None
        self.ui = "unknown"
        self.scan = None

    def fingerprint(self, stream):
        # Truncate-and-regrow can leave both the inode and the size unchanged.
        length = min(self.offset, 128)
        stream.seek(self.offset - length)
        return hash(stream.read(length))

    def consume(self, line):
        scan = b"JsonRpc push: " in line and b'"method":"SetScanStatus"' in line
        if not scan and b"JsonRpc receive:" not in line and b"UiWatchDog" not in line:
            return
        stamp = TIMESTAMP.match(line)
        if not stamp:
            return
        try:
            when = datetime.fromisoformat(stamp[1].decode("ascii"))
        except ValueError:
            return
        if scan:
            try:
                payload = json.loads(line.split(b"JsonRpc push: ", 1)[1])
            except (ValueError, RecursionError):
                return
            if not isinstance(payload, dict) or not isinstance(payload.get("params"), dict):
                return
            # Only report numeric counters. Omit names, serials and project metadata.
            params = payload["params"]
            values = []
            for field, key in (("framerate", "fps"), ("frame_total", "frames"),
                               ("pointCloudCount", "points"), ("markerPointCount", "markers"),
                               ("distance", "mm")):
                value = params.get(field)
                if type(value) in (int, float):
                    values.append(f"{key}={value}")
            if values:
                self.scan = when, " ".join(values)
        elif b"JsonRpc receive:" in line:
            self.rpc = when
        elif (event := WATCHDOG.search(line)):
            self.ui = "freeze-warning" if event[1].lower() == b"unresponsive" else "recovered"
            self.watchdog = when

    def report(self, path, now, timeout):
        try:
            with path.open("rb") as stream:
                stat = os.fstat(stream.fileno())
                identity = (stat.st_dev, stat.st_ino)
                if (identity != self.identity or stat.st_size < self.offset
                        or self.fingerprint(stream) != self.tail_hash):
                    self.__init__()
                    self.identity = identity
                stream.seek(self.offset)
                for line in stream:
                    if not line.endswith(b"\n"):
                        break
                    self.consume(line)
                    self.offset += len(line)
                self.tail_hash = self.fingerprint(stream)
        except OSError:
            return "rpc=unavailable ui=unknown"
        report = "rpc=unseen"
        if self.rpc:
            age = (now - self.rpc).total_seconds()
            state = "active" if 0 <= age < timeout else "stale" if age >= timeout else "clock-skew"
            report = f"rpc={state} last={self.rpc.isoformat(timespec='milliseconds')} age={age:.1f}s"
        report += f" ui={self.ui}"
        if self.watchdog:
            report += f" watchdog={self.watchdog.isoformat(timespec='milliseconds')}"
        if self.scan and 0 <= (now - self.scan[0]).total_seconds() < timeout:
            report += " " + self.scan[1]
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=float, help="seconds to monitor (0 for one snapshot)")
    parser.add_argument("--interval", type=float, default=1, help="seconds between samples (default 1)")
    parser.add_argument("--timeout", type=float, default=10, help="seconds without progress (default 10)")
    args = parser.parse_args()
    if not all(math.isfinite(x) and x > 0 for x in (args.interval, args.timeout)):
        parser.error("interval and timeout must be positive finite numbers")
    if args.duration is not None and not (0 <= args.duration < math.inf):
        parser.error("duration must be a nonnegative finite number")
    usb, log = USB(), WineLog()
    end = time.monotonic() + (args.duration if args.duration is not None else math.inf)
    while True:
        devices = usb_snapshot()
        now = datetime.now()
        print(now.astimezone().isoformat(timespec="seconds"),
              usb.report(devices, time.monotonic(), args.timeout),
              log.report(LOG, now, args.timeout), flush=True)
        remaining = end - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(remaining, args.interval))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
