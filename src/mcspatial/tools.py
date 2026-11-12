"""Hypothesis D: a spatial query API over the local store, as the LLM would see it.

Every tool returns compact text in WORLD coordinates with full block-state
names (no palette indirection to remember across calls). TOOL_DEFS holds the
Anthropic-format tool definitions; their token cost is the fixed overhead of
this approach and is measured in experiments/bench_tools.py.

Connectivity here is purely geometric: 6-neighbour (face) adjacency between
blocks selected by a query. Whether two modded blocks are *logically* connected
(cable sidedness, covers, insulated vs bare, pipe filters) is mod-specific and
cannot be read from block states alone, so every network answer is labelled
"by face adjacency" - an assumption the model is told about, not a fact.
"""
from __future__ import annotations

import fnmatch
import json
from collections import deque

import numpy as np

from .encoders import greedy_partition
from .store import SectionStore

AIR_LIKE = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}


def _name(state: str) -> str:
    return state.split("[")[0]


def flood(mask: np.ndarray, starts, stop=None) -> np.ndarray:
    """BFS distance (in face steps) through True cells of mask[y,z,x] from the
    start cells [(x,y,z)...]; -1 where unreached. Starts need not be in mask."""
    Y, Z, X = mask.shape
    pad = np.zeros((Y + 2, Z + 2, X + 2), dtype=bool)
    pad[1:-1, 1:-1, 1:-1] = mask
    ok = pad.ravel().tobytes()
    sY, sZ = (Z + 2) * (X + 2), X + 2
    dist = [-1] * len(ok)
    dq = deque()
    for x, y, z in starts:
        i = (y + 1) * sY + (z + 1) * sZ + x + 1
        if dist[i] < 0:
            dist[i] = 0
            dq.append(i)
    stop_i = None if stop is None else (stop[1] + 1) * sY + (stop[2] + 1) * sZ + stop[0] + 1
    offs = (1, -1, sZ, -sZ, sY, -sY)
    while dq:
        i = dq.popleft()
        if i == stop_i:
            break
        d = dist[i] + 1
        for o in offs:
            j = i + o
            if ok[j] and dist[j] < 0:
                dist[j] = d
                dq.append(j)
    return np.array(dist, dtype=np.int32).reshape(pad.shape)[1:-1, 1:-1, 1:-1]


