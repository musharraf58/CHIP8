"""Run a ROM without a window and print the screen as text.

Good for week 1 (before the window exists) and for automatic testing.

Examples:
    python run_headless.py roms/tests/2-ibm-logo.ch8
    python run_headless.py roms/tests/3-corax+.ch8 --frames 120
    python run_headless.py roms/tests/5-quirks.ch8 --poke 0x1FF=1 --frames 600
    python run_headless.py tests/extra_8XYD.ch8 --png results/extra_8XYD.png
    python run_headless.py roms/tests/2-ibm-logo.ch8 --frames 2 --trace
    python run_headless.py roms/tests/6-keypad.ch8 --poke 0x1FF=3 --press 5@60:10
"""

import argparse

from chip8 import Chip8


def parse_press(text):
    """'KEY@FRAME:LENGTH' -> (key, first frame, last frame). KEY is a hex digit."""
    key, rest = text.split("@")
    start, length = rest.split(":")
    return int(key, 16), int(start), int(start) + int(length)


def save_png(cpu, path, scale=10):
    import os
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    import pygame
    import variant
    surf = pygame.Surface((64 * scale, 32 * scale))
    surf.fill(variant.BG_COLOUR)
    for y in range(32):
        for x in range(64):
            if cpu.display[y * 64 + x]:
                surf.fill(variant.FG_COLOUR, (x * scale, y * scale, scale, scale))
    pygame.image.save(surf, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--frames", type=int, default=60, help="frames to run (60 = 1 second)")
    ap.add_argument("--ipf", type=int, default=11, help="instructions per frame")
    ap.add_argument("--poke", action="append", default=[],
                    help="ADDR=VALUE written into memory after loading, e.g. 0x1FF=1")
    ap.add_argument("--press", action="append", default=[],
                    help="hold a key: KEY@FRAME:LENGTH, e.g. 5@60:10")
    ap.add_argument("--trace", action="store_true", help="print every instruction")
    ap.add_argument("--png", help="also save the screen as a PNG")
    args = ap.parse_args()

    cpu = Chip8(seed=1)
    cpu.load_rom_file(args.rom)
    for p in args.poke:
        addr, value = p.split("=")
        cpu.memory[int(addr, 0)] = int(value, 0)
    cpu.trace = args.trace
    presses = [parse_press(p) for p in args.press]

    for frame in range(args.frames):
        for k in range(16):
            cpu.keys[k] = any(key == k and a <= frame < b for key, a, b in presses)
        cpu.run_frame(args.ipf)

    print(cpu.screen_as_text())
    if args.png:
        save_png(cpu, args.png)
        print("saved", args.png)


if __name__ == "__main__":
    main()
