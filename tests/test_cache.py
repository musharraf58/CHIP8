"""Tests for the cache simulator.  python -m unittest discover tests -v"""

import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "analysis"))

from cache_sim import Cache, simulate, amat   # noqa: E402


class TestCache(unittest.TestCase):
    def test_spatial_locality(self):
        # 4-byte blocks: reading bytes 0,1,2,3 is 1 miss then 3 hits
        c = Cache(16, 4, 1)
        results = [c.access(a) for a in (0, 1, 2, 3)]
        self.assertEqual(results, [False, True, True, True])

    def test_direct_mapped_conflict(self):
        # 16 B, 4 B blocks, direct mapped -> 4 sets. Addresses 0 and 16 use set 0.
        c = Cache(16, 4, 1)
        for a in (0, 16, 0, 16):
            c.access(a)
        self.assertEqual(c.misses, 4)            # they keep kicking each other out

    def test_two_way_fixes_conflict(self):
        c = Cache(16, 4, 2)                      # 2 sets, 2 ways
        for a in (0, 16, 0, 16):
            c.access(a)
        self.assertEqual(c.misses, 2)

    def test_lru(self):
        # one set with 2 ways: A B A C -> C must evict B (least recently used), not A
        c = Cache(8, 4, 2)                       # 1 set
        for a in (0, 4, 0, 8):
            c.access(a)
        self.assertTrue(c.access(0))             # A still there
        self.assertFalse(c.access(4))            # B was evicted

    def test_shortcut_gives_same_result(self):
        rng = random.Random(1)
        trace = []
        for _ in range(5000):                    # runs of nearby addresses, like real code
            start = rng.randrange(4096)
            trace += [(start + i) % 4096 for i in range(rng.randint(1, 6))]
        for size, block, ways in [(16, 2, 1), (64, 8, 2), (256, 16, 4), (512, 4, 1)]:
            slow = Cache(size, block, ways)
            for a in trace:
                slow.access(a)
            fast = simulate(trace, size, block, ways)
            self.assertEqual((slow.hits, slow.misses), (fast.hits, fast.misses))

    def test_amat(self):
        self.assertAlmostEqual(amat(0.1, 1, 25), 3.5)


if __name__ == "__main__":
    unittest.main()
