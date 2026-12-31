"""EA RefPack ("EAR\\0") compression, the format World Builder saves maps in."""
import struct

MAGIC = b"EAR\0"


def decompress(data: bytes) -> bytes:
    """Return raw chunk data; input without the EAR header is returned as is."""
    if data[:4] != MAGIC:
        return data
    size = struct.unpack_from("<I", data, 4)[0]
    s = 8
    kind = data[s] << 8 | data[s + 1]
    s += 2
    w = 4 if kind & 0x8000 else 3
    if kind & 0x100:
        s += w
    if int.from_bytes(data[s:s + w], "big") != size:
        raise ValueError("refpack: size mismatch")
    s += w
    out = bytearray()
    while True:
        a = data[s]
        if a < 0x80:
            run, off, n = a & 3, ((a & 0x60) << 3) + data[s + 1] + 1, ((a & 0x1C) >> 2) + 3
            s += 2
        elif a < 0xC0:
            b = data[s + 1]
            run, off, n = b >> 6, ((b & 0x3F) << 8) + data[s + 2] + 1, (a & 0x3F) + 4
            s += 3
        elif a < 0xE0:
            run = a & 3
            off = ((a & 0x10) << 12) + (data[s + 1] << 8) + data[s + 2] + 1
            n = ((a & 0x0C) << 6) + data[s + 3] + 5
            s += 4
        elif a < 0xFC:
            run = ((a & 0x1F) << 2) + 4
            out += data[s + 1:s + 1 + run]
            s += 1 + run
            continue
        else:
            run = a & 3
            out += data[s + 1:s + 1 + run]
            break
        out += data[s:s + run]
        s += run
        p = len(out) - off
        if p < 0:
            raise ValueError("refpack: bad back-reference")
        if off >= n:
            out += out[p:p + n]
        else:
            out += (bytes(out[p:]) * (n // off + 1))[:n]
    if len(out) != size:
        raise ValueError(f"refpack: got {len(out)} bytes, expected {size}")
    return bytes(out)


def compress(data: bytes) -> bytes:
    """Greedy single-candidate LZ77. Not as tight as EA's, but fast and valid."""
    n = len(data)
    if n >= 1 << 24:
        raise ValueError("refpack: input over 16 MB")
    out = bytearray(MAGIC + struct.pack("<I", n) + b"\x10\xfb" + n.to_bytes(3, "big"))
    last: dict[bytes, int] = {}
    i = lit = 0

    def literals(end):
        """Emit whole 4-byte literal blocks, leaving 0-3 for the next command."""
        nonlocal lit
        while end - lit >= 4:
            k = min(112, (end - lit) & ~3)
            out.append(0xE0 + (k >> 2) - 1)
            out.extend(data[lit:lit + k])
            lit += k

    while i < n - 3:
        key = data[i:i + 4]
        p = last.get(key, -1)
        last[key] = i
        off = i - p
        if p < 0 or off > 131072:
            i += 1
            continue
        m = 4
        top = min(1028, n - i)
        while m + 32 <= top and data[p + m:p + m + 32] == data[i + m:i + m + 32]:
            m += 32
        while m < top and data[p + m] == data[i + m]:
            m += 1
        if off > 16384 and m < 5:
            i += 1
            continue
        literals(i)
        run, o = i - lit, off - 1
        if off <= 1024 and m <= 10:
            out += bytes(((o >> 8) << 5 | (m - 3) << 2 | run, o & 255))
        elif off <= 16384 and m <= 67:
            out += bytes((0x80 | m - 4, run << 6 | o >> 8, o & 255))
        else:
            out += bytes((0xC0 | (o >> 16) << 4 | (m - 5 >> 8) << 2 | run,
                          o >> 8 & 255, o & 255, m - 5 & 255))
        out += data[lit:i]
        for k in range(i + 1, min(i + m, n - 3), 1 if m < 64 else 7):
            last[data[k:k + 4]] = k
        i += m
        lit = i
    literals(n)
    out.append(0xFC + n - lit)
    out += data[lit:n]
    return bytes(out)
