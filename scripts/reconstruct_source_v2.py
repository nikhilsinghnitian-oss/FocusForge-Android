#!/usr/bin/env python3
"""Rebuild and safely extract the FocusForge Android 0.2.0 source archive."""
from __future__ import annotations

import base64
import hashlib
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTS_DIR = ROOT / "source-v2"
ARCHIVE = ROOT / "FocusForgeAndroid-0.2.0.tar.xz"
EXPECTED_SHA256 = "18da73f6cfffb4963df9edb6caaf4552fda121d4178f9db09a19ea9f70f34d2d"
EXPECTED_PARTS = 26

def main() -> None:
    parts = sorted(PARTS_DIR.glob("FocusForgeAndroid-0.2.0.tar.xz.b64.part*"))
    if len(parts) != EXPECTED_PARTS:
        raise SystemExit(f"Expected {EXPECTED_PARTS} source parts, found {len(parts)}.")

    try:
        payload = base64.b64decode(
            "".join(part.read_text(encoding="ascii").strip() for part in parts),
            validate=True,
        )
    except (ValueError, base64.binascii.Error) as exc:
        raise SystemExit(f"Source parts are incomplete or corrupted: {exc}") from exc

    digest = hashlib.sha256(payload).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"Archive checksum mismatch: {digest}")

    ARCHIVE.write_bytes(payload)
    with tarfile.open(ARCHIVE, mode="r:xz") as archive:
        members = archive.getmembers()
        for member in members:
            if member.issym() or member.islnk() or member.isdev():
                raise SystemExit(f"Unsupported archive entry rejected: {member.name}")
            target = (ROOT / member.name).resolve()
            if target != ROOT and ROOT not in target.parents:
                raise SystemExit(f"Unsafe archive path rejected: {member.name}")
        archive.extractall(ROOT)

    print(f"Verified {ARCHIVE.name} ({len(payload):,} bytes, SHA-256 {digest}).")
    print("Project extracted to FocusForgeAndroid/.")

if __name__ == "__main__":
    main()