def components(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """Label 6-connected components of mask[y,z,x]. Returns (labels, n); 0 = background."""
    Y, Z, X = mask.shape
    pad = np.zeros((Y + 2, Z + 2, X + 2), dtype=bool)
    pad[1:-1, 1:-1, 1:-1] = mask
    ok = pad.ravel().tobytes()
    sY, sZ = (Z + 2) * (X + 2), X + 2
    lab = [0] * len(ok)
    offs = (1, -1, sZ, -sZ, sY, -sY)
    n = 0
    for s in np.flatnonzero(pad.ravel()).tolist():
        if lab[s]:
            continue
        n += 1
        lab[s] = n
        dq = deque([s])
        while dq:
            i = dq.popleft()
            for o in offs:
                j = i + o
                if ok[j] and not lab[j]:
                    lab[j] = n
                    dq.append(j)
    return np.array(lab, dtype=np.int32).reshape(pad.shape)[1:-1, 1:-1, 1:-1], n


class Toolbox:
    def __init__(self, store: SectionStore, max_cells: int = 4096, max_lines: int = 250):
        self.s = store
        self.max_cells, self.max_lines = max_cells, max_lines
        self.calls: list[tuple[str, dict, str]] = []          # transcript, for token accounting

    # ---- helpers --------------------------------------------------------
    def match(self, query: str) -> set[int]:
        """Query = comma-separated terms. A term containing `*` is a glob on the full
        state string. A term equal to an existing block id or full state matches
        exactly that (so `minecraft:stone` does not match stone_bricks). Any other
        term is a substring of the block id (`iron_ore`, `gtceu:lv_`)."""
        names = {_name(st) for st in self.s.states}
        out: set[int] = set()
        for term in (t.strip() for t in query.split(",")):
            if not term:
                continue
            exact = term in names or term in self.s.index
            for i, st in enumerate(self.s.states):
                if i == 0:
                    continue
                if "*" in term:
                    hit = fnmatch.fnmatchcase(st, term)
                elif exact:
                    hit = st == term or _name(st) == term
                else:
                    hit = term in _name(st)
                if hit:
                    out.add(i)
        return out

    def _box(self, box):
        if box is None:
            return self.s.bounds()
        x1, y1, z1, x2, y2, z2 = box
        return min(x1, x2), min(y1, y2), min(z1, z2), max(x1, x2), max(y1, y2), max(z1, z2)

    def _dense(self, box):
        b = self._box(box)
        return b, self.s.region_ids(*b)

    def _air_ids(self):
        return [i for i, st in enumerate(self.s.states) if st in AIR_LIKE]

    # ---- tools ----------------------------------------------------------
    def get_block(self, x: int, y: int, z: int) -> str:
        return self.s.get(x, y, z) or "unloaded"

    def neighbors(self, x: int, y: int, z: int) -> str:
        dirs = [("east +x", 1, 0, 0), ("west -x", -1, 0, 0), ("up +y", 0, 1, 0), ("down -y", 0, -1, 0),
                ("south +z", 0, 0, 1), ("north -z", 0, 0, -1)]
        return "\n".join([f"self {x} {y} {z}: {self.get_block(x, y, z)}"] +
                         [f"{n} {x + dx} {y + dy} {z + dz}: {self.get_block(x + dx, y + dy, z + dz)}"
                          for n, dx, dy, dz in dirs])

    def count_blocks(self, query: str = "*", box=None) -> str:
        b, ids = self._dense(box)
        want = self.match(query)
        vals, cnt = np.unique(ids, return_counts=True)
        rows = sorted(((int(c), self.s.states[v]) for v, c in zip(vals, cnt) if v in want), reverse=True)
        head = f"{sum(c for c, _ in rows)} blocks match `{query}` in {b[0]},{b[1]},{b[2]}..{b[3]},{b[4]},{b[5]}"
        lines = [f"{c} {s}" for c, s in rows[: self.max_lines]]
        if len(rows) > self.max_lines:
            lines.append(f"... {len(rows) - self.max_lines} more states")
        return "\n".join([head] + lines)

    def find_blocks(self, query: str, near=None, radius: int | None = None, limit: int = 20) -> str:
        want = self.match(query)
        if not want:
            return f"no block state matches `{query}`"
        box = None
        if near is not None and radius is not None:
            box = (near[0] - radius, near[1] - radius, near[2] - radius, near[0] + radius, near[1] + radius, near[2] + radius)
        pos = self.s.find_ids(want, box)
        if len(pos) == 0:
            return f"0 matches for `{query}`"
        if near is not None:
            d = np.abs(pos - np.array(near)).sum(1)
            order = np.lexsort((pos[:, 2], pos[:, 1], pos[:, 0], d))
        else:
            d = None
            order = np.lexsort((pos[:, 2], pos[:, 0], pos[:, 1]))
        lines = [f"{len(pos)} matches for `{query}`" + (f"; nearest to {near[0]} {near[1]} {near[2]} first, "
                                                        "d = Manhattan distance" if near is not None else "")
                 + (f" (showing {limit})" if len(pos) > limit else "")]
        for i in order[:limit].tolist():
            x, y, z = pos[i].tolist()
            lines.append(f"{x} {y} {z} {self.s.get(x, y, z)}" + (f" d={int(d[i])}" if d is not None else ""))
        return "\n".join(lines)

    def get_region(self, x1, y1, z1, x2, y2, z2, view: str = "boxes") -> str:
        b, ids = self._dense((x1, y1, z1, x2, y2, z2))
        sy, sz, sx = ids.shape
        head = f"region {b[0]},{b[1]},{b[2]}..{b[3]},{b[4]},{b[5]} ({sx}x{sy}x{sz})"
        if ids.size > 16 * self.max_cells:
            return head + f": too large ({ids.size} cells). Use summarize_region, or ask for a smaller box."
        air = self._air_ids()
        if view == "layers":
            if ids.size > self.max_cells:
                return head + f": {ids.size} cells is too many for a layer view (max {self.max_cells}); use view=boxes."
            vals, cnt = np.unique(ids, return_counts=True)
            order = [int(v) for v in vals[np.argsort(-cnt, kind="stable")]]
            syms, pool = {}, iter("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
            for v in order:
                syms[v] = "." if v in air else next(pool, "?")
            lut = np.empty(len(self.s.states), dtype=object)
            for v, c in syms.items():
                lut[v] = c
            out = [head + ". One grid per y level, bottom first; each row is one z (label at left), cells run "
                   f"x={b[0]}..{b[3]} left to right.",
                   "legend: " + ", ".join(f"{c} {self.s.states[v]}" for v, c in syms.items())]
            for y in range(sy):
                if all(v in air for v in np.unique(ids[y])):
                    out.append(f"y={b[1] + y}: all air")
                    continue
                out.append(f"y={b[1] + y}")
                out.extend(f"z={b[2] + z} " + " ".join(row) for z, row in enumerate(lut[ids[y]]))
            return "\n".join(out)
        skip = air[0] if len(air) == 1 else -1
        work = ids
        if len(air) > 1:
            work = ids.copy()
            work[np.isin(ids, air)] = air[0]
            skip = air[0]
        groups: dict[int, list[str]] = {}
        nbox = 0
        for v, bx1, by1, bz1, bx2, by2, bz2 in greedy_partition(work, skip):
            r = lambda a, c: str(a) if a == c else f"{a}-{c}"
            groups.setdefault(v, []).append(
                f"{r(bx1 + b[0], bx2 + b[0])} {r(by1 + b[1], by2 + b[1])} {r(bz1 + b[2], bz2 + b[2])}")
            nbox += 1
        if nbox > self.max_lines * 4:
            return head + f": {nbox} boxes is too irregular for a box view. Use view=layers on a smaller box, or find_blocks/count_blocks."
        out = [head + ". Air omitted. Each box is `X Y Z`, a number or inclusive range per axis; boxes do not overlap."]
        for v in sorted(groups, key=lambda v: -len(groups[v])):
            out.append(f"{self.s.states[v]}: " + "; ".join(groups[v]))
        if nbox == 0:
            out.append("(all air)")
        return "\n".join(out)

    def summarize_region(self, x1, y1, z1, x2, y2, z2, cell: int = 8) -> str:
        b, ids = self._dense((x1, y1, z1, x2, y2, z2))
        sy, sz, sx = ids.shape
        air = set(self._air_ids())
        out = [f"summary of {b[0]},{b[1]},{b[2]}..{b[3]},{b[4]},{b[5]} in {cell}^3 cells (min corner: composition). "
               "All-air cells are omitted."]
        for y0 in range(0, sy, cell):
            for z0 in range(0, sz, cell):
                for x0 in range(0, sx, cell):
                    sub = ids[y0:y0 + cell, z0:z0 + cell, x0:x0 + cell]
                    vals, cnt = np.unique(sub, return_counts=True)
                    if all(int(v) in air for v in vals):
                        continue
                    order = np.argsort(-cnt, kind="stable")
                    parts = [f"{100 * cnt[i] // sub.size}% {_name(self.s.states[vals[i]])}" for i in order[:3]]
                    rest = [f"{_name(self.s.states[vals[i]])} x{cnt[i]}" for i in order[3:9]]
                    more = f" (+{len(order) - 9} more)" if len(order) > 9 else ""
                    out.append(f"{b[0] + x0} {b[1] + y0} {b[2] + z0}: " + ", ".join(parts)
                               + ("; also " + ", ".join(rest) + more if rest else ""))
                    if len(out) > self.max_lines:
                        return "\n".join(out + ["... truncated; use a larger cell size or a smaller region"])
        return "\n".join(out)

    def connected_components(self, query: str, box=None, limit: int = 20) -> str:
        b, ids = self._dense(box)
        want = np.fromiter(self.match(query), dtype=np.uint16)
        mask = np.isin(ids, want)
        lab, n = components(mask)
        out = [f"{n} connected component(s) of `{query}` by face adjacency ({int(mask.sum())} blocks)"]
        sizes = np.bincount(lab.ravel(), minlength=n + 1)
        for k in sorted(range(1, n + 1), key=lambda k: -sizes[k])[:limit]:
            y, z, x = np.nonzero(lab == k)
            out.append(f"#{k}: {sizes[k]} blocks, bbox {x.min() + b[0]},{y.min() + b[1]},{z.min() + b[2]}.."
                       f"{x.max() + b[0]},{y.max() + b[1]},{z.max() + b[2]}")
        if n > limit:
            out.append(f"... {n - limit} smaller components not shown")
        return "\n".join(out)

    def trace_network(self, x: int, y: int, z: int, via: str, targets: str | None = None, box=None) -> str:
        """Flood from (x,y,z) through blocks matching `via`. Without `targets`: list every
        other non-air block touching the flooded set. With `targets`: classify every
        block matching that query as attached / NOT attached to the flooded set."""
        b, ids = self._dense(box)
        want = np.fromiter(self.match(via), dtype=np.uint16)
        mask = np.isin(ids, want)
        lx, ly, lz = x - b[0], y - b[1], z - b[2]
        dist = flood(mask, [(lx, ly, lz)])
        reached = (dist >= 0) & mask
        touch = np.zeros_like(reached)
        touch[1:] |= reached[:-1]; touch[:-1] |= reached[1:]
        touch[:, 1:] |= reached[:, :-1]; touch[:, :-1] |= reached[:, 1:]
        touch[:, :, 1:] |= reached[:, :, :-1]; touch[:, :, :-1] |= reached[:, :, 1:]
        out = [f"network from {x} {y} {z} ({self.get_block(x, y, z)}) through `{via}` BY FACE ADJACENCY (geometric "
               f"only; real mod connection rules may differ): {int(reached.sum())} conductor blocks reached."]
        if reached.any():
            yy, zz, xx = np.nonzero(reached)
            out.append(f"extent {xx.min() + b[0]},{yy.min() + b[1]},{zz.min() + b[2]}..{xx.max() + b[0]},{yy.max() + b[1]},{zz.max() + b[2]}")

        def fmt(cells):
            return "; ".join(f"{cx + b[0]} {cy + b[1]} {cz + b[2]} {self.s.states[ids[cy, cz, cx]]}" for cy, cz, cx in cells)

        if targets is not None:
            tmask = np.isin(ids, np.fromiter(self.match(targets), dtype=np.uint16)) & ~mask
            tmask[ly, lz, lx] = False
            on, off = np.argwhere(tmask & touch).tolist(), np.argwhere(tmask & ~touch).tolist()
            out.append(f"{len(on) + len(off)} blocks match `{targets}`: {len(on)} touch this network, {len(off)} do NOT.")
            out.append(f"NOT touching ({len(off)}): " + (fmt(off[:200]) or "none") + (" ..." if len(off) > 200 else ""))
            out.append(f"touching ({len(on)}): " + (fmt(on) if len(on) <= 40 else "positions omitted"))
            return "\n".join(out)
        air = self._air_ids()
        solid = ~np.isin(ids, np.array(air + [0], dtype=np.uint16)) & ~mask
        by_state: dict[str, list[str]] = {}
        for ay, az, ax in np.argwhere(touch & solid).tolist():
            if (ax, ay, az) == (lx, ly, lz):
                continue
            by_state.setdefault(self.s.states[ids[ay, az, ax]], []).append(f"{ax + b[0]} {ay + b[1]} {az + b[2]}")
        out.append(f"{sum(len(v) for v in by_state.values())} non-air blocks touch this network:")
        for st in sorted(by_state, key=lambda s: (len(by_state[s]), s)):
            v = by_state[st]                    # rare blocks first; bulk materials (floors, walls) as a count only
            out.append(f"{st} x{len(v)}" + (": " + "; ".join(v) if len(v) <= 24 else " (positions omitted)"))
        return "\n".join(out[: self.max_lines])

    def path_exists(self, x1, y1, z1, x2, y2, z2, through: str = "minecraft:air", box=None) -> str:
        b, ids = self._dense(box)
        want = np.fromiter(self.match(through), dtype=np.uint16)
        mask = np.isin(ids, want)
        a, c = (x1 - b[0], y1 - b[1], z1 - b[2]), (x2 - b[0], y2 - b[1], z2 - b[2])
        mask[c[1], c[2], c[0]] = True                      # the destination itself may be any block
        dist = flood(mask, [a], stop=c)
        d = int(dist[c[1], c[2], c[0]])
        if d >= 0:
            return f"connected: {d} face steps from {x1} {y1} {z1} to {x2} {y2} {z2} through `{through}`"
        reach = np.argwhere(dist >= 0)
        man = np.abs(reach[:, 2] - c[0]) + np.abs(reach[:, 0] - c[1]) + np.abs(reach[:, 1] - c[2])
        k = int(np.argmin(man))
        ny, nz, nx = reach[k].tolist()
        blockers = []
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            px, py, pz = nx + dx, ny + dy, nz + dz
            if 0 <= px < ids.shape[2] and 0 <= py < ids.shape[0] and 0 <= pz < ids.shape[1] and dist[py, pz, px] < 0:
                blockers.append(f"{px + b[0]} {py + b[1]} {pz + b[2]} {self.s.states[ids[py, pz, px]]}")
        return (f"NOT connected through `{through}`. Reachable from the start: {len(reach)} cells. Closest reached "
                f"cell to the destination: {nx + b[0]} {ny + b[1]} {nz + b[2]} (Manhattan distance {int(man[k])}); "
                f"its non-`{through}` neighbours: " + "; ".join(blockers))

    def diff_regions(self, ax, ay, az, bx, by, bz, sx, sy, sz) -> str:
        """Compare two same-size boxes cell by cell (e.g. a working multiblock vs a broken one)."""
        A = self.s.region_ids(ax, ay, az, ax + sx - 1, ay + sy - 1, az + sz - 1)
        B = self.s.region_ids(bx, by, bz, bx + sx - 1, by + sy - 1, bz + sz - 1)
        diff = np.argwhere(A != B)
        out = [f"{len(diff)} of {A.size} cells differ between A@{ax},{ay},{az} and B@{bx},{by},{bz} (size {sx}x{sy}x{sz})"]
        for y, z, x in diff[: self.max_lines].tolist():
            out.append(f"offset {x} {y} {z}: A {ax + x} {ay + y} {az + z} = {self.s.states[A[y, z, x]]} | "
                       f"B {bx + x} {by + y} {bz + z} = {self.s.states[B[y, z, x]]}")
        return "\n".join(out)

    # ---- dispatch -------------------------------------------------------
    def call(self, name: str, args: dict) -> str:
        fn = getattr(self, name)
        a = dict(args)
        for k in ("box", "near"):
            if a.get(k) is not None:
                a[k] = tuple(a[k])
        try:
            res = fn(**a)
        except Exception as e:                              # tool errors go back to the model as text
            res = f"error: {type(e).__name__}: {e}"
        self.calls.append((name, args, res))
        return res


_XYZ = {"x": {"type": "integer"}, "y": {"type": "integer"}, "z": {"type": "integer"}}
_BOX = {"type": "array", "items": {"type": "integer"}, "minItems": 6, "maxItems": 6,
        "description": "[x1,y1,z1,x2,y2,z2] inclusive; omit for all loaded chunks"}
_QUERY = ("Block query: comma-separated terms. A term that is an existing block id (`minecraft:stone`) or full state "
          "matches exactly that block; any other term is a substring of the block id (`iron_ore`, `gtceu:lv_`); a term "
          "with `*` is a glob on the full state string (`*[facing=north]*`).")

TOOL_DEFS = [
    {"name": "get_block", "description": "Exact block state at one position.",
     "input_schema": {"type": "object", "properties": _XYZ, "required": ["x", "y", "z"]}},
    {"name": "neighbors", "description": "Block states of a position and its six face neighbours.",
     "input_schema": {"type": "object", "properties": _XYZ, "required": ["x", "y", "z"]}},
    {"name": "count_blocks", "description": "Count blocks per state, optionally filtered by a query and a box. " + _QUERY,
     "input_schema": {"type": "object", "properties": {"query": {"type": "string"}, "box": _BOX}}},
    {"name": "find_blocks",
     "description": "Positions of blocks matching a query; with `near` they are sorted by Manhattan distance. " + _QUERY,
     "input_schema": {"type": "object", "properties": {
         "query": {"type": "string"}, "near": {"type": "array", "items": {"type": "integer"}, "minItems": 3, "maxItems": 3},
         "radius": {"type": "integer"}, "limit": {"type": "integer"}}, "required": ["query"]}},
    {"name": "get_region",
     "description": "Exact contents of a box. view=boxes (default): non-overlapping cuboids per block state, air "
                    "omitted - best for built structures. view=layers: one labelled character grid per y level - best "
                    "for small irregular areas (max 4096 cells).",
     "input_schema": {"type": "object", "properties": {
         "x1": {"type": "integer"}, "y1": {"type": "integer"}, "z1": {"type": "integer"},
         "x2": {"type": "integer"}, "y2": {"type": "integer"}, "z2": {"type": "integer"},
         "view": {"type": "string", "enum": ["boxes", "layers"]}},
         "required": ["x1", "y1", "z1", "x2", "y2", "z2"]}},
    {"name": "summarize_region",
     "description": "Coarse composition of a large box: dominant blocks per cell^3 cube. Use to decide where to look closer.",
     "input_schema": {"type": "object", "properties": {
         "x1": {"type": "integer"}, "y1": {"type": "integer"}, "z1": {"type": "integer"},
         "x2": {"type": "integer"}, "y2": {"type": "integer"}, "z2": {"type": "integer"},
         "cell": {"type": "integer"}}, "required": ["x1", "y1", "z1", "x2", "y2", "z2"]}},
    {"name": "connected_components",
     "description": "Groups of blocks matching a query that touch face-to-face (size and bounding box of each). " + _QUERY,
     "input_schema": {"type": "object", "properties": {"query": {"type": "string"}, "box": _BOX,
                                                       "limit": {"type": "integer"}}, "required": ["query"]}},
    {"name": "trace_network",
     "description": "From a start block, follow face-adjacent blocks matching `via` (e.g. a cable or pipe id). With "
                    "`targets` (a block query), report which matching blocks touch that network and which do NOT; "
                    "without it, list every non-air block touching the network. Geometric adjacency only: it does not "
                    "know mod-specific connection rules. " + _QUERY,
     "input_schema": {"type": "object", "properties": {**_XYZ, "via": {"type": "string"},
                                                       "targets": {"type": "string"}, "box": _BOX},
                      "required": ["x", "y", "z", "via"]}},
    {"name": "path_exists",
     "description": "Is there a face-connected path between two positions through blocks matching `through` "
                    "(default air)? Returns the step count, or where the search got stuck and what blocks it.",
     "input_schema": {"type": "object", "properties": {
         "x1": {"type": "integer"}, "y1": {"type": "integer"}, "z1": {"type": "integer"},
         "x2": {"type": "integer"}, "y2": {"type": "integer"}, "z2": {"type": "integer"},
         "through": {"type": "string"}, "box": _BOX}, "required": ["x1", "y1", "z1", "x2", "y2", "z2"]}},
    {"name": "diff_regions",
     "description": "Cell-by-cell differences between two boxes of the same size given by their minimum corners "
                    "(e.g. compare a working multiblock with a broken one).",
     "input_schema": {"type": "object", "properties": {
         "ax": {"type": "integer"}, "ay": {"type": "integer"}, "az": {"type": "integer"},
         "bx": {"type": "integer"}, "by": {"type": "integer"}, "bz": {"type": "integer"},
         "sx": {"type": "integer"}, "sy": {"type": "integer"}, "sz": {"type": "integer"}},
         "required": ["ax", "ay", "az", "bx", "by", "bz", "sx", "sy", "sz"]}},
]


def tool_defs_json() -> str:
    return json.dumps(TOOL_DEFS, separators=(",", ":"))
