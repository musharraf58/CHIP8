"""Turn a hex listing (ADDRESS: OPCODE ; comment) into a .ch8 file.

    python tests/build_hex.py tests/extra_8XYD.hex.txt tests/extra_8XYD.ch8
"""

import sys


def build(text):
    out = bytearray()
    for line_no, line in enumerate(text.splitlines(), 1):
        line = line.split(";")[0].strip()      # drop comments
        if not line:
            continue
        addr_text, op_text = line.split(":")
        addr = int(addr_text, 16)
        expected = 0x200 + len(out)
        if addr != expected:
            raise SystemExit(f"line {line_no}: address {addr:03X}, expected {expected:03X}")
        op = int(op_text.strip(), 16)
        out += bytes([op >> 8, op & 0xFF])     # high byte first
    return bytes(out)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    with open(src) as f:
        rom = build(f.read())
    with open(dst, "wb") as f:
        f.write(rom)
    print(f"wrote {len(rom)} bytes to {dst}")
