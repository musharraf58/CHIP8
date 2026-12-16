"""Week 3: counting instructions, cycles, pipeline stalls and memory addresses.

A Recorder is plugged into the CPU through two hooks:
  cpu.on_execute(opcode, taken)  -> called after every instruction
  cpu.mem_log                    -> list that gets every memory address used
                                    (instruction fetches, sprite reads, FX33/55/65)
"""

import json
from array import array
from collections import Counter

import variant


def op_name(op):
    """Opcode -> its name in the project table, e.g. 0x8124 -> '8XY4'."""
    first = op >> 12
    n, nn = op & 0xF, op & 0xFF
    if op == 0x00E0:
        return "00E0"
    if op == 0x00EE:
        return "00EE"
    if first == 0x0:
        return "0NNN"
    if first == 0x8:
        return f"8XY{n:X}"
    if first in (0x5, 0x9):
        return f"{first:X}XY0"
    if first in (0xE, 0xF):
        return f"{first:X}X{nn:02X}"
    return {1: "1NNN", 2: "2NNN", 3: "3XNN", 4: "4XNN", 6: "6XNN", 7: "7XNN",
            0xA: "ANNN", 0xB: "BNNN", 0xC: "CXNN", 0xD: "DXYN"}[first]


# ---------------------------------------------------------------------------
# The three groups from the project sheet
# ---------------------------------------------------------------------------
ALU = {"7XNN", "8XY1", "8XY2", "8XY3", "8XY4", "8XY5", "8XY6", "8XY7", "8XYE",
       "8XYD", "CXNN", "FX1E"}
DATA = {"00E0", "6XNN", "8XY0", "ANNN", "DXYN", "FX07", "FX0A", "FX15", "FX18",
        "FX29", "FX33", "FX55", "FX65"}
CONTROL = {"0NNN", "00EE", "1NNN", "2NNN", "3XNN", "4XNN", "5XY0", "9XY0",
           "BNNN", "EX9E", "EXA1"}

JUMPS_AND_SKIPS = {"1NNN", "BNNN", "3XNN", "4XNN", "5XY0", "9XY0", "EX9E", "EXA1"}
CALL_RETURN = {"2NNN", "00EE"}


def group(name):
    if name in ALU:
        return "alu"
    if name in DATA:
        return "data"
    return "control"


def cycles(op, name=None):
    """Cycle cost of one instruction (project sheet, week 3, step 2).

    arithmetic/logic 1, jumps and skips 2, call and return 3,
    FX55/FX65/FX33 1 + 1 per byte, DXYN 1 + (our cost per row) * N.
    Anything the sheet does not list (6XNN, ANNN, FX07, ...) counts as 1.
    """
    name = name or op_name(op)
    x, n = (op >> 8) & 0xF, op & 0xF
    if name in JUMPS_AND_SKIPS:
        return 2
    if name in CALL_RETURN:
        return 3
    if name in ("FX55", "FX65"):
        return 1 + (x + 1)          # X+1 bytes moved
    if name == "FX33":
        return 1 + 3                # 3 bytes written
    if name == "DXYN":
        return 1 + variant.DXYN_COST_PER_ROW * n
    return 1


# ---------------------------------------------------------------------------
# Registers read / written, for the load-use stall in the pipeline estimate
# ---------------------------------------------------------------------------
def regs_read(op, name):
    x, y = (op >> 8) & 0xF, (op >> 4) & 0xF
    if name in ("3XNN", "4XNN", "7XNN", "EX9E", "EXA1", "FX15", "FX18", "FX1E",
                "FX29", "FX33"):
        return {x}
    if name in ("5XY0", "9XY0", "DXYN", "8XY1", "8XY2", "8XY3", "8XY4", "8XY5",
                "8XY7", "8XYD"):
        return {x, y}
    if name in ("8XY0", "8XY6", "8XYE"):
        return {y}
    if name == "BNNN":
        return {0}
    if name == "FX55":
        return set(range(x + 1))
    return set()


def regs_loaded_from_memory(op, name):
    """Registers whose value comes out of the MEM stage (a real load)."""
    if name == "FX65":
        return set(range(((op >> 8) & 0xF) + 1))
    return set()


def regs_loaded_any(op, name):
    """Wider reading of 'loaded': every 'LD' instruction that sets a register
    (6XNN, 8XY0, FX07, FX65). Only used as a sensitivity check in the report."""
    x = (op >> 8) & 0xF
    if name in ("6XNN", "8XY0", "FX07"):
        return {x}
    return regs_loaded_from_memory(op, name)


# ---------------------------------------------------------------------------
class Recorder:
    def __init__(self, cpu):
        self.cpu = cpu
        self.per_opcode = Counter()
        self.groups = Counter()
        self.total_cycles = 0
        self.taken = 0                  # taken jumps/skips/calls/returns
        self.load_use = 0               # stalls: FX65 then use
        self.load_use_any = 0           # stalls: any LD then use (sensitivity)
        self._prev_load = set()
        self._prev_load_any = set()
        self.frames = 0
        self.trace = []
        cpu.on_execute = self.on_execute
        cpu.mem_log = self.trace

    def detach(self):
        self.cpu.on_execute = None
        self.cpu.mem_log = None

    def on_execute(self, op, taken):
        name = op_name(op)
        self.per_opcode[name] += 1
        self.groups[group(name)] += 1
        self.total_cycles += cycles(op, name)
        if taken:
            self.taken += 1
        reads = regs_read(op, name)
        if reads & self._prev_load:
            self.load_use += 1
        if reads & self._prev_load_any:
            self.load_use_any += 1
        self._prev_load = regs_loaded_from_memory(op, name)
        self._prev_load_any = regs_loaded_any(op, name)

    @property
    def instructions(self):
        return sum(self.per_opcode.values())

    def summary(self):
        ic = self.instructions
        clock_time = 1 / variant.CLOCK_HZ
        cpi = self.total_cycles / ic if ic else 0
        # 5-stage pipeline with forwarding: ideal CPI 1, plus 4 cycles to fill it,
        # 2 lost cycles per taken jump/skip, 1 stall per load-use.
        pipe_cycles = ic + 4 + 2 * self.taken + self.load_use
        pipe_cycles_any = ic + 4 + 2 * self.taken + self.load_use_any
        return {
            "frames": self.frames,
            "seconds": self.frames / 60,
            "instructions": ic,
            "groups": dict(self.groups),
            "per_opcode": dict(self.per_opcode.most_common()),
            "total_cycles": self.total_cycles,
            "cpi": cpi,
            "cpu_time_s": ic * cpi * clock_time,
            "taken_branches": self.taken,
            "load_use_stalls": self.load_use,
            "load_use_stalls_any_ld": self.load_use_any,
            "pipeline_cycles": pipe_cycles,
            "pipeline_cpi": pipe_cycles / ic if ic else 0,
            "pipeline_cpi_any_ld": pipe_cycles_any / ic if ic else 0,
            "pipeline_cpu_time_s": pipe_cycles * clock_time,
            "memory_accesses": len(self.trace),
        }

    def save(self, prefix):
        """Write prefix.json (counts) and prefix.trace (16-bit addresses)."""
        with open(prefix + ".json", "w") as f:
            json.dump(self.summary(), f, indent=2)
        with open(prefix + ".trace", "wb") as f:
            array("H", self.trace).tofile(f)


def load_trace(path):
    data = array("H")
    with open(path, "rb") as f:
        data.frombytes(f.read())
    return data
