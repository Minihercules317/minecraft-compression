"""LLM-facing text encodings of a World. Every encoder here is LOSSLESS and has a
decoder; `tests/test_roundtrip.py` checks decode(encode(w)) == w on all worlds.

Common conventions
* local coordinates: x east, y up, z south, all 0-based; world = origin + local
* a text header (`size`, `origin`, optional `palette`) precedes the body
* palette ids are assigned in descending block frequency (cheapest id to the
  most common state); see ids()
* `primer` is the explanation an LLM needs to read the format; its tokens are
  counted as per-prompt overhead in the benchmarks

Encoders:  json_naive, json_sparse, coords, grid, grid_packed, rle_rows(_dedup),
rle_flat, cuboids (exact partition), cuboids_paint (ordered overwrite), octree,
hybrid (cheapest body per 16^3 section), zlib_b64 (opaque reference, not
LLM-readable). Re-implementations of prior-art formats live in priorart.py.
"""
from __future__ import annotations

import base64
import itertools
import json
import string
import zlib

import numpy as np

from .world import World

# --------------------------------------------------------------------------
# id schemes
# --------------------------------------------------------------------------

def letter_ids(n: int) -> list[str]:
    """a..z, aa..zz, aaa..  (lowercase only: 1 proxy-token each when space separated)"""
    out: list[str] = []
    for k in (1, 2, 3, 4):
        for t in itertools.product(string.ascii_lowercase, repeat=k):
            out.append("".join(t))
            if len(out) == n:
                return out
    raise ValueError("palette too large")


def fixed_ids(n: int) -> list[str]:
    """Fixed-width ids over a-zA-Z0-9 for separator-free grids."""
    alpha = string.ascii_lowercase + string.ascii_uppercase + string.digits
    w = 1
    while len(alpha) ** w < n:
        w += 1
    return ["".join(t) for t in itertools.islice(itertools.product(alpha, repeat=w), n)]


def word_ids(states: list[str]) -> list[str]:
    """Mnemonic ids: use the bare registry path when it is one lowercase word and
    unique (stone, dirt, air, water...), else fall back to letter ids. Hypothesis:
    same token cost as letters, easier for a model to keep straight."""
    taken: set[str] = set()
    out: list[str | None] = []
    for s in states:
        path = s.split("[")[0].split(":")[-1]
        if path.isalpha() and path.islower() and len(path) >= 3 and "[" not in s and path not in taken:
            out.append(path)
            taken.add(path)
        else:
            out.append(None)
    spare = (i for i in letter_ids(len(states) + len(taken) + 800) if i not in taken)
    return [o if o is not None else next(spare) for o in out]


def ids(states: list[str], scheme: str) -> list[str]:
    if scheme == "letters":
        return letter_ids(len(states))
    if scheme == "numbers":
        return [str(i) for i in range(len(states))]
    if scheme == "fixed":
        return fixed_ids(len(states))
    if scheme == "words":
        return word_ids(states)
    raise KeyError(scheme)


# --------------------------------------------------------------------------
# shared header / palette plumbing
# --------------------------------------------------------------------------

def _header(w: World) -> list[str]:
    sx, sy, sz = w.size
    return [f"size {sx} {sy} {sz}", "origin %d %d %d" % tuple(w.origin)]


def _split_state(s: str) -> tuple[str, list[tuple[str, str]]]:
    name, _, rest = s.partition("[")
    props = [tuple(kv.split("=", 1)) for kv in rest[:-1].split(",")] if rest else []
    return name, props


def _join_state(name: str, props) -> str:
    return name + ("[" + ",".join(f"{k}={v}" for k, v in props) + "]" if props else "")


def _palette_lines(states: list[str], idl: list[str], mode: str = "full") -> list[str]:
    """mode='full':  `<id> <state>`
    mode='delta': the first state of each block is written in full; later states of
    the SAME block as `<id> =<base id> k=v,...` listing only the properties that
    differ from the base entry (one level of indirection, never chained)."""
    out = ["palette"]
    base: dict[str, tuple[str, list]] = {}
    for i, s in zip(idl, states):
        name, props = _split_state(s)
        if mode == "delta" and name in base and [k for k, _ in props] == [k for k, _ in base[name][1]]:
            bid, bprops = base[name]
            diff = ",".join(f"{k}={v}" for (k, v), (_, bv) in zip(props, bprops) if v != bv)
            out.append(f"{i} ={bid} {diff}")
        else:
            out.append(f"{i} {s}")
            base.setdefault(name, (i, props))
    return out


PALETTE_DELTA_NOTE = (" A palette line `<id> =<base> k=v,...` means: the same block as palette id <base>, with "
                      "only the listed properties changed.")


