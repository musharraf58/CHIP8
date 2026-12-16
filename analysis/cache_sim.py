"""Week 3, steps 4-5: a small cache simulator.

Byte addresses go in, hits and misses come out.
Organisation: total size, block size, and number of ways
(1 = direct-mapped, 2 = 2-way, 4 = 4-way set associative), LRU replacement.

    address -> block number = address // block_size
    block   -> set index    = block % number_of_sets
               tag          = block // number_of_sets

    python analysis/cache_sim.py      -> results/cache_results.csv
"""

import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import variant                       # noqa: E402
from chip8.stats import load_trace    # noqa: E402

SIZES = [16, 32, 64, 128, 256, 512]  # bytes
BLOCKS = [2, 4, 8, 16]               # bytes
WAYS = [1, 2, 4]


class Cache:
    def __init__(self, size, block_size, ways):
        if size < block_size * ways:
            raise ValueError("cache too small for this block size and associativity")
        self.block_size = block_size
        self.ways = ways
        self.num_sets = size // (block_size * ways)
        # each set is a list of tags, least recently used first, most recent last
        self.sets = [[] for _ in range(self.num_sets)]
        self.hits = 0
        self.misses = 0

    def access(self, address):
        block = address // self.block_size
        index = block % self.num_sets
        tag = block // self.num_sets
        lines = self.sets[index]
        if tag in lines:                  # HIT: move it to "most recently used"
            lines.remove(tag)
            lines.append(tag)
            self.hits += 1
            return True
        self.misses += 1                  # MISS: bring the block in
        if len(lines) == self.ways:
            lines.pop(0)                  # evict the least recently used block
        lines.append(tag)
        return False

    @property
    def miss_rate(self):
        total = self.hits + self.misses
        return self.misses / total if total else 0.0


def simulate(trace, size, block_size, ways):
    """Run a whole trace through one cache configuration.

    Speed-up that does not change the result: if the same block is used twice
    in a row it is always a hit (it is already the most recently used block),
    so we count those repeats as hits without searching the set.
    """
    cache = Cache(size, block_size, ways)
    last_block = None
    extra_hits = 0
    for addr in trace:
        block = addr // block_size
        if block == last_block:
            extra_hits += 1
            continue
        cache.access(addr)
        last_block = block
    cache.hits += extra_hits
    return cache


def amat(miss_rate, hit_time=1, miss_penalty=variant.MISS_PENALTY):
    """Average memory access time = hit time + miss rate x miss penalty (cycles)."""
    return hit_time + miss_rate * miss_penalty


def main():
    rows = []
    for game in variant.GAMES:
        trace = load_trace(f"results/traces/{game}.trace")
        print(f"{game}: {len(trace)} accesses")
        for ways in WAYS:
            for block in BLOCKS:
                for size in SIZES:
                    if size < block * ways:
                        continue
                    c = simulate(trace, size, block, ways)
                    rows.append({
                        "game": game, "size": size, "block": block, "ways": ways,
                        "hits": c.hits, "misses": c.misses,
                        "miss_rate": round(c.miss_rate, 6),
                        "amat": round(amat(c.miss_rate), 4),
                    })
    with open("results/cache_results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to results/cache_results.csv")


if __name__ == "__main__":
    main()
