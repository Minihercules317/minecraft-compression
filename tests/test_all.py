"""Run with:  ./run.sh -m unittest discover -s tests -v"""
from __future__ import annotations

import unittest

import numpy as np

from mcspatial import evals, generators as G
from mcspatial.encoders import all_encoders, variant_encoders
from mcspatial.priorart import prior_art_encoders
from mcspatial.store import SectionStore
from mcspatial.tools import Toolbox
from mcspatial.world import World


def worlds():
    out = [G.make(k, "S") for k in G.GENERATORS]
    out.append(G.terrain(13, 7, 19, seed=9))                       # odd, non-16-aligned
    out.append(G.industrial(24, 8, 24))
    out.append(G.modded(32, 16, 32, seed=8))                       # > 26 and > 72 states
    w = G.caves(17, 9, 5, seed=3)
    w.origin = (-40, 12, 300)                                      # negative / non-zero origin
    out.append(w)
    out.append(World("uniform", np.zeros((4, 4, 4), dtype=np.uint16), ["minecraft:stone"]))
    out.append(World("single", np.zeros((1, 1, 1), dtype=np.uint16), ["minecraft:air"]))
    return out


class RoundTrip(unittest.TestCase):
    def test_lossless_encoders(self):
        ws = worlds()
        for enc in all_encoders() + variant_encoders() + [e for e in prior_art_encoders() if e.lossless]:
            for w in ws:
                with self.subTest(encoder=enc.name, world=w.name, size=w.size):
                    back = enc.decode(enc.encode(w))
                    self.assertTrue(w.same_blocks(back), f"{enc.name} is not lossless on {w.name} {w.size}")

    def test_lossy_prior_art_is_measurably_lossy(self):
        w = G.make("structures", "M")                              # has block states + >11 block types
        by = {e.name: e for e in prior_art_encoders()}
        for name in ("pa_mcagent_layers", "pa_mcpfm_layers"):
            self.assertFalse(w.same_blocks(by[name].decode(by[name].encode(w))))
        m = G.modded(32, 16, 32, seed=8)                           # >70 states overflows MCMCP slice chars
        self.assertFalse(m.same_blocks(by["pa_mcmcp_slice"].decode(by["pa_mcmcp_slice"].encode(m))))
        self.assertTrue(w.same_blocks(by["pa_mcmcp_slice"].decode(by["pa_mcmcp_slice"].encode(w))))

    def test_same_blocks_detects_single_cell_change(self):
        w = G.make("terrain", "S")
        v = World(w.name, w.blocks.copy(), list(w.palette), w.origin)
        v.set(3, 3, 3, "minecraft:diamond_block")
        self.assertFalse(w.same_blocks(v))
        self.assertEqual(w.diff_count(v), 1)


class Store(unittest.TestCase):
    def test_matches_dense(self):
        w = G.terrain(40, 24, 37, seed=5)
        w.origin = (-19, 3, 70)
        st = SectionStore.from_world(w)
        rng = np.random.default_rng(0)
        ox, oy, oz = w.origin
        for _ in range(500):
            x, y, z = (int(rng.integers(0, w.size[i])) for i in range(3))
            self.assertEqual(st.get(x + ox, y + oy, z + oz), w.get(x + ox, y + oy, z + oz))
        sx, sy, sz = w.size
        self.assertTrue(w.same_blocks(st.region(ox, oy, oz, ox + sx - 1, oy + sy - 1, oz + sz - 1)))
        sub = st.region(ox + 5, oy + 2, oz + 9, ox + 30, oy + 20, oz + 33)
        self.assertTrue(w.region(ox + 5, oy + 2, oz + 9, ox + 30, oy + 20, oz + 33).same_blocks(sub))

    def test_set_find_log_unload(self):
        w = G.make("terrain", "M")
        st = SectionStore.from_world(w)
        st.set(5, 30, 5, "minecraft:diamond_block")
        self.assertEqual(st.get(5, 30, 5), "minecraft:diamond_block")
        hits = st.find_ids({st.index["minecraft:diamond_block"]})
        self.assertEqual(hits.tolist(), [[5, 30, 5]])
        self.assertEqual(st.log[-1][1:4], (5, 30, 5))
        want = {st.index["minecraft:dirt"]}
        dense = np.argwhere(w.blocks == w.palette.index("minecraft:dirt"))
        self.assertEqual(len(st.find_ids(want)), len(dense))
        st.unload_section((0, 0, 0))
        self.assertIsNone(st.get(1, 1, 1))