class _Reader:
    def __init__(self, text: str):
        self.lines = text.split("\n")
        self.i = 0
        self.default_id = None

    def next(self) -> str:
        self.i += 1
        return self.lines[self.i - 1]

    def peek(self) -> str | None:
        return self.lines[self.i] if self.i < len(self.lines) else None

    def header(self):
        a = self.next().split()
        b = self.next().split()
        assert a[0] == "size" and b[0] == "origin", "bad header"
        return (int(a[1]), int(a[2]), int(a[3])), (int(b[1]), int(b[2]), int(b[3]))

    def palette(self, end: str) -> tuple[list[str], dict[str, int]]:
        """Reads palette lines (full or delta) up to a line equal to / starting with ``end``."""
        assert self.next() == "palette"
        states, index = [], {}
        while not (self.peek() == end or (self.peek() or "").startswith(end + " ")):
            k, s = self.next().split(" ", 1)
            if s.startswith("="):
                bid, _, diff = s[1:].partition(" ")
                name, props = _split_state(states[index[bid]])
                d = dict(kv.split("=", 1) for kv in diff.split(",")) if diff else {}
                s = _join_state(name, [(pk, d.get(pk, pv)) for pk, pv in props])
            index[k] = len(states)
            states.append(s)
        return states, index

    def rest(self):
        while self.i < len(self.lines):
            ln = self.next()
            if ln:
                yield ln


def _new(size, origin, palette, fill=0) -> World:
    sx, sy, sz = size
    return World("decoded", np.full((sy, sz, sx), fill, dtype=np.uint16), list(palette), tuple(origin))


COORD_NOTE = ("Coordinates are x (east), y (up), z (south), 0-based and local to the region; "
              "world coordinate = origin + local.")


class Encoder:
    name = "?"
    llm_readable = True
    lossless = True          # False for faithful re-implementations of lossy prior-art formats
    primer = ""

    def encode(self, w: World) -> str:
        raise NotImplementedError

    def decode(self, text: str) -> World:
        raise NotImplementedError


# --------------------------------------------------------------------------
# 1. naive JSON (the baseline from the project brief)
# --------------------------------------------------------------------------

class JsonNaive(Encoder):
    """One JSON object per block. sparse=False lists every cell (baseline A);
    sparse=True omits the most common block and declares it as `default` (baseline B)."""

    def __init__(self, sparse: bool = False):
        self.sparse = sparse
        self.name = "json_sparse" if sparse else "json_naive"
        self.primer = ("JSON object: `size` [sx,sy,sz], `origin` [x,y,z], "
                       + ("`default` = the block at every position not listed, " if sparse else "")
                       + "`blocks` = list of {x,y,z,block} in WORLD coordinates.")

    def encode(self, w: World) -> str:
        w = w.compacted()
        ox, oy, oz = w.origin
        sx, sy, sz = w.size
        flat = w.blocks.ravel()
        sel = np.flatnonzero(flat != 0) if self.sparse else np.arange(flat.size)
        y, z, x = np.unravel_index(sel, w.blocks.shape)
        pal = [json.dumps(s) for s in w.palette]
        items = ['{"x":%d,"y":%d,"z":%d,"block":%s}' % (xi + ox, yi + oy, zi + oz, pal[b])
                 for xi, yi, zi, b in zip(x.tolist(), y.tolist(), z.tolist(), flat[sel].tolist())]
        head = '{"size":[%d,%d,%d],"origin":[%d,%d,%d],' % (sx, sy, sz, ox, oy, oz)
        if self.sparse:
            head += '"default":%s,' % pal[0]
        return head + '"blocks":[' + ",".join(items) + "]}"

    def decode(self, text: str) -> World:
        d = json.loads(text)
        out = _new(d["size"], d["origin"], [d.get("default", "minecraft:air")])
        for b in d["blocks"]:
            out.set(b["x"], b["y"], b["z"], b["block"])
        return out


# --------------------------------------------------------------------------
# 2. coordinate lists grouped by block
# --------------------------------------------------------------------------

class Coords(Encoder):
    name = "coords"
    primer = ("`default <state>` is the block everywhere not listed. Each `= <state>` line starts a group; "
              "the following lines are `x y z` positions holding that state. " + COORD_NOTE)

    def encode(self, w: World) -> str:
        w = w.compacted()
        out = _header(w) + [f"default {w.palette[0]}"]
        for pid in range(1, len(w.palette)):
            y, z, x = np.nonzero(w.blocks == pid)
            out.append(f"= {w.palette[pid]}")
            out.extend("%d %d %d" % t for t in zip(x.tolist(), y.tolist(), z.tolist()))
        return "\n".join(out)

    def decode(self, text: str) -> World:
        r = _Reader(text)
        size, origin = r.header()
        out = _new(size, origin, [r.next().split(" ", 1)[1]])
        pid = 0
        for ln in r.rest():
            if ln.startswith("= "):
                pid = out.pid(ln[2:])
            else:
                x, y, z = map(int, ln.split())
                out.blocks[y, z, x] = pid
        return out


