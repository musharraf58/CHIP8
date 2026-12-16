"""Unit tests for the CPU.  Run with:   python -m unittest discover tests -v"""

import hashlib
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from chip8 import Chip8                    # noqa: E402
from chip8.font import FONT_ADDR           # noqa: E402


def run(*opcodes, setup=None):
    """Load the given opcodes at 0x200, run them one by one, return the CPU."""
    cpu = Chip8(seed=0)
    rom = b"".join(bytes([op >> 8, op & 0xFF]) for op in opcodes)
    cpu.load_rom(rom)
    if setup:
        setup(cpu)
    for _ in opcodes:
        cpu.step()
    return cpu


class TestBasics(unittest.TestCase):
    def test_font_and_rom_load(self):
        cpu = Chip8()
        cpu.load_rom(b"\x12\x34")
        self.assertEqual(cpu.memory[FONT_ADDR], 0xF0)     # first row of "0"
        self.assertEqual(cpu.memory[0x200:0x202], b"\x12\x34")
        self.assertEqual(cpu.pc, 0x200)

    def test_fetch_moves_pc_by_2(self):
        cpu = run(0x6001)
        self.assertEqual(cpu.pc, 0x202)

    def test_add_wraps_without_flag(self):
        cpu = run(0x60FF, 0x6F05, 0x7002)            # V0 = 255 + 2
        self.assertEqual(cpu.V[0], 1)
        self.assertEqual(cpu.V[0xF], 5)              # 7XNN does not touch VF

    def test_call_and_return(self):
        cpu = Chip8()
        cpu.load_rom(bytes([0x22, 0x04, 0x00, 0x00, 0x00, 0xEE]))
        cpu.step()                                    # call 0x204
        self.assertEqual((cpu.pc, cpu.stack), (0x204, [0x202]))
        cpu.step()                                    # return
        self.assertEqual((cpu.pc, cpu.stack), (0x202, []))

    def test_skip(self):
        cpu = run(0x6005, 0x3005)
        self.assertEqual(cpu.pc, 0x206)
        cpu = run(0x6005, 0x3006)
        self.assertEqual(cpu.pc, 0x204)

    def test_bnnn_uses_v0(self):
        cpu = run(0x6010, 0x6120, 0xB300)
        self.assertEqual(cpu.pc, 0x310)               # 0x300 + V0, not V1/V3


class TestArithmetic(unittest.TestCase):
    def test_logic_resets_vf(self):
        for op in (0x8011, 0x8012, 0x8013):
            cpu = run(0x600F, 0x61F0, 0x6F07, op)
            self.assertEqual(cpu.V[0xF], 0, hex(op))

    def test_add_carry(self):
        cpu = run(0x60F0, 0x6120, 0x8014)
        self.assertEqual((cpu.V[0], cpu.V[0xF]), (0x10, 1))

    def test_sub_borrow(self):
        cpu = run(0x6005, 0x6107, 0x8015)
        self.assertEqual((cpu.V[0], cpu.V[0xF]), (0xFE, 0))   # borrow -> VF = 0
        cpu = run(0x6007, 0x6105, 0x8015)
        self.assertEqual((cpu.V[0], cpu.V[0xF]), (2, 1))

    def test_shift_uses_vy(self):
        cpu = run(0x6000, 0x6181, 0x8016)             # V0 = V1 >> 1
        self.assertEqual((cpu.V[0], cpu.V[0xF]), (0x40, 1))
        cpu = run(0x6000, 0x6181, 0x801E)             # V0 = V1 << 1
        self.assertEqual((cpu.V[0], cpu.V[0xF]), (0x02, 1))

    def test_flag_written_last(self):
        cpu = run(0x6FF0, 0x6120, 0x8F14)             # VF = VF + V1 -> VF is the carry
        self.assertEqual(cpu.V[0xF], 1)


class TestExtraInstruction8XYD(unittest.TestCase):
    """Team F: 8XYD  VX = |VX - VY|"""

    def test_vx_bigger(self):
        cpu = run(0x60C8, 0x6114, 0x801D)
        self.assertEqual(cpu.V[0], 180)

    def test_vy_bigger_is_still_positive(self):
        cpu = run(0x6014, 0x61C8, 0x801D)
        self.assertEqual(cpu.V[0], 180)

    def test_equal(self):
        cpu = run(0x6507, 0x6607, 0x856D)
        self.assertEqual(cpu.V[5], 0)

    def test_extremes_and_vf_unchanged(self):
        cpu = run(0x6000, 0x61FF, 0x6F42, 0x801D)
        self.assertEqual(cpu.V[0], 255)
        self.assertEqual(cpu.V[0xF], 0x42)            # VF not touched

    def test_all_values(self):
        cpu = Chip8()
        for a in range(256):
            for b in range(0, 256, 7):
                cpu.V[2], cpu.V[3] = a, b
                cpu.execute(0x823D)
                self.assertEqual(cpu.V[2], abs(a - b))


