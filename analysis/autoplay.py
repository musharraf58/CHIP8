"""Week 3, step 1 and 4: play each game for 2 minutes and record everything.

No window is opened. A simple "bot" presses the keys each game uses,
holding each key for a random time (seeded, so the run is repeatable).

    python analysis/autoplay.py            -> results/traces/<game>.json + .trace

If you would rather use your own real play, record it in the window instead:
    python main.py roms/games/br8kout.ch8 --record results/traces/br8kout --seconds 120
and the other analysis scripts will use that file the same way.
"""

import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import variant                      # noqa: E402
from chip8 import Chip8              # noqa: E402
from chip8.stats import Recorder     # noqa: E402

SECONDS = 120
FPS = 60
IPF = 11

# CHIP-8 keys each game reacts to
GAME_KEYS = {
    "br8kout": [0x7, 0x9],                   # paddle left / right
    "flightrunner": [0x5, 0x7, 0x8, 0x9],    # W A S D steer
    "caveexplorer": [0x5, 0x7, 0x8, 0x9, 0x6],  # W A S D move, E action
}


def play(name, path, seed=2026):
    rng = random.Random(seed)
    cpu = Chip8(seed=seed)
    cpu.load_rom_file(path)
    rec = Recorder(cpu)
    keys = GAME_KEYS[name]

    holding, until = None, 0
    for frame in range(SECONDS * FPS):
        if frame >= until:                    # choose the next key (or a pause)
            if holding is None and rng.random() < 0.8:
                holding = rng.choice(keys)
                until = frame + rng.randint(4, 30)
            else:
                holding = None
                until = frame + rng.randint(2, 20)
        for k in range(16):
            cpu.keys[k] = (k == holding)
        cpu.run_frame(IPF)
        rec.frames += 1

    os.makedirs("results/traces", exist_ok=True)
    rec.save(f"results/traces/{name}")
    s = rec.summary()
    print(f"{name:13s} IC={s['instructions']:6d}  accesses={s['memory_accesses']:6d}  "
          f"CPI={s['cpi']:.3f}  pipeline CPI={s['pipeline_cpi']:.3f}")


if __name__ == "__main__":
    for game, rom in variant.GAMES.items():
        play(game, rom)