# --------------------------------------------------------------------------
# body codecs. Each works on `sub`, a [y,z,x] array of palette indices, and
# `idl`, the id string of every palette index; coordinates are local to `sub`.
# The standalone encoders wrap one body around the whole region; Hybrid picks a
# body per 16^3 section.
# --------------------------------------------------------------------------

def _runs(a: np.ndarray):
    """(values, lengths) of consecutive runs in 1-D array a."""
    cut = np.flatnonzero(a[1:] != a[:-1]) + 1
    starts = np.concatenate(([0], cut))
    return a[starts], np.diff(np.concatenate((starts, [a.size])))


def _fmt_runs(vals, lens, idl) -> str:
    # id first, then count: " a" + "12" is 2 proxy tokens; count-first ("12a") costs 3
    return " ".join(idl[v] if n == 1 else f"{idl[v]}{n}" for v, n in zip(vals.tolist(), lens.tolist()))


def _parse_runs(ln: str, index: dict[str, int]):
    for tok in ln.split(" "):
        k = tok.rstrip("0123456789")
        yield index[k], int(tok[len(k):] or 1)


# ---- grid ----------------------------------------------------------------

def grid_body(sub, idl, sep=" ") -> list[str]:
    cells = np.array(idl, dtype=object)[sub]
    out = []
    for y in range(sub.shape[0]):
        out.append(f"y={y}")
        out.extend(sep.join(row) for row in cells[y])
    return out


def grid_parse(lines, index, dst, sep=" ") -> None:
    width = len(next(iter(index))) if index else 1
    y = z = 0
    for ln in lines:
        if ln.startswith("y="):
            y, z = int(ln[2:]), 0
            continue
        cells = ln.split(" ") if sep else [ln[i:i + width] for i in range(0, len(ln), width)]
        dst[y, z, :] = [index[c] for c in cells]
        z += 1


# ---- row RLE -------------------------------------------------------------

def rows_body(sub, idl, dedup=True) -> list[str]:
    out = []
    sy = sub.shape[0]
    y = 0
    while y < sy:
        y2 = y
        if dedup:
            while y2 + 1 < sy and np.array_equal(sub[y2 + 1], sub[y]):
                y2 += 1
        out.append(f"y={y}" if y2 == y else f"y={y}..{y2}")
        rows = [_fmt_runs(*_runs(row), idl) for row in sub[y]]
        if dedup:
            i = 0
            while i < len(rows):
                j = i
                while j + 1 < len(rows) and rows[j + 1] == rows[i]:
                    j += 1
                out.append(rows[i])
                if j > i:
                    out.append(f"^{j - i}")
                i = j + 1
        else:
            out.extend(rows)
        y = y2 + 1
    return out


def rows_parse(lines, index, dst) -> None:
    y0 = y1 = z = 0
    for ln in lines:
        if ln.startswith("y="):
            a, _, b = ln[2:].partition("..")
            y0, y1, z = int(a), int(b or a), 0
        elif ln.startswith("^"):
            n = int(ln[1:])
            dst[y0:y1 + 1, z:z + n, :] = dst[y0, z - 1, :]
            z += n
        else:
            x = 0
            for pid, n in _parse_runs(ln, index):
                dst[y0:y1 + 1, z, x:x + n] = pid
                x += n
            z += 1


# ---- flat RLE ------------------------------------------------------------

def flat_body(sub, idl) -> list[str]:
    return [_fmt_runs(*_runs(sub.ravel()), idl)]


def flat_parse(lines, index, dst) -> None:
    vals = np.empty(dst.size, dtype=dst.dtype)
    i = 0
    for pid, n in _parse_runs(lines[0], index):
        vals[i:i + n] = pid
        i += n
    dst[...] = vals.reshape(dst.shape)


# ---- cuboids -------------------------------------------------------------

def greedy_partition(blocks: np.ndarray, skip: int = -1) -> list[tuple[int, ...]]:
    """Exact (non-overlapping) greedy cuboid partition of every cell != skip.

    Scan y, then z, then x; from the first uncovered cell grow +x, then +z (the
    whole row must match and be uncovered), then +y (the whole rectangle).
    This is the classic greedy meshing rule, and the same one MCMCP's
    BlockBoxes.merge uses (prior art; re-implemented here from its description).
    Returns (palette index, x1, y1, z1, x2, y2, z2), inclusive."""
    Y, Z, X = blocks.shape
    covered = np.zeros(blocks.shape, dtype=bool)
    cov, flat = covered.ravel(), blocks.ravel()
    seeds = np.flatnonzero(flat != skip) if skip >= 0 else np.arange(flat.size)
    out = []
    for i in seeds.tolist():
        if cov[i]:
            continue
        v = flat[i]
        y, rem = divmod(i, Z * X)
        z, x = divmod(rem, X)
        ok = (blocks[y, z, x:] == v) & ~covered[y, z, x:]
        wd = X - x if ok.all() else int(np.argmin(ok))
        d = 1
        while z + d < Z and ((blocks[y, z + d, x:x + wd] == v) & ~covered[y, z + d, x:x + wd]).all():
            d += 1
        h = 1
        while y + h < Y and ((blocks[y + h, z:z + d, x:x + wd] == v) & ~covered[y + h, z:z + d, x:x + wd]).all():
            h += 1
        covered[y:y + h, z:z + d, x:x + wd] = True
        out.append((int(v), x, y, z, x + wd - 1, y + h - 1, z + d - 1))
    return out


