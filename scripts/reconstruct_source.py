#!/usr/bin/env python3
"""Rebuild the FocusForge Android source archive from the ordered Git text parts."""
from __future__ import annotations

import base64
import binascii
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / "source"
ARCHIVE = ROOT / "FocusForgeAndroid.tar.gz"

def main() -> None:
    parts = sorted(PARTS.glob("FocusForgeAndroid.tar.gz.b64.part*"))
    if not parts:
        raise SystemExit("No source bundle parts found under source/.")

    encoded = "".join(p.read_text(encoding="ascii").strip() for p in parts)
    try:
        payload = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SystemExit(f"Source parts are incomplete or corrupted: {exc}") from exc

    ARCHIVE.write_bytes(payload)
    with tarfile.open(ARCHIVE, mode="r:gz") as archive:
        for member in archive.getmembers():
            target = (ROOT / member.name).resolve()
            if target != ROOT and ROOT not in target.parents:
                raise SystemExit(f"Unsafe archive path rejected: {member.name}")
        archive.extractall(ROOT)

    print(f"Reconstructed {ARCHIVE.name} ({len(payload):,} bytes).")
    print("Project extracted to FocusForgeAndroid/.")

if __name__ == "__main__":
    main()
