"""Everything that comes from our variant sheet (Team F) lives here.

If a number on the sheet changes, this is the only file to edit.
"""

TEAM = "F"

# Extra instruction 8XYD: VX = difference between VX and VY (always positive)
# i.e. VX = |VX - VY|.  It is implemented in chip8/cpu.py (search for 8XYD).
EXTRA_OPCODE = "8XYD"

# Week 3 numbers
MISS_PENALTY = 25        # cycles, used for AMAT
DXYN_COST_PER_ROW = 3    # cycles, DXYN costs 1 + 3 * N
CLOCK_HZ = 1_000_000     # 1 MHz clock, from the project sheet

# Screen colours: orange on black (RGB)
FG_COLOUR = (255, 140, 0)
BG_COLOUR = (0, 0, 0)

# The three games we analyse in week 3 (our choice: the sheet left these blank)
GAMES = {
    "br8kout":      "roms/games/br8kout.ch8",       # Breakout clone: ball, paddle, bricks
    "flightrunner": "roms/games/flightrunner.ch8",  # fly through a scrolling tunnel
    "caveexplorer": "roms/games/caveexplorer.ch8",  # turn-based map: waits for keys (FX0A)
}