def greedy_boxes(mask: np.ndarray, allowed: np.ndarray) -> list[tuple[int, ...]]:
    """Cover every True cell of ``mask`` with boxes that stay inside ``allowed``
    (allowed must contain mask). Boxes MAY overlap each other and may include
    allowed-but-not-mask cells ("don't cares" that a later write will fix).
    Same scan/growth order as greedy_partition. Returns (x1,y1,z1,x2,y2,z2)."""
    Y, Z, X = mask.shape
    run = np.zeros((Y, Z, X), dtype=np.int32)       # length of the allowed run starting at each cell, along +x
    run[:, :, X - 1] = allowed[:, :, X - 1]
    for x in range(X - 2, -1, -1):
        run[:, :, x] = np.where(allowed[:, :, x], run[:, :, x + 1] + 1, 0)
    covered = np.zeros(mask.shape, dtype=bool)
    cov = covered.ravel()
    boxes = []
    for i in np.flatnonzero(mask).tolist():
        if cov[i]:
            continue
        y, rem = divmod(i, Z * X)
        z, x = divmod(rem, X)
        wd = int(run[y, z, x])
        d = 1
        while z + d < Z and run[y, z + d, x] >= wd:
            d += 1
        h = 1
        while y + h < Y and (run[y + h, z:z + d, x] >= wd).all():
            h += 1
        covered[y:y + h, z:z + d, x:x + wd] = True
        boxes.append((x, y, z, x + wd - 1, y + h - 1, z + d - 1))
    return boxes


def _bboxes(a: np.ndarray, n: int) -> dict[int, tuple[int, ...]]:
    """Bounding box (y0,y1,z0,z1,x0,x1; ends exclusive) of each value 0..n-1 in one sort."""
    Y, Z, X = a.shape
    flat = a.ravel()
    order = np.argsort(flat, kind="stable")
    bounds = np.searchsorted(flat[order], np.arange(n + 1))
    out = {}
    for r in range(n):
        idx = order[bounds[r]:bounds[r + 1]]
        if idx.size:
            y, rem = np.divmod(idx, Z * X)
            z, x = np.divmod(rem, X)
            out[r] = (int(y.min()), int(y.max()) + 1, int(z.min()), int(z.max()) + 1, int(x.min()), int(x.max()) + 1)
    return out


def _rng(a: int, b: int) -> str:
    return str(a) if a == b else f"{a}-{b}"


def _fmt_box(b) -> str:
    return f"{_rng(b[0], b[3])} {_rng(b[1], b[4])} {_rng(b[2], b[5])}"


def boxes_body(sub, idl, paint=True) -> list[str]:
    vals, counts = np.unique(sub, return_counts=True)
    order = sorted(range(len(vals)), key=lambda i: (-int(counts[i]), int(vals[i])))   # local frequency order
    default = int(vals[order[0]])
    out = [f"default {idl[default]}"]
    if not paint:
        groups: dict[int, list] = {}
        for v, *b in greedy_partition(sub, skip=default):
            groups.setdefault(v, []).append(b)
        for i in order[1:]:
            out.append(idl[int(vals[i])])
            out.extend(_fmt_box(b) for b in groups[int(vals[i])])
        return out
    rank = np.zeros(int(vals.max()) + 1, dtype=np.int32)
    for r, i in enumerate(order):
        rank[vals[i]] = r
    rk = rank[sub]
    bb = _bboxes(rk, len(order))
    for r in range(1, len(order)):
        y0, y1, z0, z1, x0, x1 = bb[r]
        view = rk[y0:y1, z0:z1, x0:x1]
        out.append(idl[int(vals[order[r]])])
        out.extend(_fmt_box((b[0] + x0, b[1] + y0, b[2] + z0, b[3] + x0, b[4] + y0, b[5] + z0))
                   for b in greedy_boxes(view == r, view >= r))
    return out


def boxes_parse(lines, index, dst) -> None:
    dst[...] = index[lines[0].split(" ", 1)[1]]
    pid = 0
    for ln in lines[1:]:
        if not ln[0].isdigit():                 # ids are alphabetic, boxes start with a digit
            pid = index[ln]
            continue
        r = []
        for part in ln.split(" "):
            a, _, b = part.partition("-")
            r.append((int(a), int(b or a)))
        (x1, x2), (y1, y2), (z1, z2) = r
        dst[y1:y2 + 1, z1:z2 + 1, x1:x2 + 1] = pid


