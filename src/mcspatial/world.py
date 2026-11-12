"""Core world model: a dense palette-indexed voxel volume.

Array layout is ``blocks[y, z, x]`` (the same YZX order Minecraft uses inside a
chunk section), dtype uint16, each value an index into ``palette`` (a list of
full block-state strings such as ``minecraft:oak_stairs[facing=north,half=top]``).

``origin`` is the world coordinate of local cell (0, 0, 0). All public methods
take *world* coordinates unless they say "local".
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

AIR = "minecraft:air"


@dataclass
class World:
    name: str
    blocks: np.ndarray                      # uint16 [y, z, x]
    palette: list[str]                      # index -> block-state string
    origin: tuple[int, int, int] = (0, 0, 0)  # world (x, y, z) of local (0, 0, 0)
    meta: dict = field(default_factory=dict)

    # ---- geometry -------------------------------------------------------
    @property
    def size(self) -> tuple[int, int, int]:
        """(sx, sy, sz)"""
        sy, sz, sx = self.blocks.shape
        return sx, sy, sz

    @property
    def volume(self) -> int:
        return int(self.blocks.size)

    def in_bounds(self, x: int, y: int, z: int) -> bool:
        sx, sy, sz = self.size
        ox, oy, oz = self.origin
        return 0 <= x - ox < sx and 0 <= y - oy < sy and 0 <= z - oz < sz

    # ---- access ---------------------------------------------------------
    def get(self, x: int, y: int, z: int) -> str:
        ox, oy, oz = self.origin
        return self.palette[self.blocks[y - oy, z - oz, x - ox]]

    def set(self, x: int, y: int, z: int, state: str) -> None:
        ox, oy, oz = self.origin
        self.blocks[y - oy, z - oz, x - ox] = self.pid(state)

    def pid(self, state: str) -> int:
        """Palette index for ``state``, interning it if new."""
        try:
            return self._index[state]
        except AttributeError:
            self._index = {s: i for i, s in enumerate(self.palette)}
            return self.pid(state)
        except KeyError:
            self.palette.append(state)
            self._index[state] = len(self.palette) - 1
            return len(self.palette) - 1

    def region(self, x1, y1, z1, x2, y2, z2, name: str | None = None) -> "World":
        """Inclusive world-coordinate box -> new World (copy) with its own origin."""
        ox, oy, oz = self.origin
        sub = self.blocks[y1 - oy:y2 - oy + 1, z1 - oz:z2 - oz + 1, x1 - ox:x2 - ox + 1].copy()
        return World(name or f"{self.name}[region]", sub, list(self.palette), (x1, y1, z1)).compacted()

    # ---- palette utilities ---------------------------------------------
    def counts(self) -> np.ndarray:
        return np.bincount(self.blocks.ravel(), minlength=len(self.palette))

    def compacted(self) -> "World":
        """Drop unused palette entries and order palette by descending frequency
        (ties broken by state string, so the result is deterministic)."""
        c = self.counts()
        used = [i for i in range(len(self.palette)) if c[i] > 0]
        used.sort(key=lambda i: (-int(c[i]), self.palette[i]))
        remap = np.zeros(len(self.palette), dtype=np.uint16)
        for new, old in enumerate(used):
            remap[old] = new
        return World(self.name, remap[self.blocks], [self.palette[i] for i in used],
                     self.origin, dict(self.meta))

    def same_blocks(self, other: "World") -> bool:
        """Exact equality of size, origin and the block-state string at every cell.
        Palette order/contents may differ (encoders are free to re-index)."""
        if self.size != other.size or tuple(self.origin) != tuple(other.origin):
            return False
        index = {s: i for i, s in enumerate(self.palette)}
        try:
            remap = np.array([index[s] for s in other.palette], dtype=np.int64)
        except KeyError:
            # other has a state we lack; only OK if that entry is unused
            used = np.unique(other.blocks)
            if any(other.palette[i] not in index for i in used):
                return False
            remap = np.array([index.get(s, -1) for s in other.palette], dtype=np.int64)
        return bool(np.array_equal(remap[other.blocks], self.blocks.astype(np.int64)))

    def diff_count(self, other: "World") -> int:
        a = np.array(self.palette, dtype=object)[self.blocks]
        b = np.array(other.palette, dtype=object)[other.blocks]
        return int((a != b).sum())


def empty_world(name: str, sx: int, sy: int, sz: int, fill: str = AIR,
                origin=(0, 0, 0)) -> World:
    return World(name, np.zeros((sy, sz, sx), dtype=np.uint16), [fill], tuple(origin))


class Builder:
    """Small imperative helper for generators. Coordinates are LOCAL (0-based)."""

    def __init__(self, name: str, sx: int, sy: int, sz: int, fill: str = AIR):
        self.w = empty_world(name, sx, sy, sz, fill)
        self.sx, self.sy, self.sz = sx, sy, sz

    def pid(self, state: str) -> int:
        return self.w.pid(state)

    def inside(self, x, y, z) -> bool:
        return 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz

    def set(self, x, y, z, state: str) -> None:
        if self.inside(x, y, z):
            self.w.blocks[y, z, x] = self.pid(state)

    def get(self, x, y, z) -> str:
        return self.w.palette[self.w.blocks[y, z, x]]

    def fill(self, x1, y1, z1, x2, y2, z2, state: str) -> None:
        x1, x2 = max(0, min(x1, x2)), min(self.sx - 1, max(x1, x2))
        y1, y2 = max(0, min(y1, y2)), min(self.sy - 1, max(y1, y2))
        z1, z2 = max(0, min(z1, z2)), min(self.sz - 1, max(z1, z2))
        if x1 > x2 or y1 > y2 or z1 > z2:
            return
        self.w.blocks[y1:y2 + 1, z1:z2 + 1, x1:x2 + 1] = self.pid(state)

    def hollow(self, x1, y1, z1, x2, y2, z2, wall: str, inside: str = AIR) -> None:
        self.fill(x1, y1, z1, x2, y2, z2, wall)
        self.fill(x1 + 1, y1 + 1, z1 + 1, x2 - 1, y2 - 1, z2 - 1, inside)

    def done(self, **meta) -> World:
        w = self.w.compacted()
        w.meta.update(meta)
        return w


def save_world(w: World, path) -> None:
    """Persist as .npz (blocks + palette + origin + JSON meta)."""
    import json
    np.savez_compressed(path, blocks=w.blocks, palette=np.array(w.palette, dtype=object),
                        origin=np.array(w.origin), name=w.name, meta=json.dumps(w.meta))


def load_world(path) -> World:
    import json
    d = np.load(path, allow_pickle=True)
    return World(str(d["name"]), d["blocks"], [str(s) for s in d["palette"]],
                 tuple(int(v) for v in d["origin"]), json.loads(str(d["meta"])))
