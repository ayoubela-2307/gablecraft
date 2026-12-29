"""PNG reader/writer using only the standard library (zlib)."""
import os
import struct
import zlib
from itertools import accumulate
from typing import Tuple

SIGNATURE = b"\x89PNG\r\n\x1a\n"
_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _unfilter(raw: bytes, height: int, stride: int, bpp: int) -> bytearray:
    """The rows without their filters, one channel at a time: a screenshot is ten million values, so every step counts."""
    out = bytearray(height * stride)
    prev = bytes(stride)
    low, high = int.from_bytes(b"\x7f" * stride, "little"), int.from_bytes(b"\x80" * stride, "little")
    for y in range(height):
        pos = y * (stride + 1)
        ftype, line = raw[pos], raw[pos + 1:pos + 1 + stride]
        if ftype == 1:
            row = bytearray(stride)
            for k in range(min(bpp, stride)):
                row[k::bpp] = bytes([v & 255 for v in accumulate(line[k::bpp])])
            line = row
        elif ftype == 2:                                  # the whole row in one addition, no carry from a byte to the next
            m, n = int.from_bytes(line, "little"), int.from_bytes(prev, "little")
            line = (((m & low) + (n & low)) ^ ((m ^ n) & high)).to_bytes(stride, "little")
        elif ftype == 3:
            row = bytearray(stride)
            for k in range(min(bpp, stride)):
                left, got = 0, []
                add = got.append
                for v, up in zip(line[k::bpp], prev[k::bpp]):
                    left = v + (left + up >> 1) & 255
                    add(left)
                row[k::bpp] = bytes(got)
            line = row
        elif ftype == 4:
            row = bytearray(stride)
            for k in range(min(bpp, stride)):
                left, corner, got = 0, 0, []
                add = got.append
                for v, up in zip(line[k::bpp], prev[k::bpp]):
                    pa, pb = up - corner, left - corner
                    pc = pa + pb
                    if pa < 0:
                        pa = -pa
                    if pb < 0:
                        pb = -pb
                    if pc < 0:
                        pc = -pc
                    if pa > pb or pa > pc:
                        left = up if pb <= pc else corner
                    left = v + left & 255
                    corner = up
                    add(left)
                row[k::bpp] = bytes(got)
            line = row
        elif ftype != 0:
            raise ValueError(f"bad PNG filter type {ftype}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return out


def read_png(data: bytes) -> Tuple[int, int, bytearray]:
    """Decode a PNG into (width, height, RGBA bytes, row-major)."""
    if not data.startswith(SIGNATURE):
        raise ValueError("not a PNG file")
    pos = len(SIGNATURE)
    idat = bytearray()
    palette = b""
    trns = b""
    header = None
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
            if header[6] != 0:
                raise ValueError("unsupported PNG: interlaced")
        elif kind == b"PLTE":
            palette = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
    if header is None:
        raise ValueError("PNG without IHDR")
    width, height, depth, ctype, _, _, _ = header
    if ctype not in _CHANNELS:
        raise ValueError(f"unsupported PNG colour type {ctype}")
    if depth != 8 and not (ctype in (0, 3) and depth in (1, 2, 4)):
        raise ValueError(f"unsupported PNG bit depth {depth} for colour type {ctype}")
    # One grey level or colour may stand for "transparent".
    hole = struct.unpack(f">{len(trns) // 2}H", trns) if trns and ctype in (0, 2) else None
    channels = _CHANNELS[ctype]
    bits_pp = depth * channels
    stride = (width * bits_pp + 7) // 8
    bpp = max(1, bits_pp // 8)
    pix = _unfilter(zlib.decompress(bytes(idat)), height, stride, bpp)

    if ctype == 6:
        return width, height, pix
    if ctype == 2 and hole is None:
        out = bytearray(b"\xff") * (width * height * 4)
        for k in range(3):
            out[k::4] = pix[k::3]
        return width, height, out
    out = bytearray(width * height * 4)
    o = 0
    for y in range(height):
        row = pix[y * stride:(y + 1) * stride]
        if depth < 8:
            per_byte = 8 // depth
            mask = (1 << depth) - 1
            values = [(row[x // per_byte] >> (8 - depth * (x % per_byte + 1))) & mask
                      for x in range(width)]
        for x in range(width):
            if ctype == 3:
                i = values[x] if depth < 8 else row[x]
                r, g, b = palette[i * 3:i * 3 + 3]
                a = trns[i] if i < len(trns) else 255
            elif ctype == 0:
                v = values[x] if depth < 8 else row[x]
                a = 0 if hole == (v,) else 255
                r = g = b = v * 255 // ((1 << depth) - 1)
            elif ctype == 4:
                r = g = b = row[x * 2]
                a = row[x * 2 + 1]
            else:
                r, g, b = row[x * 3:x * 3 + 3]
                a = 0 if hole == (r, g, b) else 255
            out[o:o + 4] = bytes((r, g, b, a))
            o += 4
    return width, height, out


def write_png(path: str, width: int, height: int, rgba) -> None:
    """Write 8-bit RGBA pixels (row-major) as a PNG file."""
    stride = width * 4
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as f:
        f.write(SIGNATURE)
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 6)))
        f.write(chunk(b"IEND", b""))