# --------------------------------------------------------------------------
# standalone encoders built from the bodies
# --------------------------------------------------------------------------

GRID_TEXT = ("one section per horizontal layer, bottom to top, headed `y=<n>`. Each section has one text row per z "
             "(first row z=0, increasing downward); within a row the cells run x=0,1,2,... left to right")
ROWS_TEXT = ("one section per horizontal layer headed `y=<n>`, bottom to top; inside, one text row per z (first row "
             "z=0). A row is a list of runs along +x: `<id><count>` means `count` consecutive cells of that block, a "
             "bare `<id>` means one cell; runs in a row sum to the x size")
ROWS_DEDUP_TEXT = (". A row `^N` means the next N rows are identical to the row above. A header `y=A..B` means layers "
                   "A through B are all identical to the section that follows")
FLAT_TEXT = ("ONE run-length stream over the whole box in y-major order: index = (y*sz + z)*sx + x, i.e. x varies "
             "fastest, then z, then y. `<id><count>` is a run of `count` cells, a bare `<id>` is one cell; runs "
             "continue across row and layer boundaries")
BOX_TEXT = ("`default <id>` fills the whole box first. Then groups: a line with just a palette id, followed by boxes "
            "of that block, one per line, written `X Y Z` where each of X, Y, Z is either one number or an inclusive "
            "range `a-b` (so `0-15 4 2-3` is the 16x1x2 box x 0..15, y 4, z 2..3)")
PAINT_TEXT = (". Groups are applied IN ORDER and a later box OVERWRITES earlier ones: the block at a cell is given by "
              "the LAST box that contains it (or the default if none does)")
NOPAINT_TEXT = ". Boxes never overlap; a cell in no box holds the default block"


class _Simple(Encoder):
    """header + palette + marker line + one body over the whole region"""
    marker = "data"
    scheme = "letters"
    pal = "full"

    def _body(self, blocks, idl):
        raise NotImplementedError

    def _parse(self, lines, index, dst):
        raise NotImplementedError

    def _finish_primer(self, text: str):
        self.primer = ("`palette` maps ids to block states." + (PALETTE_DELTA_NOTE if self.pal == "delta" else "")
                       + f" After `{self.marker}`: " + text + ". " + COORD_NOTE)

    def encode(self, w: World) -> str:
        w = w.compacted()
        idl = ids(w.palette, self.scheme)
        return "\n".join(_header(w) + _palette_lines(w.palette, idl, self.pal) + [self.marker] + self._body(w.blocks, idl))

    def decode(self, text: str) -> World:
        r = _Reader(text)
        size, origin = r.header()
        states, index = r.palette(self.marker)
        r.next()
        out = _new(size, origin, states)
        self._parse(list(r.rest()), index, out.blocks)
        return out


class Grid(_Simple):
    """Horizontal slices, one cell per id. sep=' ' gives one proxy token per cell;
    sep='' (grid_packed) uses fixed-width ids and lets the tokenizer merge cells."""
    marker = "layers"

    def __init__(self, sep: str = " ", scheme: str = "letters", name: str | None = None):
        self.sep, self.scheme = sep, ("fixed" if sep == "" else scheme)
        self.name = name or ("grid" if sep else "grid_packed")
        self._finish_primer(GRID_TEXT + (", separated by spaces" if sep else
                                         ", with NO separator: every id is exactly the same number of characters wide"))

    def _body(self, blocks, idl):
        return grid_body(blocks, idl, self.sep)

    def _parse(self, lines, index, dst):
        grid_parse(lines, index, dst, self.sep)


class RleRows(_Simple):
    marker = "layers"

    def __init__(self, dedup: bool = False, pal: str = "full", name: str | None = None):
        self.dedup, self.pal = dedup, pal
        self.name = name or ("rle_rows_dedup" if dedup else "rle_rows")
        self._finish_primer(ROWS_TEXT + (ROWS_DEDUP_TEXT if dedup else ""))

    def _body(self, blocks, idl):
        return rows_body(blocks, idl, self.dedup)

    def _parse(self, lines, index, dst):
        rows_parse(lines, index, dst)


class RleFlat(_Simple):
    name = "rle_flat"
    marker = "stream"

    def __init__(self):
        self._finish_primer(FLAT_TEXT)

    def _body(self, blocks, idl):
        return flat_body(blocks, idl)

    def _parse(self, lines, index, dst):
        flat_parse(lines, index, dst)


class Cuboids(_Simple):
    """Cuboid cover in a token-lean line syntax.
    paint=False: exact greedy partition of every non-default cell (the established
                 technique; same merge rule as MCMCP `boxes`, different syntax).
    paint=True : ordered overwrite. Blocks are written most-common first and a
                 box may swallow cells of rarer blocks that are written later
                 ("don't-care" merging), e.g. stone as one box, ores carved after."""
    marker = "boxes"

    def __init__(self, paint: bool = False, scheme: str = "letters", pal: str = "full", name: str | None = None):
        self.paint, self.scheme, self.pal = paint, scheme, pal
        self.name = name or ("cuboids_paint" if paint else "cuboids")
        self._finish_primer(BOX_TEXT + (PAINT_TEXT if paint else NOPAINT_TEXT))

    def _body(self, blocks, idl):
        return boxes_body(blocks, idl, self.paint)

    def _parse(self, lines, index, dst):
        boxes_parse(lines, index, dst)