class ToolsAndGroundTruth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = evals.eval_worlds()["factory"]
        cls.tb = Toolbox(SectionStore.from_world(cls.w))

    def test_unpowered_matches_planted_defects(self):
        un = set(evals.unpowered_machines(self.w))
        planted = {tuple(d["pos"]) for d in self.w.meta["defects"] if d["type"] in ("detached", "decoy_contact")}
        self.assertTrue(planted <= un)
        gap = next(d for d in self.w.meta["defects"] if d["type"] == "cable_gap")
        # everything unpowered that was not planted directly must be fixed by filling the gap
        self.assertEqual(set(evals.unpowered_machines(self.w, tuple(gap["pos"]))), planted)

    def test_trace_network_agrees_with_ground_truth(self):
        gx, gy, gz = self.w.meta["generator"]
        text = self.tb.trace_network(gx, gy, gz, via="gtceu:tin_cable")
        machines = {tuple(m["pos"]) for m in self.w.meta["machines"]}
        un = set(evals.unpowered_machines(self.w))
        for (x, y, z) in machines:
            self.assertEqual(f"{x} {y} {z}" in text.replace(";", " ;"), (x, y, z) not in un, (x, y, z))

    def test_diff_regions_finds_missing_block(self):
        a, b = self.w.meta["multiblocks"][0]["bbox"], self.w.meta["multiblocks"][1]["bbox"]
        text = self.tb.diff_regions(a[0], a[1], a[2], b[0], b[1], b[2], 3, 4, 3)
        d = next(d for d in self.w.meta["defects"] if d["type"] == "missing_block")
        self.assertIn("1 of 36 cells differ", text)
        self.assertIn("B %d %d %d = minecraft:air" % tuple(d["pos"]), text)

    def test_path_and_region_views(self):
        v = evals.eval_worlds()["village"]
        tb = Toolbox(SectionStore.from_world(v))
        self.assertIn("NOT connected", tb.path_exists(0, 2, 12, 23, 2, 12))
        self.assertIn("minecraft:gravel", tb.path_exists(0, 2, 12, 23, 2, 12))
        self.assertTrue(tb.path_exists(0, 2, 12, 12, 2, 12).startswith("connected"))
        self.assertIn("minecraft:oak_door", tb.get_region(0, 4, 0, 12, 8, 10))
        self.assertIn("legend:", tb.get_region(0, 4, 0, 12, 8, 10, view="layers"))

    def test_questions_and_grader(self):
        qs = evals.all_questions()
        self.assertEqual(len({q["id"] for q in qs}), len(qs))
        self.assertGreaterEqual(len(qs), 50)
        key = "ANSWERS\n" + "\n".join(f"{q['id']}: {__import__('json').dumps(q['answer'])}" for q in qs)
        parsed = evals.parse_answers(key)
        self.assertTrue(all(evals.grade(q, parsed.get(q["id"])) for q in qs))
        self.assertFalse(evals.grade(qs[0], "minecraft:definitely_wrong"))
        self.assertFalse(evals.grade(next(q for q in qs if q["answer_type"] == "pos"), [0, 0, 0]))
        unp = next(q for q in qs if q["type"] == "unpowered")
        self.assertTrue(evals.grade(unp, list(reversed(unp["answer"]))))       # order-free
        self.assertFalse(evals.grade(unp, unp["answer"][:-1]))


if __name__ == "__main__":
    unittest.main()
