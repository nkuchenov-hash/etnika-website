#!/usr/bin/env python3
"""Materialize exact Drive originals transferred in bounded base64 chunks.
The chunks remain outside the public website; SHA-256 verifies the full source.
"""
import base64
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "source-assets/studio"
SPECS = {
    "mirror-beige.png": (8, "afc3ba0fb020cf84f36f256f3198c3bcbe9b3cfab9cfba4ef312c7c3284d4cfb"),
    "chairs-canon.jpg": (6, "06ee56efdbfedc0458cad6018aa2c171bdd0c338658ac45950e5853e6c4717d3"),
}

def materialize(target):
    directory = Path(target) / "assets/studio"
    directory.mkdir(parents=True, exist_ok=True)
    for name, (count, expected) in SPECS.items():
        encoded = "".join((SOURCES / f"{name}.{i:03d}.b64").read_text(encoding="ascii") for i in range(count))
        raw = base64.b64decode(encoded, validate=True)
        assert hashlib.sha256(raw).hexdigest() == expected, f"Source checksum mismatch: {name}"
        (directory / ("december-" + name)).write_bytes(raw)
        print("Verified exact source:", name, len(raw))

if __name__ == "__main__":
    materialize(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site")