# --------------------------------------------------------------------------
# adaptive hybrid: choose the cheapest body per section
# --------------------------------------------------------------------------

_BODIES = {
    "boxes": (lambda sub, idl: boxes_body(sub, idl, True), boxes_parse, BOX_TEXT + PAINT_TEXT),
    "rows": (lambda sub, idl: rows_body(sub, idl, True), rows_parse, ROWS_TEXT + ROWS_DEDUP_TEXT),
    "flat": (flat_body, flat_parse, FLAT_TEXT),
    "grid": (lambda sub, idl: grid_body(sub, idl, " "), lambda l, i, d: grid_parse(l, i, d, " "),
             GRID_TEXT + ", separated by spaces"),
    "packed": (lambda sub, idl: grid_body(sub, idl, ""), lambda l, i, d: grid_parse(l, i, d, ""),
               GRID_TEXT + ", with NO separator (one character per cell)"),
}


def _token_cost(text: str) -> int:
    from . import tokens
    return tokens.count(text)


class Hybrid(Encoder):
    """Region split into `section`-sized cubes; each cube is written with whichever
    body costs fewest tokens (cost function pluggable; default = primary proxy
    tokenizer). One shared palette. Bodies use coordinates local to their section."""

    def __init__(self, modes=("boxes", "rows", "flat", "packed"), section: int = 16, pal: str = "full",
                 cost=_token_cost, name: str = "hybrid"):
        self.modes, self.section, self.pal, self.cost, self.name = tuple(modes), section, pal, cost, name
        self.primer = (
            "`palette` maps ids to block states." + (PALETTE_DELTA_NOTE if pal == "delta" else "")
            + f" The region is cut into cubes of side {section} (smaller at the far edges). Each cube starts with a "
              "line `@ x y z <mode>` giving the region-local coordinate of the cube's minimum corner; ALL coordinates "
              "inside that cube's body are relative to that corner. Modes: `fill <id>` = the whole cube is one block. "
            + " ".join(f"`{m}` = {_BODIES[m][2]}." for m in self.modes) + " " + COORD_NOTE)
        self.last_choice: dict[str, int] = {}

    def encode(self, w: World) -> str:
        w = w.compacted()
        idl = ids(w.palette, "letters")
        modes = [m for m in self.modes if m != "packed" or len(w.palette) <= 26]
        out = _header(w) + _palette_lines(w.palette, idl, self.pal) + [f"sections {self.section}"]
        sy, sz, sx = w.blocks.shape
        n = self.section
        self.last_choice = {}
        for y0 in range(0, sy, n):
            for z0 in range(0, sz, n):
                for x0 in range(0, sx, n):
                    sub = w.blocks[y0:y0 + n, z0:z0 + n, x0:x0 + n]
                    first = int(sub.flat[0])
                    if (sub == first).all():
                        out.append(f"@ {x0} {y0} {z0} fill {idl[first]}")
                        self.last_choice["fill"] = self.last_choice.get("fill", 0) + 1
                        continue
                    best = min(((m, _BODIES[m][0](sub, idl)) for m in modes), key=lambda t: self.cost("\n".join(t[1])))
                    self.last_choice[best[0]] = self.last_choice.get(best[0], 0) + 1
                    out.append(f"@ {x0} {y0} {z0} {best[0]}")
                    out.extend(best[1])
        return "\n".join(out)

    def decode(self, text: str) -> World:
        r = _Reader(text)
        size, origin = r.header()
        states, index = r.palette("sections")
        n = int(r.next().split()[1])
        out = _new(size, origin, states)
        cur, body = None, []

        def flush():
            if cur is None:
                return
            x0, y0, z0, mode = cur
            dst = out.blocks[y0:y0 + n, z0:z0 + n, x0:x0 + n]
            _BODIES[mode][1](body, index, dst)

        for ln in r.rest():
            if ln.startswith("@ "):
                flush()
                p = ln.split(" ")
                x0, y0, z0 = int(p[1]), int(p[2]), int(p[3])
                if p[4] == "fill":
                    out.blocks[y0:y0 + n, z0:z0 + n, x0:x0 + n] = index[p[5]]
                    cur, body = None, []
                else:
                    cur, body = (x0, y0, z0, p[4]), []
            else:
                body.append(ln)
        flush()
        return out


# --------------------------------------------------------------------------
# tokenizer-aware variants (designed AFTER measuring the real Sonnet tokenizer,
# see results/token_probe_real.md). Lossless; comprehension not yet evaluated.
# --------------------------------------------------------------------------