class TestMemoryAndTimers(unittest.TestCase):
    def test_bcd(self):
        cpu = run(0x60FE, 0xA300, 0xF033)
        self.assertEqual(list(cpu.memory[0x300:0x303]), [2, 5, 4])

    def test_store_load_increment_i(self):
        cpu = run(0x6001, 0x6102, 0x6203, 0xA300, 0xF255)
        self.assertEqual(list(cpu.memory[0x300:0x303]), [1, 2, 3])
        self.assertEqual(cpu.I, 0x303)

    def test_font_address(self):
        cpu = run(0x600A, 0xF029)
        self.assertEqual(cpu.I, FONT_ADDR + 10 * 5)

    def test_timers_tick_once_per_frame(self):
        cpu = Chip8()
        cpu.load_rom(bytes([0x60, 0x0A, 0xF0, 0x15, 0x12, 0x04]))   # DT = 10, loop
        cpu.run_frame(11)
        self.assertEqual(cpu.delay_timer, 9)          # not 10 - 11

    def test_fx0a_waits_for_release(self):
        cpu = Chip8()
        cpu.load_rom(bytes([0xF3, 0x0A, 0x12, 0x02]))
        cpu.run_frame(5)
        self.assertEqual(cpu.waiting_reg, 3)
        cpu.keys[7] = True
        cpu.run_frame(5)
        self.assertEqual(cpu.waiting_reg, 3)          # still held: keep waiting
        cpu.keys[7] = False
        cpu.run_frame(5)
        self.assertIsNone(cpu.waiting_reg)
        self.assertEqual(cpu.V[3], 7)


class TestDisplay(unittest.TestCase):
    def test_draw_xor_and_collision(self):
        # draw the "0" font sprite twice at the same place
        cpu = run(0x6000, 0xF029, 0xD005, 0xD005)
        self.assertEqual(sum(cpu.display), 0)         # XOR twice = erased
        self.assertEqual(cpu.V[0xF], 1)               # collision

    def test_clipping(self):
        cpu = run(0x603E, 0x611E, 0xA050, 0xD015)     # "0" at (62, 30)
        # only 2 columns x 2 rows fit on screen
        self.assertEqual(sum(cpu.display), 3)         # 11 / 1. pattern
        self.assertEqual(sum(cpu.display[0:64]), 0)   # nothing wrapped to the top

    def test_ibm_logo(self):
        cpu = Chip8()
        cpu.load_rom_file(os.path.join(ROOT, "roms", "tests", "2-ibm-logo.ch8"))
        for _ in range(30):
            cpu.run_frame(11)
        self.assertTrue(cpu.halted)
        self.assertGreater(sum(cpu.display), 200)

    def test_extra_instruction_rom(self):
        cpu = Chip8()
        cpu.load_rom_file(os.path.join(ROOT, "tests", "extra_8XYD.ch8"))
        for _ in range(30):
            cpu.run_frame(11)
        text = cpu.screen_as_text().splitlines()
        digit = lambda row, col: tuple(text[row + r][col:col + 4] for r in range(5))
        one, eight, zero = digit(4, 24), digit(4, 29), digit(4, 34)
        self.assertEqual(digit(13, 24), one)           # line 2 = "180" as well
        self.assertEqual(digit(13, 29), eight)
        self.assertEqual(digit(22, 24), zero)          # line 3 = "000"
        self.assertNotEqual(one, zero)


class TestSuiteScreens(unittest.TestCase):
    """The Timendus test ROMs draw a check mark for each passed check.
    These hashes were recorded after checking the screens by eye."""

    def screen_hash(self, rom, frames, poke=None):
        cpu = Chip8(seed=1)
        cpu.load_rom_file(os.path.join(ROOT, "roms", "tests", rom))
        if poke:
            cpu.memory[poke[0]] = poke[1]
        for _ in range(frames):
            cpu.run_frame(11)
        return hashlib.md5(bytes(cpu.display)).hexdigest()

    def test_corax_flags_quirks(self):
        import json
        with open(os.path.join(ROOT, "tests", "expected_screens.json")) as f:
            expected = json.load(f)
        self.assertEqual(self.screen_hash("3-corax+.ch8", 300), expected["corax"])
        self.assertEqual(self.screen_hash("4-flags.ch8", 300), expected["flags"])
        self.assertEqual(self.screen_hash("5-quirks.ch8", 900, (0x1FF, 1)), expected["quirks"])


if __name__ == "__main__":
    unittest.main()
