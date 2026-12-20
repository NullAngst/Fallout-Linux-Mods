"""What a Windows exe says about itself: its file version and whether it is 4GB aware.

Used to tell whether the Anniversary Patcher has run: the store's 1.7.0.4 exe
reports 1.7.0.4 and is not large address aware; the patched one reports
1.7.0.3 and is.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

LARGE_ADDRESS_AWARE = 0x20
FIXED_FILE_INFO_SIGNATURE = struct.pack("<I", 0xFEEF04BD)


@dataclass(frozen=True)
class ExeInfo:
    version: str | None
    large_address_aware: bool


def read(path: Path) -> ExeInfo | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if data[:2] != b"MZ" or len(data) < 0x40:
        return None
    (pe_at,) = struct.unpack_from("<I", data, 0x3C)
    if data[pe_at:pe_at + 4] != b"PE\x00\x00":
        return None
    (characteristics,) = struct.unpack_from("<H", data, pe_at + 4 + 18)
    version = None
    # VS_FIXEDFILEINFO: signature, struct version, then FileVersionMS and LS
    at = data.rfind(FIXED_FILE_INFO_SIGNATURE)
    if at >= 0 and at + 16 <= len(data):
        ms, ls = struct.unpack_from("<II", data, at + 8)
        version = f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    return ExeInfo(version, bool(characteristics & LARGE_ADDRESS_AWARE))