class DotGrid(Encoder):
    """Packed character grid with `.` for the most common block, a z label on
    every row, and row/layer de-duplication.

    Why: on the real tokenizer a written-out run of a LETTER costs ~1 token per
    cell, but a run of dots merges to ~0.12 tokens per cell. Character-map slices
    with `.` = air are prior art (MCMCP `slice`, MCP-for-Minecraft); this variant
    drops the JSON envelope, uses `.` for whatever block dominates (not only air)
    and adds `^N` / `y=A..B` de-duplication."""
    name = "dotgrid"

    def __init__(self):
        self.primer = (
            "`palette` maps one-character ids to block states; `.` is the most common block. After `layers`: one "
            "section per horizontal layer headed `y=<n>`, bottom to top. Each row is `<z>|<cells>`: the number "
            "before the bar is the row's z, and after the bar there is exactly one id per cell for x=0,1,2,... with "
            "no separators (if ids are 2 characters wide, every cell is 2 characters). A line `^N` means the next N "
            "rows (the z values that are skipped) are identical to the row above. A header `y=A..B` means layers A "
            "through B are all identical to the section that follows. " + COORD_NOTE)

    def encode(self, w: World) -> str:
        w = w.compacted()
        n = len(w.palette)
        width = 1
        while 62 ** width < n - 1:
            width += 1
        alpha = string.ascii_lowercase + string.ascii_uppercase + string.digits
        idl = ["." * width] + ["".join(t) for t in itertools.islice(itertools.product(alpha, repeat=width), n - 1)]
        out = _header(w) + _palette_lines(w.palette, idl) + ["layers"]
        lut = np.array(idl, dtype=object)
        sy = w.blocks.shape[0]
        y = 0
        while y < sy:
            y2 = y
            while y2 + 1 < sy and np.array_equal(w.blocks[y2 + 1], w.blocks[y]):
                y2 += 1
            out.append(f"y={y}" if y2 == y else f"y={y}..{y2}")
            rows = ["".join(r) for r in lut[w.blocks[y]]]
            z = 0
            while z < len(rows):
                j = z
                while j + 1 < len(rows) and rows[j + 1] == rows[z]:
                    j += 1
                out.append(f"{z}|{rows[z]}")
                if j > z:
                    out.append(f"^{j - z}")
                z = j + 1
            y = y2 + 1
        return "\n".join(out)

    def decode(self, text: str) -> World:
        r = _Reader(text)
        size, origin = r.header()
        states, index = r.palette("layers")
        r.next()
        out = _new(size, origin, states)
        width = len(next(iter(index)))
        y0 = y1 = z = 0
        for ln in r.rest():
            if ln.startswith("y="):
                a, _, b = ln[2:].partition("..")
                y0, y1 = int(a), int(b or a)
            elif ln.startswith("^"):
                k = int(ln[1:])
                out.blocks[y0:y1 + 1, z + 1:z + 1 + k, :] = out.blocks[y0, z, :]
            else:
                lab, cells = ln.split("|", 1)
                z = int(lab)
                out.blocks[y0:y1 + 1, z, :] = [index[cells[i:i + width]] for i in range(0, len(cells), width)]
        return out


class CuboidsP3(_Simple):
    """cuboids_paint with coordinates written as zero-padded 3-digit groups and
    no separators: a box is 18 digits `x1x2y1y2z1z2`, a single cell 9 digits `xyz`.

    Why: on the real tokenizer every number costs a token AND every separator
    costs a token (`12 ` = 2 tokens), while each 3-digit group is exactly one
    token. A box drops from ~10 tokens to 6. Requires local coordinates < 1000."""
    name = "cuboids_p3"
    marker = "boxes"

    def __init__(self):
        self._finish_primer(
            "`default <id>` fills the whole box first. Then groups: a line with just a palette id, followed by boxes "
            "of that block, one per line, written as digits only. Read the digits three at a time; each group of "
            "three is one zero-padded number. A line of 18 digits is a box `x1 x2 y1 y2 z1 z2` (inclusive ranges, so "
            "`000015004004002003` is x 0..15, y 4, z 2..3). A line of 9 digits is the single cell `x y z`" + PAINT_TEXT)

    def _body(self, blocks, idl):
        out = []
        for ln in boxes_body(blocks, idl, True):
            if ln[0].isdigit():
                r = [(int(a), int(b or a)) for a, _, b in (part.partition("-") for part in ln.split(" "))]
                if all(a == b for a, b in r):
                    ln = "".join(f"{a:03d}" for a, _ in r)
                else:
                    ln = "".join(f"{a:03d}{b:03d}" for a, b in r)
            out.append(ln)
        return out

    def _parse(self, lines, index, dst):
        dst[...] = index[lines[0].split(" ", 1)[1]]
        pid = 0
        for ln in lines[1:]:
            if not ln[0].isdigit():
                pid = index[ln]
                continue
            v = [int(ln[i:i + 3]) for i in range(0, len(ln), 3)]
            if len(v) == 3:
                v = [v[0], v[0], v[1], v[1], v[2], v[2]]
            x1, x2, y1, y2, z1, z2 = v
            dst[y1:y2 + 1, z1:z2 + 1, x1:x2 + 1] = pid


