# CHIP-8 Retro Game Console - Team F github: git@github.com:musharraf58/CHIP8.git

COMP 3021 Computer Architecture, Fall 2026 - Final Project.

A CHIP-8 emulator in Python with pygame. It follows the instruction table from the
project sheet, adds our variant instruction **8XYD** (VX = |VX - VY|), draws
**orange on black**, and includes the week 3 performance analysis.

| Role | Member |
|---|---|
| CPU (week 1) + performance analysis (week 3) | Musharraf Amadbekov |
| Input/output: window, keypad, sound (week 2) | Alimzhan Kamiev|

## Install

Python 3.10 or newer (the CPU uses `match`).

```
pip install pygame matplotlib
```

## Play

```
python main.py roms/games/br8kout.ch8
```

| CHIP-8 keypad | Keyboard |
|---|---|
| `1 2 3 C` | `1 2 3 4` |
| `4 5 6 D` | `Q W E R` |
| `7 8 9 E` | `A S D F` |
| `A 0 B F` | `Z X C V` |

| Key | Action |
|---|---|
| `P` | pause / continue |
| `N` | while paused: run one instruction and print it |
| `Backspace` | reset (reload the game) |
| `T` | trace on/off: prints PC, opcode and registers for every instruction |
| `+` / `-` | more / fewer instructions per frame (default 11) |
| `Esc` | quit |

Games in `roms/games` (all plain CHIP-8, from the CHIP-8 Archive):

| Game | Controls |
|---|---|
| `br8kout.ch8` | A / D move the paddle |
| `flightrunner.ch8` | W A S D steer |
| `caveexplorer.ch8` | W A S D move, E to act |
| `spaceracer.ch8` | Q / A and R / F (two players) |
| `chipwar.ch8` | follow the on-screen menu |
| `mastermind.ch8` | follow the on-screen instructions |

## Week 1: the CPU and the tests

```
python run_headless.py roms/tests/2-ibm-logo.ch8             # prints the screen as text
python run_headless.py roms/tests/3-corax+.ch8 --frames 300
python run_headless.py roms/tests/4-flags.ch8 --frames 300
python run_headless.py roms/tests/2-ibm-logo.ch8 --frames 1 --trace
python -m unittest discover tests -v                         # 32 unit tests
```

All of these pass: IBM logo, corax+, flags, quirks (CHIP-8 mode) and keypad.
Screenshots are in `results/` (`2-ibm-logo.png`, `3-corax+.png`, `4-flags.png`,
`5-quirks.png`, `6-keypad-*.png`).

Behaviour that follows the project table (and the original COSMAC VIP):
`8XY1/2/3` reset VF, `8XY6/8XYE` shift VY into VX, `BNNN` uses V0, sprites are clipped
at the screen edge, `FX55/FX65` add X+1 to I, `DXYN` waits for the next frame
(display wait), `FX0A` waits until a key is pressed **and released**.

### Extra instruction 8XYD

`8XYD`: VX = difference between VX and VY, always positive (VF is not changed).
Code: `chip8/cpu.py`, search for `8XYD`.

Test program in hex: `tests/extra_8XYD.hex.txt` (built into `tests/extra_8XYD.ch8`).

```
python tests/build_hex.py tests/extra_8XYD.hex.txt tests/extra_8XYD.ch8
python main.py tests/extra_8XYD.ch8
```

It should show `180`, `180`, `000` (that is |200-20|, |20-200| and |7-7|).
Screenshot: `results/extra_8XYD.png`.

## Week 3: performance analysis

```
python analysis/autoplay.py     # 2 minutes of each game -> results/traces/*.json + *.trace
python analysis/cache_sim.py    # all cache configurations -> results/cache_results.csv
python analysis/report.py       # tables -> results/summary.md, graphs -> results/fig_*.png
```

The three games we analyse are Br8kout, Flight Runner and Cave Explorer (set in
`variant.py`). The bot in `autoplay.py` uses a fixed random seed, so the numbers
are the same every run. To use your own play instead:

```
python main.py roms/games/br8kout.ch8 --record results/traces/br8kout --seconds 120
python analysis/cache_sim.py && python analysis/report.py
```

## Files

| File | What it does |
|---|---|
| `chip8/cpu.py` | machine state, fetch / decode / execute, timers, display, FX0A wait |
| `chip8/font.py` | the built-in font, loaded at 0x050 |
| `chip8/stats.py` | instruction groups, cycle costs, pipeline stalls, memory trace |
| `main.py` | the console: window, keypad, beep, pause/step/reset, recording |
| `run_headless.py` | runs a ROM without a window, prints the screen as text |
| `variant.py` | all Team F numbers: 8XYD, miss penalty 25, DXYN 3/row, colours, games |
| `analysis/` | autoplay, cache simulator, tables and graphs |
| `tests/` | unit tests, 8XYD test program and its hex builder |
| `roms/tests/` | Timendus CHIP-8 test suite (GPL-3.0, github.com/Timendus/chip8-test-suite) |
| `roms/games/` | games from the CHIP-8 Archive, CC0 (github.com/JohnEarnest/chip8Archive) |
