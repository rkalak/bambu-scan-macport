#!/usr/bin/env python3
"""Extract a fused, colored Bambu Scan point cloud from a local .epj file.

    python3 extract_s1.py path/to/scan.epj "output.ply"

Use a completed backup. Input is opened read-only and the destination must
not exist. The optional point count comes from project.json, under
scan_projects > stages > pointcloud > point_count.

This independent reader supports the uncompressed, chunked layout observed
in Bambu Scan 01.00.00.50 S1 infrared projects. It retains the original
coordinate system, normals and colors. It does not align scans or make a mesh.
Only the Python 3 standard library is needed.
"""

import argparse
import math
import os
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile


def check(ok, message):
    if not ok:
        raise ValueError(message)


class EPJ:
    """Read the legacy HDF5 structures used by these SCAN containers."""
    def __init__(self, source):
        self.source = source
        self.size = os.fstat(source.fileno()).st_size
        check(self.read(0, 16) == b"\x89SCAN\n\x1a\n\0\0\0\0\0\x08\x08\0",
              "Unsupported EPJ header")
        check(self.unpack(24, "Q")[0] == 0 and self.unpack(40, "Q")[0] == self.size,
              "Incomplete or unsupported container")
        self.root = self.unpack(80, "QQ")

    def read(self, offset, length):
        check(0 <= length <= 65536 and 0 <= offset <= self.size - length,
              "Out-of-range data block")
        self.source.seek(offset)
        data = self.source.read(length)
        check(len(data) == length, "Incomplete read")
        return data

    def unpack(self, offset, fmt):
        return struct.unpack("<" + fmt, self.read(offset, struct.calcsize("<" + fmt)))

    def entries(self, group):
        tree, heap = group
        check(self.read(heap, 4) == b"HEAP", "Unsupported group name table")
        size, base = self.unpack(heap + 8, "Q8xQ")
        magic, kind, level, count = self.unpack(tree, "4sBBH")
        check((magic, kind, level) == (b"TREE", 0, 0) and count <= 32,
              "Unsupported group index")
        for index in range(count):
            node, = self.unpack(tree + 32 + 16 * index, "Q")
            magic, version, links = self.unpack(node, "4sHH")
            check(magic == b"SNOD" and version == 1 and links <= 8,
                  "Unsupported symbol table")
            for i in range(links):
                key, obj, kind, child, names = self.unpack(node + 8 + 40*i, "QQI4xQQ")
                name = self.read(base + key, min(size - key, 256)).split(b"\0", 1)[0]
                if kind == 1:
                    yield name, (child, names)
                elif kind == 0:
                    yield name, obj

    def datasets(self):
        origin = dict(self.entries(self.root))[b"OriginData"]
        scans = [group for name, group in self.entries(origin) if name.isdigit()]
        check(len(scans) == 1, "Expected one scan in this EPJ")
        data = dict(self.entries(scans[0]))[b"Data"]
        sets = dict(self.entries(dict(self.entries(data))[b"icndsd"]))
        cloud = dict(self.entries(sets[b"ipoc"]))
        colors = dict(self.entries(sets[b"ecloud"]))
        return [self.vector(obj) for obj in (cloud[b"pvs"], cloud[b"nvs"], colors[b"avc"])]

    def messages(self, start, length, depth=0):
        check(depth < 8 and length <= 65536, "Unsupported dataset metadata")
        end = start + length
        while start < end:
            kind, size, flags = self.unpack(start, "HHB")
            check(start + 8 + size <= end and not (flags & 2), "Invalid or shared metadata")
            if kind == 16:
                child, length = self.unpack(start + 8, "QQ")
                yield from self.messages(child, length, depth + 1)
            elif kind:
                yield kind, self.read(start + 8, size)
            start += size + 8

    def vector(self, obj):
        version, length = self.unpack(obj, "B7xI")
        check(version == 1, "Unsupported dataset header")
        header = dict(self.messages(obj + 16, length))
        check(header[1][:2] == b"\x01\x01" and header[3][:8] == b"\x11\x20\x1f\0\x04\0\0\0",
              "Expected a one-dimensional little-endian float32 array")
        count, = struct.unpack_from("<Q", header[1], 8)
        layout = header[8]
        check(11 not in header and layout[:3] == b"\x03\x02\x02",
              "Expected an uncompressed, chunked array")
        tree, width, size = struct.unpack_from("<QII", layout, 3)
        magic, kind, level, chunks = self.unpack(tree, "4sBBH")
        check((magic, kind, level) == (b"TREE", 1, 0) and size == 4 and width > 0
              and count > 0 and count % 3 == 0 and chunks == (count + width - 1) // width,
              "Unsupported or incomplete chunk index")
        blocks = []
        for i in range(chunks):
            length, mask, index, pad, offset = self.unpack(tree + 24 + i*32, "IIQQQ")
            check(length == width*size and index == i*width and mask == pad == 0
                  and offset + length <= self.size, "Invalid chunk range")
            blocks.append((offset, min(width, count - index)*size))
        return count // 3, self.triples(blocks)

    def triples(self, blocks):
        # HDF5 chunk boundaries can split a point. Exclude padding at the end.
        tail = b""
        for offset, length in blocks:
            while length:
                amount = min(49152, length)
                data = tail + self.read(offset, amount)
                limit = len(data) // 12 * 12
                yield from struct.iter_unpack("<fff", data[:limit])
                tail = data[limit:]
                offset += amount
                length -= amount
        check(not tail, "Truncated point")


HEADER = """ply
format binary_little_endian 1.0
element vertex {count}
property float x
property float y
property float z
property float nx
property float ny
property float nz
property uchar red
property uchar green
property uchar blue
end_header
"""
VERTEX = struct.Struct("<ffffffBBB")


def extract(source, destination, expected=None):
    check(destination.suffix.lower() == ".ply", "Choose a .ply destination")
    check(not destination.exists(), "Destination already exists")
    with source.open("rb") as epj:
        datasets = EPJ(epj).datasets()
        count = datasets[0][0]
        check(all(n == count for n, _ in datasets), "Array lengths disagree")
        check(expected is None or expected == count, "Point count differs from project metadata")
        header = HEADER.format(count=count).encode("ascii")
        with NamedTemporaryFile(dir=destination.parent) as output:
            output.write(header)
            for xyz, normal, rgb in zip(*(rows for _, rows in datasets)):
                check(all(map(math.isfinite, xyz)), "Invalid coordinates")
                nx, ny, nz = normal
                check(abs(nx*nx + ny*ny + nz*nz - 1) < 0.002, "Invalid unit normal")
                r, g, b = rgb
                check(0 <= r <= 1 and 0 <= g <= 1 and 0 <= b <= 1, "Invalid color")
                output.write(VERTEX.pack(*xyz, nx, ny, nz, round(255*r), round(255*g), round(255*b)))
            check(output.tell() == len(header) + count*VERTEX.size, "Incomplete output")
            output.flush()
            os.fsync(output.fileno())
            # Publish the finished file atomically, never replacing an existing one.
            os.link(output.name, destination)
    return count


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("source", type=Path)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--points", type=int, help="check against the project point count")
    args = cli.parse_args()
    try:
        n = extract(args.source, args.destination, args.points)
    except (OSError, ValueError, KeyError, TypeError, struct.error) as exc:
        cli.exit(1, f"Extraction failed: {exc}\n")
    print(f"Wrote {n:,} colored points and normals to {args.destination.name}")
