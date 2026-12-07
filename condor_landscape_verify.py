# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify a Condor 3 landscape's tiles exactly as the in-flight anti-tamper check does.

A tile that fails here is one that holds the stick full forward in flight. Checks:

* heightmaps: HeightMaps/22.5m/hXXXYYY.tr3f, else HeightMaps/hXXXYYY.tr3, keyed byte-sum hash
  vs <name>.tha, accepted within +/-1;
* forest maps: ForestMaps/XXXYYY.for, same hash vs <name>.fha;
* autogen: MD5 of Autogen/oXXXYYY.c3d vs <name>.oha, exact.

Usage (Windows or Linux)::

    python condor_landscape_verify.py "C:/Condor3/Landscapes/AA3" [--only tha] [--around 127 26]

A timestamped log (every failure, which file each heightmap came from, per-type timings) is
written to condor_landscape_verify.log in the current directory.
"""

import argparse
import hashlib
import logging
import struct
from fractions import Fraction
from pathlib import Path
from time import monotonic

KEY_OFFSET = 0x14A68F2
LCG_MUL = 0x41C64E6D
TILE_POINTS = 64  # terrain points per tile side
LOG_FILE = Path("condor_landscape_verify.log")
log = logging.getLogger("verify")


def keyed_hash(data: bytes, key: int) -> int:
    """Return the keyed tile hash: round(sum(byte+1) * lcg fraction), low dword."""
    total = (sum(data) + len(data)) & 0xFFFFFFFF
    seed = (key + KEY_OFFSET) & 0xFFFFFFFF
    nxt = (seed * LCG_MUL + 1) & 0xFFFFFFFF
    fraction = struct.unpack("<f", struct.pack("<f", nxt / 2**32))[0]  # Single, as the game
    return round(Fraction(total) * Fraction(fraction)) & 0xFFFFFFFF  # round() is half-even


def read_table(path: Path) -> dict[tuple[int, int], str]:
    """Parse a .tha/.fha/.oha table: one ``XXXYYY value`` line per tile."""
    table: dict[tuple[int, int], str] = {}
    for line in path.read_text(errors="replace").split("\n"):
        parts = line.split()
        if len(parts) == len(("tile", "value")) and len(parts[0]) == len("XXXYYY"):
            table[int(parts[0][:3]), int(parts[0][3:])] = parts[1]
    return table


def first_existing(*paths: Path) -> Path | None:
    """Return the first path that exists, as the loader's fallback chain does."""
    return next((p for p in paths if p.is_file()), None)


def tile_rows(root: Path) -> int:
    """Return the landscape's tile rows: <name>.trn height in points / 64 (100 on AA3)."""
    with (root / f"{root.name}.trn").open("rb") as trn:
        _width, height = struct.unpack("<ii", trn.read(8))
    return height // TILE_POINTS


def check_keyed(file: Path | None, key: int, expected: str) -> str | None:
    """Return why a heightmap/forest tile fails, or None when it passes."""
    if file is None:
        return "missing"
    try:
        data = file.read_bytes()
    except OSError as error:
        return f"unreadable: {error}"
    d = (int(expected) - keyed_hash(data, key)) & 0xFFFFFFFF
    d = d - (1 << 32) if d & 0x80000000 else d
    return None if d == -(1 << 31) or abs(d) <= 1 else f"hash mismatch ({file.name})"


def check_md5(file: Path, expected: str) -> str | None:
    """Return why an autogen tile fails, or None when it passes."""
    if not file.is_file():
        return "missing"
    try:
        digest = hashlib.md5(file.read_bytes(), usedforsecurity=False).hexdigest()
    except OSError as error:
        return f"unreadable: {error}"
    return None if digest == expected.lower() else f"md5 mismatch ({file.name})"


def folder(root: Path, *names: str) -> Path:
    """Return the first existing spelling of a folder (case differs between landscapes).

    Windows ignores the case anyway; this matters on Linux.
    """
    return next((root / n for n in names if (root / n).is_dir()), root / names[0])


def check_tile(root: Path, kind: str, x: int, y: int, expected: str, rows: int) -> str | None:
    """Return why tile (x, y) of ``kind`` (.tha / .fha / .oha) fails, or None if it passes."""
    tile = f"{x:03d}{y:03d}"
    key = rows * x + y
    if kind == "oha":
        return check_md5(root / "Autogen" / f"o{tile}.c3d", expected)
    if kind == "fha":
        forests = folder(root, "ForestMaps", "Forestmaps")
        return check_keyed(first_existing(forests / f"{tile}.for"), key, expected)
    heights = folder(root, "HeightMaps", "Heightmaps")
    file = first_existing(heights / "22.5m" / f"h{tile}.tr3f", heights / f"h{tile}.tr3")
    if file is not None and file.suffix == ".tr3f":
        log.debug("tha %s uses %s (%d bytes)", tile, file, file.stat().st_size)
    return check_keyed(file, key, expected)


def main() -> None:
    """Check every tile (or a window of tiles), print and log the failures."""
    parser = argparse.ArgumentParser()
    parser.add_argument("landscape", type=Path)
    parser.add_argument("--only", choices=("tha", "fha", "oha"), action="append")
    parser.add_argument("--around", type=int, nargs=2, metavar=("X", "Y"))
    parser.add_argument("--radius", type=int, default=3)
    args = parser.parse_args()
    root: Path = args.landscape
    logging.basicConfig(
        filename=LOG_FILE,
        level=logging.DEBUG,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    log.info("start: %s only=%s around=%s radius=%d", root, args.only, args.around, args.radius)
    print(f"log: {LOG_FILE.resolve()}")
    rows = tile_rows(root)
    log.info("tile rows: %d", rows)
    checked = failures = 0
    for kind in args.only or ("tha", "fha", "oha"):
        table = root / f"{root.name}.{kind}"
        if not table.is_file():
            log.error("%s missing", table)
            print(f"{table} missing")
            continue
        tiles = sorted(read_table(table).items())
        log.info("%s: %d tiles listed in %s", kind, len(tiles), table)
        started, bad = monotonic(), 0
        for i, ((x, y), value) in enumerate(tiles, 1):
            if i % 500 == 0 or i == len(tiles):
                print(f"\r{kind}: {i}/{len(tiles)}", end="", flush=True)
            if args.around and max(abs(x - args.around[0]), abs(y - args.around[1])) > args.radius:
                continue
            checked += 1
            if (why := check_tile(root, kind, x, y, value, rows)) is not None:
                bad += 1
                log.warning("%s %03d%03d: %s (expected %s)", kind, x, y, why, value)
                print(f"\r{kind} {x:03d}{y:03d}: {why}")
        failures += bad
        log.info("%s done: %d failing, %.0f s", kind, bad, monotonic() - started)
        print(f"  ({bad} failing)")
    log.info("end: %d tiles checked, %d failing", checked, failures)
    print(f"{checked} tiles checked, {failures} failing")


if __name__ == "__main__":
    main()
