"""Minimal PNG encoder: RGB rows to PNG bytes with zlib and struct (standard library only).

This module only builds bytes. Rasterising a chart is not implemented; see references/renderer-matrix.md.
"""
import struct
import zlib


def _chunk(tag, data):
    body = tag + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def encode_rgb(width, height, rows):
    """rows: list of height byte strings, each width*3 bytes. Returns PNG bytes."""
    if width < 1 or height < 1 or width > 4096 or height > 4096:
        raise ValueError("size out of range")
    if len(rows) != height or any(len(r) != width * 3 for r in rows):
        raise ValueError("pixel data does not match size")
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b"")
