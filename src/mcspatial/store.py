"""Local world model: the thing the mod would keep in memory, NOT what the LLM sees.

SectionStore mirrors Minecraft's own layout: 16x16x16 sections keyed by section
coordinate, each either single-valued (uniform) or a dense array of indices into
a global state registry, plus a per-section histogram used to prune searches.
It supports chunk load/unload, O(1) get/set, region extraction, predicate search,
and a change log so LLM-facing views can be patched instead of regenerated.
"""
from __future__ import annotations

import math
from collections import Counter

import numpy as np

from .world import World

S = 16
UNLOADED = "~unloaded"


class SectionStore:
    def __init__(self):
        self.states: list[str] = [UNLOADED]
        self.index: dict[str, int] = {UNLOADED: 0}
        self.sections: dict[tuple[int, int, int], np.ndarray | int] = {}
        self.hist: dict[tuple[int, int, int], Counter] = {}
        self.version = 0
        self.log: list[tuple[int, int, int, int, str, str]] = []   # (version, x, y, z, old, new)

    # ---- registry -------------------------------------------------------
    def sid(self, state: str) -> int:
        i = self.index.get(state)
        if i is None:
            i = self.index[state] = len(self.states)
            self.states.append(state)
        return i

    # ---- loading --------------------------------------------------------
    @classmethod
    def from_world(cls, w: World) -> "SectionStore":
        st = cls()
        st.load_world(w)
        return st

    def load_world(self, w: World) -> None:
        ox, oy, oz = w.origin
        sx, sy, sz = w.size
        remap = np.array([self.sid(s) for s in w.palette], dtype=np.uint16)
        glob = remap[w.blocks]
        for cy in range(oy >> 4, ((oy + sy - 1) >> 4) + 1):
            for cz in range(oz >> 4, ((oz + sz - 1) >> 4) + 1):
                for cx in range(ox >> 4, ((ox + sx - 1) >> 4) + 1):
                    sec = np.zeros((S, S, S), dtype=np.uint16)
                    x0, y0, z0 = cx * S - ox, cy * S - oy, cz * S - oz        # section origin in world-local
                    xa, xb = max(0, x0), min(sx, x0 + S)
                    ya, yb = max(0, y0), min(sy, y0 + S)
                    za, zb = max(0, z0), min(sz, z0 + S)
                    sec[ya - y0:yb - y0, za - z0:zb - z0, xa - x0:xb - x0] = glob[ya:yb, za:zb, xa:xb]
                    self.load_section((cx, cy, cz), sec)

    def load_section(self, key, sec: np.ndarray) -> None:
        ids, counts = np.unique(sec, return_counts=True)
        self.hist[key] = Counter(dict(zip(ids.tolist(), counts.tolist())))
        self.sections[key] = int(ids[0]) if len(ids) == 1 else sec

    def unload_section(self, key) -> None:
        self.sections.pop(key, None)
        self.hist.pop(key, None)

    # ---- point access ---------------------------------------------------
    def get(self, x: int, y: int, z: int) -> str | None:
        sec = self.sections.get((x >> 4, y >> 4, z >> 4))
        if sec is None:
            return None
        if isinstance(sec, int):
            return self.states[sec]
        return self.states[sec[y & 15, z & 15, x & 15]]

    def set(self, x: int, y: int, z: int, state: str) -> None:
        key = (x >> 4, y >> 4, z >> 4)
        sec = self.sections.get(key)
        if sec is None:
            raise KeyError("section not loaded")
        if isinstance(sec, int):
            sec = self.sections[key] = np.full((S, S, S), sec, dtype=np.uint16)
        new = self.sid(state)
        old = int(sec[y & 15, z & 15, x & 15])
        if old == new:
            return
        sec[y & 15, z & 15, x & 15] = new
        h = self.hist[key]
        h[old] -= 1
        if h[old] == 0:
            del h[old]
        h[new] += 1
        self.version += 1
        self.log.append((self.version, x, y, z, self.states[old], state))

    # ---- bulk access ----------------------------------------------------
    def bounds(self):
        ks = np.array(list(self.sections))
        lo, hi = ks.min(0) * S, ks.max(0) * S + S - 1
        return int(lo[0]), int(lo[1]), int(lo[2]), int(hi[0]), int(hi[1]), int(hi[2])

    def region_ids(self, x1, y1, z1, x2, y2, z2) -> np.ndarray:
        """Dense [y,z,x] array of global state ids (0 = unloaded)."""
        out = np.zeros((y2 - y1 + 1, z2 - z1 + 1, x2 - x1 + 1), dtype=np.uint16)
        for cy in range(y1 >> 4, (y2 >> 4) + 1):
            for cz in range(z1 >> 4, (z2 >> 4) + 1):
                for cx in range(x1 >> 4, (x2 >> 4) + 1):
                    sec = self.sections.get((cx, cy, cz))
                    if sec is None:
                        continue
                    xa, xb = max(x1, cx * S), min(x2, cx * S + 15)
                    ya, yb = max(y1, cy * S), min(y2, cy * S + 15)
                    za, zb = max(z1, cz * S), min(z2, cz * S + 15)
                    dst = out[ya - y1:yb - y1 + 1, za - z1:zb - z1 + 1, xa - x1:xb - x1 + 1]
                    if isinstance(sec, int):
                        dst[...] = sec
                    else:
                        dst[...] = sec[ya & 15:(yb & 15) + 1, za & 15:(zb & 15) + 1, xa & 15:(xb & 15) + 1]
        return out

    def region(self, x1, y1, z1, x2, y2, z2) -> World:
        ids = self.region_ids(x1, y1, z1, x2, y2, z2)
        return World("region", ids, list(self.states), (x1, y1, z1)).compacted()

    def find_ids(self, wanted: set[int], box=None) -> np.ndarray:
        """World (x,y,z) rows of every cell whose state id is in ``wanted``.
        Sections whose histogram has no wanted state are skipped without a scan."""
        hits = []
        arr_wanted = np.fromiter(wanted, dtype=np.uint16) if wanted else np.zeros(0, np.uint16)
        for key, sec in self.sections.items():
            if not (self.hist[key].keys() & wanted):
                continue
            cx, cy, cz = key
            if box and (cx * S > box[3] or cx * S + 15 < box[0] or cy * S > box[4] or cy * S + 15 < box[1]
                        or cz * S > box[5] or cz * S + 15 < box[2]):
                continue
            if isinstance(sec, int):
                y, z, x = np.indices((S, S, S)).reshape(3, -1)
            else:
                y, z, x = np.nonzero(np.isin(sec, arr_wanted))
            hits.append(np.stack([x + cx * S, y + cy * S, z + cz * S], axis=1))
        if not hits:
            return np.zeros((0, 3), dtype=np.int64)
        out = np.concatenate(hits)
        if box:
            m = ((out[:, 0] >= box[0]) & (out[:, 0] <= box[3]) & (out[:, 1] >= box[1]) & (out[:, 1] <= box[4])
                 & (out[:, 2] >= box[2]) & (out[:, 2] <= box[5]))
            out = out[m]
        return out

    def counts(self) -> Counter:
        tot: Counter = Counter()
        for h in self.hist.values():
            tot.update(h)
        tot.pop(0, None)
        return tot

    # ---- accounting -----------------------------------------------------
    def packed_bits(self) -> int:
        """Size if each section were bit-packed the way vanilla does it
        (single-valued sections cost nothing; otherwise max(4, ceil(log2(n))) bits/cell)."""
        bits = 0
        for key, sec in self.sections.items():
            if not isinstance(sec, int):
                bits += max(4, math.ceil(math.log2(len(self.hist[key])))) * S ** 3
        return bits

    def nbytes(self) -> int:
        return sum(sec.nbytes for sec in self.sections.values() if not isinstance(sec, int))