# --------------------------------------------------------------------------
# octree
# --------------------------------------------------------------------------

class Octree(_Simple):
    name = "octree"
    marker = "tree"

    def __init__(self):
        self._finish_primer(
            "a tree over the region: a bare id means the whole current box is that block; `( ... )` splits the "
            "current box in half along every axis longer than 1 (lower half = floor(n/2) cells) and lists the children "
            "in order y-low before y-high, then z-low before z-high, then x-low before x-high")

    @staticmethod
    def _split(lo, hi):
        if hi - lo <= 1:
            return [(lo, hi)]
        m = lo + (hi - lo) // 2
        return [(lo, m), (m, hi)]

    def _body(self, blk, idl):
        parts: list[str] = []

        def rec(y0, y1, z0, z1, x0, x1):
            sub = blk[y0:y1, z0:z1, x0:x1]
            first = sub.flat[0]
            if sub.size == 1 or (sub == first).all():
                parts.append(idl[first])
                return
            parts.append("(")
            for ya, yb in self._split(y0, y1):
                for za, zb in self._split(z0, z1):
                    for xa, xb in self._split(x0, x1):
                        rec(ya, yb, za, zb, xa, xb)
            parts.append(")")

        sy, sz, sx = blk.shape
        rec(0, sy, 0, sz, 0, sx)
        return [" ".join(parts)]

    def _parse(self, lines, index, dst):
        toks = iter(lines[0].split(" "))

        def rec(y0, y1, z0, z1, x0, x1):
            t = next(toks)
            if t != "(":
                dst[y0:y1, z0:z1, x0:x1] = index[t]
                return
            for ya, yb in self._split(y0, y1):
                for za, zb in self._split(z0, z1):
                    for xa, xb in self._split(x0, x1):
                        rec(ya, yb, za, zb, xa, xb)
            assert next(toks) == ")"

        sy, sz, sx = dst.shape
        rec(0, sy, 0, sz, 0, sx)


# --------------------------------------------------------------------------
# reference: opaque compressed blob (NOT readable by an LLM)
# --------------------------------------------------------------------------

class ZlibB64(Encoder):
    """zlib(level 9) of the uint16 index volume, base64-encoded, plus a plain palette.
    A model cannot read this; it is here to test the 'pack it into Base64' idea
    against real token counts and as an information-content yardstick."""
    name = "zlib_b64"
    llm_readable = False
    primer = "(opaque: base64 of zlib-compressed little-endian uint16 palette indices in y,z,x order)"

    def encode(self, w: World) -> str:
        w = w.compacted()
        blob = base64.b64encode(zlib.compress(w.blocks.astype("<u2").tobytes(), 9)).decode()
        return "\n".join(_header(w) + _palette_lines(w.palette, [str(i) for i in range(len(w.palette))]) + ["blob", blob])

    def decode(self, text: str) -> World:
        r = _Reader(text)
        size, origin = r.header()
        states, _ = r.palette("blob")
        r.next()
        sx, sy, sz = size
        arr = np.frombuffer(zlib.decompress(base64.b64decode(r.next())), dtype="<u2").reshape(sy, sz, sx)
        return World("decoded", arr.astype(np.uint16), states, tuple(origin))


def all_encoders() -> list[Encoder]:
    """The core comparison set (all lossless)."""
    return [JsonNaive(False), JsonNaive(True), Coords(), Grid(" "), Grid(""), RleRows(False), RleRows(True),
            RleFlat(), Cuboids(False), Cuboids(True), Octree(), Hybrid(), ZlibB64()]


def variant_encoders() -> list[Encoder]:
    """Ablations: id scheme, palette coding, hybrid candidate sets."""
    return [Grid(" ", scheme="words", name="grid_words"),
            Cuboids(True, scheme="words", name="cuboids_paint_words"),
            Cuboids(True, pal="delta", name="cuboids_paint_dpal"),
            RleRows(True, pal="delta", name="rle_rows_dedup_dpal"),
            Hybrid(pal="delta", name="hybrid_dpal"),
            Hybrid(modes=("boxes", "rows"), name="hybrid_boxes_rows"),
            Hybrid(modes=("boxes", "grid"), name="hybrid_boxes_grid"),
            Hybrid(section=32, name="hybrid_s32"), DotGrid(), CuboidsP3()]


def by_name(name: str) -> Encoder:
    from . import priorart
    for e in all_encoders() + variant_encoders() + priorart.prior_art_encoders():
        if e.name == name:
            return e
    raise KeyError(name)
