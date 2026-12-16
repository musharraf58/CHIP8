"""The CHIP-8 CPU: machine state + fetch / decode / execute.

This file has no pygame in it, so it can run in tests and in the
week 3 analysis without opening a window.

Behaviour follows the table in the project sheet:
  * 8XY1/8XY2/8XY3 set VF = 0 afterwards
  * 8XY6/8XYE shift VY (not VX) and store the result in VX
  * BNNN jumps to NNN + V0
  * DXYN clips pixels that go past the screen edge
  * FX55/FX65 add X+1 to I afterwards (original COSMAC VIP behaviour,
    this is what the quirks test expects for CHIP-8)
  * DXYN waits for the next frame ("display wait"), like the original machine
"""

import random

from .font import FONT, FONT_ADDR, FONT_BYTES_PER_CHAR

MEMORY_SIZE = 4096       # 4 KB
PROGRAM_START = 0x200    # games are loaded here
SCREEN_W = 64
SCREEN_H = 32
STACK_SIZE = 16


class Chip8Error(Exception):
    """Raised for things a real CHIP-8 can't do (unknown opcode, stack overflow...)."""


class Chip8:
    def __init__(self, seed=None, display_wait=True):
        # seed: makes CXNN (random) repeatable, useful for tests and analysis
        self.rng = random.Random(seed)
        self.display_wait = display_wait

        # Hooks used by the week 3 analysis (None = switched off, costs nothing)
        self.on_execute = None   # function(opcode, taken) called after every instruction
        self.mem_log = None      # list; if set, every memory address we touch is appended

        self.trace = False       # print PC, opcode and registers for every instruction
        self.rom = b""
        self.reset()

    # ------------------------------------------------------------------
    # Machine state
    # ------------------------------------------------------------------
    def reset(self):
        """Put the machine in its power-on state (and reload the ROM if we have one)."""
        self.memory = bytearray(MEMORY_SIZE)
        self.memory[FONT_ADDR:FONT_ADDR + len(FONT)] = FONT

        self.V = [0] * 16                 # registers V0..VF, 8 bits each
        self.I = 0                        # index register, 16 bits
        self.pc = PROGRAM_START           # program counter
        self.stack = []                   # return addresses, max 16

        self.delay_timer = 0
        self.sound_timer = 0

        # 64 x 32 pixels, one byte per pixel (0 = off, 1 = on), row by row
        self.display = bytearray(SCREEN_W * SCREEN_H)
        self.keys = [False] * 16          # keypad state, True = held down

        # FX0A state: which register is waiting for a key, and which key went down
        self.waiting_reg = None
        self.waiting_key = None

        self.drew_this_frame = False      # used for "display wait"
        self.screen_changed = True        # tells the window it should redraw
        self.halted = False               # set when the program jumps to itself forever

        if self.rom:
            self.memory[PROGRAM_START:PROGRAM_START + len(self.rom)] = self.rom

    def load_rom(self, data):
        """Copy a game file into memory starting at 0x200."""
        data = bytes(data)
        if len(data) > MEMORY_SIZE - PROGRAM_START:
            raise Chip8Error(f"ROM is too big ({len(data)} bytes)")
        self.rom = data
        self.reset()

    def load_rom_file(self, path):
        with open(path, "rb") as f:
            self.load_rom(f.read())

    # ------------------------------------------------------------------
    # Small helpers for memory access (they also feed the memory trace)
    # ------------------------------------------------------------------
    def read(self, addr):
        addr &= 0xFFF                       # 4 KB address space wraps around
        if self.mem_log is not None:
            self.mem_log.append(addr)
        return self.memory[addr]

    def write(self, addr, value):
        addr &= 0xFFF
        if self.mem_log is not None:
            self.mem_log.append(addr)
        self.memory[addr] = value & 0xFF

    # ------------------------------------------------------------------
    # One frame = what happens in 1/60 of a second
    # ------------------------------------------------------------------
    def run_frame(self, instructions_per_frame=11):
        """Run up to N instructions, then tick both timers once.

        Timers are decreased once per frame (60 Hz), not once per instruction.
        Returns how many instructions were really executed.
        """
        self.drew_this_frame = False
        executed = 0
        for _ in range(instructions_per_frame):
            if self.waiting_reg is not None:      # FX0A: CPU is stopped until a key
                self._check_key_wait()
                if self.waiting_reg is not None:
                    break
            self.step()
            executed += 1
            # Display wait: after a sprite is drawn, stop until the next frame.
            if self.display_wait and self.drew_this_frame:
                break
        self.tick_timers()
        return executed

    def tick_timers(self):
        if self.delay_timer > 0:
            self.delay_timer -= 1
        if self.sound_timer > 0:
            self.sound_timer -= 1

    def beeping(self):
        """The machine beeps while the sound timer is above zero."""
        return self.sound_timer > 0

    # ------------------------------------------------------------------
    # FX0A support: wait until a key is pressed AND released
    # ------------------------------------------------------------------
    def _check_key_wait(self):
        if self.waiting_key is None:
            # step 1: wait for any key to go down
            for k in range(16):
                if self.keys[k]:
                    self.waiting_key = k
                    break
        elif not self.keys[self.waiting_key]:
            # step 2: that key was released -> store it and continue
            self.V[self.waiting_reg] = self.waiting_key
            self.waiting_reg = None
            self.waiting_key = None

    # ------------------------------------------------------------------
    # The CPU cycle: fetch, decode, execute
    # ------------------------------------------------------------------
    def step(self):
        """Execute exactly one instruction."""
        # FETCH: 2 bytes, high byte first; then move PC to the next instruction
        pc = self.pc
        opcode = (self.read(pc) << 8) | self.read(pc + 1)
        self.pc = (pc + 2) & 0xFFF

        if self.trace:
            self.print_trace(pc, opcode)

        taken = self.execute(opcode)

        # A jump to its own address is how CHIP-8 programs "stop"
        if (opcode & 0xF000) == 0x1000 and (opcode & 0x0FFF) == pc:
            self.halted = True

        if self.on_execute is not None:
            self.on_execute(opcode, taken)
        return opcode

    def execute(self, opcode):
        """DECODE + EXECUTE one opcode.

        Returns True if the instruction changed the normal flow
        (a jump/call/return, or a skip that really skipped).
        The week 3 pipeline estimate needs this.
        """
        # DECODE: cut the opcode into its fields with shifts and masks
        x = (opcode >> 8) & 0xF     # bits 11-8: register number
        y = (opcode >> 4) & 0xF     # bits 7-4:  register number
        n = opcode & 0xF            # lowest 4 bits
        nn = opcode & 0xFF          # lowest 8 bits
        nnn = opcode & 0xFFF        # lowest 12 bits
        V = self.V
        taken = False

        # EXECUTE: switch on the first 4 bits
        match opcode >> 12:
            case 0x0:
                if opcode == 0x00E0:                  # 00E0: clear the screen
                    self.display[:] = bytes(len(self.display))
                    self.screen_changed = True
                elif opcode == 0x00EE:                # 00EE: return from subroutine
                    if not self.stack:
                        raise Chip8Error(f"00EE with empty stack at {self.pc - 2:03X}")
                    self.pc = self.stack.pop()
                    taken = True
                else:                                 # 0NNN: ignore
                    pass

            case 0x1:                                 # 1NNN: jump to NNN
                self.pc = nnn
                taken = True

            case 0x2:                                 # 2NNN: call subroutine at NNN
                if len(self.stack) >= STACK_SIZE:
                    raise Chip8Error("stack overflow (more than 16 calls)")
                self.stack.append(self.pc)            # pc already points after the call
                self.pc = nnn
                taken = True

            case 0x3:                                 # 3XNN: skip if VX == NN
                if V[x] == nn:
                    self.skip()
                    taken = True

            case 0x4:                                 # 4XNN: skip if VX != NN
                if V[x] != nn:
                    self.skip()
                    taken = True

            case 0x5:                                 # 5XY0: skip if VX == VY
                if n != 0:
                    self.unknown(opcode)
                if V[x] == V[y]:
                    self.skip()
                    taken = True

            case 0x6:                                 # 6XNN: VX = NN
                V[x] = nn

            case 0x7:                                 # 7XNN: VX += NN (no carry flag)
                V[x] = (V[x] + nn) & 0xFF

            case 0x8:
                self.execute_8xy(opcode, x, y, n)

            case 0x9:                                 # 9XY0: skip if VX != VY
                if n != 0:
                    self.unknown(opcode)
                if V[x] != V[y]:
                    self.skip()
                    taken = True

            case 0xA:                                 # ANNN: I = NNN
                self.I = nnn

            case 0xB:                                 # BNNN: jump to NNN + V0
                self.pc = (nnn + V[0]) & 0xFFF
                taken = True

            case 0xC:                                 # CXNN: VX = random byte AND NN
                V[x] = self.rng.randrange(256) & nn

            case 0xD:                                 # DXYN: draw a sprite
                self.draw_sprite(V[x], V[y], n)

            case 0xE:
                key = V[x] & 0xF
                if nn == 0x9E:                        # EX9E: skip if key VX is pressed
                    if self.keys[key]:
                        self.skip()
                        taken = True
                elif nn == 0xA1:                      # EXA1: skip if key VX is NOT pressed
                    if not self.keys[key]:
                        self.skip()
                        taken = True
                else:
                    self.unknown(opcode)

            case 0xF:
                self.execute_fx(opcode, x, nn)

        return taken

    def execute_8xy(self, opcode, x, y, n):
        """All the 8XY? arithmetic and logic instructions.

        Registers are 8 bits, so every result is masked with & 0xFF.
        The flag VF is always written LAST, so if X is F the flag wins.
        """
        V = self.V
        vx, vy = V[x], V[y]
        match n:
            case 0x0:                     # 8XY0: VX = VY
                V[x] = vy
            case 0x1:                     # 8XY1: VX = VX OR VY, then VF = 0
                V[x] = vx | vy
                V[0xF] = 0
            case 0x2:                     # 8XY2: VX = VX AND VY, then VF = 0
                V[x] = vx & vy
                V[0xF] = 0
            case 0x3:                     # 8XY3: VX = VX XOR VY, then VF = 0
                V[x] = vx ^ vy
                V[0xF] = 0
            case 0x4:                     # 8XY4: VX = VX + VY, VF = carry
                total = vx + vy
                V[x] = total & 0xFF
                V[0xF] = 1 if total > 0xFF else 0
            case 0x5:                     # 8XY5: VX = VX - VY, VF = 1 if no borrow
                V[x] = (vx - vy) & 0xFF
                V[0xF] = 1 if vx >= vy else 0
            case 0x6:                     # 8XY6: VX = VY >> 1, VF = bit shifted out
                V[x] = vy >> 1
                V[0xF] = vy & 0x1
            case 0x7:                     # 8XY7: VX = VY - VX, VF = 1 if no borrow
                V[x] = (vy - vx) & 0xFF
                V[0xF] = 1 if vy >= vx else 0
            case 0xE:                     # 8XYE: VX = VY << 1, VF = bit shifted out
                V[x] = (vy << 1) & 0xFF
                V[0xF] = (vy >> 7) & 0x1
            case 0xD:
                # ---- Team F extra instruction ----
                # 8XYD: VX = difference between VX and VY, always positive
                #       VX = |VX - VY|.  VF is not changed.
                V[x] = vx - vy if vx >= vy else vy - vx
            case _:
                self.unknown(opcode)

    def execute_fx(self, opcode, x, nn):
        V = self.V
        match nn:
            case 0x07:                    # FX07: VX = delay timer
                V[x] = self.delay_timer
            case 0x0A:                    # FX0A: wait for a key press, store it in VX
                self.waiting_reg = x
                self.waiting_key = None
            case 0x15:                    # FX15: delay timer = VX
                self.delay_timer = V[x]
            case 0x18:                    # FX18: sound timer = VX
                self.sound_timer = V[x]
            case 0x1E:                    # FX1E: I = I + VX
                self.I = (self.I + V[x]) & 0xFFFF
            case 0x29:                    # FX29: I = address of font character VX
                self.I = FONT_ADDR + (V[x] & 0xF) * FONT_BYTES_PER_CHAR
            case 0x33:                    # FX33: decimal digits of VX at I, I+1, I+2
                value = V[x]
                self.write(self.I, value // 100)
                self.write(self.I + 1, (value // 10) % 10)
                self.write(self.I + 2, value % 10)
            case 0x55:                    # FX55: store V0..VX at I
                for i in range(x + 1):
                    self.write(self.I + i, V[i])
                self.I = (self.I + x + 1) & 0xFFFF
            case 0x65:                    # FX65: load V0..VX from I
                for i in range(x + 1):
                    V[i] = self.read(self.I + i)
                self.I = (self.I + x + 1) & 0xFFFF
            case _:
                self.unknown(opcode)

    def draw_sprite(self, vx, vy, rows):
        """DXYN: draw an 8-pixel-wide sprite, `rows` tall, from memory at I.

        The start position wraps (x % 64, y % 32), but pixels that go past the
        right or bottom edge are cut off. Pixels are XORed onto the screen and
        VF = 1 if any pixel that was on gets turned off (a collision).
        """
        x0 = vx % SCREEN_W
        y0 = vy % SCREEN_H
        collision = 0
        for row in range(rows):
            sprite_byte = self.read(self.I + row)
            y = y0 + row
            if y >= SCREEN_H:              # clipped at the bottom
                continue
            for bit in range(8):
                x = x0 + bit
                if x >= SCREEN_W:          # clipped at the right edge
                    break
                if sprite_byte & (0x80 >> bit):
                    idx = y * SCREEN_W + x
                    if self.display[idx]:
                        collision = 1
                    self.display[idx] ^= 1
        self.V[0xF] = collision
        self.drew_this_frame = True
        self.screen_changed = True

    # ------------------------------------------------------------------
    def skip(self):
        """Skip the next instruction (every instruction is 2 bytes)."""
        self.pc = (self.pc + 2) & 0xFFF

    def unknown(self, opcode):
        raise Chip8Error(f"unknown opcode {opcode:04X} at {(self.pc - 2) & 0xFFF:03X}")

    def print_trace(self, pc, opcode):
        regs = " ".join(f"{v:02X}" for v in self.V)
        print(f"PC={pc:03X} OP={opcode:04X} I={self.I:03X} V=[{regs}] "
              f"DT={self.delay_timer:02X} ST={self.sound_timer:02X}")

    def screen_as_text(self, on="#", off="."):
        """The display as 32 lines of text (week 1: 'print the screen as text')."""
        lines = []
        for y in range(SCREEN_H):
            row = self.display[y * SCREEN_W:(y + 1) * SCREEN_W]
            lines.append("".join(on if p else off for p in row))
        return "\n".join(lines)
